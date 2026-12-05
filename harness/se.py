"""Se: hitta föremålen på bordet med handledskameran och känn igen dem.

    source .venv/bin/activate
    python harness/se.py --tomt            # spara bilden av tomt bord, en gång per uppställning
    python harness/se.py                   # hitta och klassa, sparar bilder/se/senast.jpg
    python harness/se.py --live            # ny bild varje sekund tills Ctrl-C
    python harness/se.py --bild FIL.jpg    # kör på en sparad bild i stället för kameran
    python harness/se.py --kamera C920     # annan kamera, del av namnet

Armen står i tittläget (högt, kameran ner mot bordet) både när bilden av
tomt bord sparas och när föremålen letas.

Hitta: ett föremål är det som skiljer sig från bilden av tomt bord. Därför
ska kameran och ljuset stå still mellan `--tomt` och körningen.

Klassa: CLIP (ViT-B-32, tränad av LAION) jämför varje utsnitt med
textbeskrivningar av klasserna i KLASSER. Ingen träning, inget nät, körs på
processorn. Första körningen laddar ner modellen (cirka 600 MB) till
~/.cache/huggingface, gör det hemma.

Klassen "inget" fångar skuggor och bordsytor som råkade skilja sig från
bilden av tomt bord; de filtreras bort.
"""

import argparse
import time
from dataclasses import dataclass, field
from pathlib import Path

import cv2
import numpy as np

from kameratest import kameror

REPO = Path(__file__).resolve().parents[1]
MAPP = REPO / "bilder/se"
TOMT = MAPP / "tomt.jpg"

# Varje klass beskrivs med flera fraser; CLIP jämför mot medelvärdet.
KLASSER = {
    "metall": ["a crumpled ball of aluminium foil", "a piece of aluminium foil",
               "a metal can", "a metal screw", "a metal key", "a shiny metal object"],
    "plast": ["a plastic bottle cap", "a piece of plastic", "a small plastic bottle",
              "a plastic lid", "a plastic toy", "a plastic bag"],
    "bananskal": ["a banana peel", "a banana", "a piece of banana skin",
                  "a brown banana peel"],
    "inget": ["an empty table", "a shadow on a table", "a table surface",
              "a reflection on a table"],
}
MALLAR = ["a photo of {}.", "a top-down photo of {} on a table.", "a close-up photo of {}."]
MODELL = ("ViT-B-32", "laion2b_s34b_b79k")


@dataclass
class Foremal:
    x: int                      # ruta i bilden, pixlar
    y: int
    b: int
    h: int
    klass: str = "?"
    sakerhet: float = 0.0
    alla: dict = field(default_factory=dict)

    @property
    def mitt(self) -> tuple[int, int]:
        return self.x + self.b // 2, self.y + self.h // 2


def hitta(bild: np.ndarray, tomt: np.ndarray, troskel: float = 28.0,
          min_andel: float = 0.0008, max_andel: float = 0.25) -> tuple[list[Foremal], np.ndarray]:
    """Föremålen = det som skiljer sig från bilden av tomt bord. Ger rutorna och masken."""
    if tomt.shape != bild.shape:
        tomt = cv2.resize(tomt, (bild.shape[1], bild.shape[0]))
    a = cv2.GaussianBlur(cv2.cvtColor(bild, cv2.COLOR_BGR2LAB), (5, 5), 0).astype(np.int16)
    t = cv2.GaussianBlur(cv2.cvtColor(tomt, cv2.COLOR_BGR2LAB), (5, 5), 0).astype(np.int16)
    skillnad = np.abs(a - t)
    skillnad[..., 0] = np.abs((a[..., 0] - t[..., 0]) - np.median(a[..., 0] - t[..., 0]))  # autoexponering
    mask = (skillnad.max(axis=2) > troskel).astype(np.uint8) * 255
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8), iterations=2)
    yta = bild.shape[0] * bild.shape[1]
    konturer, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    ut = []
    for k in konturer:
        if min_andel * yta <= cv2.contourArea(k) <= max_andel * yta:
            ut.append(Foremal(*cv2.boundingRect(k)))
    ut.sort(key=lambda f: f.b * f.h, reverse=True)
    return ut, mask


def utsnitt(bild: np.ndarray, f: Foremal, marginal: float = 0.3) -> np.ndarray:
    """Kvadratiskt utsnitt runt föremålet med lite bord omkring."""
    cx, cy = f.mitt
    s = int(max(f.b, f.h) * (1 + marginal) / 2) + 8
    y0, y1 = max(0, cy - s), min(bild.shape[0], cy + s)
    x0, x1 = max(0, cx - s), min(bild.shape[1], cx + s)
    return bild[y0:y1, x0:x1]


class Klassare:
    def __init__(self):
        import open_clip
        import torch
        from PIL import Image
        self.torch, self.Image = torch, Image
        self.modell, _, self.forbered = open_clip.create_model_and_transforms(MODELL[0], pretrained=MODELL[1])
        self.modell.eval()
        tokenizer = open_clip.get_tokenizer(MODELL[0])
        self.namn = list(KLASSER)
        with torch.no_grad():
            vektorer = []
            for klass in self.namn:
                fraser = [m.format(f) for f in KLASSER[klass] for m in MALLAR]
                v = self.modell.encode_text(tokenizer(fraser))
                v = v / v.norm(dim=-1, keepdim=True)
                v = v.mean(dim=0)
                vektorer.append(v / v.norm())
            self.text = torch.stack(vektorer)

    def klassa(self, bilder: list[np.ndarray]) -> list[dict[str, float]]:
        if not bilder:
            return []
        torch = self.torch
        x = torch.stack([self.forbered(self.Image.fromarray(cv2.cvtColor(b, cv2.COLOR_BGR2RGB)))
                         for b in bilder])
        with torch.no_grad():
            v = self.modell.encode_image(x)
            v = v / v.norm(dim=-1, keepdim=True)
            p = (100.0 * v @ self.text.T).softmax(dim=-1).numpy()
        return [dict(zip(self.namn, map(float, rad))) for rad in p]


class Kamera:
    def __init__(self, namn: str = "USB2.0_CAM1", bredd: int = 640, hojd: int = 480):
        traffar = [(n, e) for n, e in kameror() if namn.lower() in n.lower()]
        if not traffar:
            raise SystemExit(f"ingen kamera med '{namn}' i namnet (python harness/kameratest.py --lista)")
        self.enhet = traffar[0][1]
        self.cap = cv2.VideoCapture(int(self.enhet.removeprefix("/dev/video")), cv2.CAP_V4L2)
        self.cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, bredd)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, hojd)
        t = time.monotonic()
        while time.monotonic() - t < 1.5:       # låt exponeringen sätta sig
            self.cap.read()

    def bild(self) -> np.ndarray:
        for _ in range(4):                      # släng gamla bildrutor i bufferten
            self.cap.grab()
        ok, b = self.cap.read()
        if not ok:
            raise SystemExit(f"{self.enhet} gav ingen bild")
        return b


class Ogon:
    """Hitta och klassa i ett anrop. Det här är färdigheten loopen använder."""

    def __init__(self, tomt: np.ndarray):
        self.tomt = tomt
        self.klassare = Klassare()

    def titta(self, bild: np.ndarray) -> tuple[list[Foremal], np.ndarray]:
        t0 = time.monotonic()
        foremal, mask = hitta(bild, self.tomt)
        t1 = time.monotonic()
        for f, p in zip(foremal, self.klassare.klassa([utsnitt(bild, f) for f in foremal])):
            f.alla = p
            f.klass, f.sakerhet = max(p.items(), key=lambda kv: kv[1])
        self.ms = ((t1 - t0) * 1000, (time.monotonic() - t1) * 1000)
        return [f for f in foremal if f.klass != "inget"], mask


FARG = {"metall": (255, 200, 0), "plast": (0, 160, 255), "bananskal": (0, 220, 255)}


def rita(bild: np.ndarray, foremal: list[Foremal]) -> np.ndarray:
    b = bild.copy()
    for i, f in enumerate(foremal):
        c = FARG.get(f.klass, (200, 200, 200))
        cv2.rectangle(b, (f.x, f.y), (f.x + f.b, f.y + f.h), c, 2)
        cv2.putText(b, f"{i} {f.klass} {f.sakerhet:.0%}", (f.x, max(20, f.y - 8)),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, c, 2)
    return b


def skriv_ut(foremal: list[Foremal], ms_hitta: float, ms_klassa: float) -> None:
    print(f"{len(foremal)} föremål (hitta {ms_hitta:.0f} ms, klassa {ms_klassa:.0f} ms)")
    for i, f in enumerate(foremal):
        tvaa = sorted(f.alla.items(), key=lambda kv: -kv[1])[1]
        print(f"  {i}: {f.klass:<9} {f.sakerhet:4.0%}  (näst: {tvaa[0]} {tvaa[1]:.0%})"
              f"  mitt {f.mitt}  {f.b}x{f.h} px")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--kamera", default="USB2.0_CAM1", help="del av kamerans namn")
    parser.add_argument("--tomt", action="store_true", help="spara bilden av tomt bord")
    parser.add_argument("--live", action="store_true", help="ny bild varje sekund")
    parser.add_argument("--bild", type=Path, help="sparad bild i stället för kameran")
    args = parser.parse_args()
    MAPP.mkdir(parents=True, exist_ok=True)

    kam = None if args.bild else Kamera(args.kamera)
    if args.tomt:
        cv2.imwrite(str(TOMT), kam.bild())
        print(f"sparade {TOMT}. Lägg nu ut föremålen och kör utan --tomt.")
        return
    if not TOMT.exists():
        raise SystemExit("ingen bild av tomt bord än: kör med --tomt först")

    t = time.monotonic()
    ogon = Ogon(cv2.imread(str(TOMT)))
    print(f"CLIP laddad på {time.monotonic() - t:.1f} s")
    while True:
        bild = cv2.imread(str(args.bild)) if args.bild else kam.bild()
        t0 = time.monotonic()
        foremal, mask = ogon.titta(bild)
        skriv_ut(foremal, *ogon.ms)
        cv2.imwrite(str(MAPP / "senast.jpg"), rita(bild, foremal))
        cv2.imwrite(str(MAPP / "senast_mask.png"), mask)
        if not args.live:
            print(f"bild: {MAPP / 'senast.jpg'}")
            return
        time.sleep(max(0.0, 1.0 - (time.monotonic() - t0)))


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
