"""Kalibrera handledskameran i tittläget: pixel i bilden -> centimeter på bordet.

    source .venv/bin/activate
    python harness/kalibrera.py                     # använder bilder/se/tomt.jpg
    python harness/kalibrera.py --bild bilder/live.jpg
    python harness/kalibrera.py --kryss 105,345 342,325 328,141 577,311   # för hand
    python harness/kalibrera.py --papper-flyttat    # papperet flyttat, kameran inte

Papperet har fyra kryss, mätta från mitten av armens vridbara bas
(pan-axeln): tre på en rad 20 cm fram (8 cm åt vänster, mitten, 8 cm åt
höger) och ett 28 cm fram i mitten. Skriptet hittar kryssen i bilden (mörka,
tunna streck av rätt storlek). Hittar det fler kandidater än fyra prövas
alla fyrtal, och det som passar papperets form bäst vinner. Tre av kryssen
ligger på en rad, så det blir en affin avbildning (ingen homografi).

Resultatet sparas i harness/kalibrering.json, och en bild med kryssen
utritade i bilder/kalibrering.jpg: titta på den innan du litar på siffrorna.

Gäller bara i det inlärda tittläget ("titta" i poser.json): flyttas armen,
kameran eller papperet måste det göras om.
"""

import argparse
import itertools
import json
from pathlib import Path

import cv2
import numpy as np

REPO = Path(__file__).resolve().parents[1]
UT = Path(__file__).resolve().parent / "kalibrering.json"

# (framåt, åt vänster) i cm från pan-axeln, uppmätt: det översta krysset i
# bilden först, sedan raden vänster till höger i bilden
KRYSS_MATT = [(28, 0), (20, 8), (20, 0), (20, -8)]
# hur långt papperet har flyttats sedan det mättes (kalibrera.py --papper-flyttat)
PAPPER = Path(__file__).resolve().parent / "papper.json"


def papper_flytt() -> tuple[float, float]:
    try:
        d = json.loads(PAPPER.read_text())
        return float(d["fram_cm"]), float(d["vanster_cm"])
    except (OSError, KeyError, ValueError):
        return 0.0, 0.0


def kryss_cm() -> list[tuple[float, float]]:
    fx, fy = papper_flytt()
    return [(x + fx, y + fy) for x, y in KRYSS_MATT]
MAX_FEL = 0.4        # cm, sämsta tillåtna återprojektionsfel


def hitta_kryss(bild: np.ndarray) -> list[tuple[float, float]]:
    """Mitten på mörka, tunna, ungefär kvadratiska streckfigurer."""
    gra = cv2.cvtColor(bild, cv2.COLOR_BGR2GRAY)
    # blyerts är mörkare än omgivningen lokalt, även i skuggan
    mork = cv2.adaptiveThreshold(gra, 255, cv2.ADAPTIVE_THRESH_MEAN_C, cv2.THRESH_BINARY_INV, 31, 25)
    mork = cv2.morphologyEx(mork, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    n, _, stats, mitt = cv2.connectedComponentsWithStats(mork)
    ut = []
    for i in range(1, n):
        x, y, b, h, yta = stats[i]
        fyllnad = yta / (b * h)
        # 12 px räcker när armen tittar från högt upp och kryssen blir små
        if 12 <= b <= 110 and 12 <= h <= 110 and 0.6 < b / h < 1.7 and fyllnad < 0.45:
            ut.append((float(mitt[i][0]), float(mitt[i][1])))
    return ut


def ordna(fyra: list[tuple[float, float]]) -> list[tuple[float, float]]:
    """Översta krysset i bilden är det längst fram, resten vänster till höger."""
    topp = min(fyra, key=lambda p: p[1])
    rad = sorted((p for p in fyra if p is not topp), key=lambda p: p[0])
    return [topp, *rad]


def anpassa(pixlar: list[tuple[float, float]]) -> tuple[np.ndarray, float]:
    """Affin avbildning med minsta kvadrat. Ger 3x3-matrisen och största felet i cm."""
    A = np.array([[x, y, 1.0] for x, y in pixlar])
    M, *_ = np.linalg.lstsq(A, np.array(kryss_cm(), float), rcond=None)
    H = np.vstack([M.T, [0.0, 0.0, 1.0]])
    fel = max(np.hypot(*(np.array(pixel_till_cm(H, *p)) - c)) for p, c in zip(pixlar, kryss_cm()))
    return H, float(fel)


def rimlig(pixlar: list[tuple[float, float]]) -> bool:
    """Ser fyrtalet ut som papperet? Raden nästan vågrät i bilden, mittkrysset
    mitt emellan, och det främre krysset rakt ovanför mitten, ungefär lika
    långt bort som halva raden (8 cm mot 8 cm, med lite perspektiv)."""
    topp, v, m, h = (np.array(p) for p in pixlar)
    rad = h - v
    langd = np.linalg.norm(rad)
    if langd < 20 or abs(np.degrees(np.arctan2(rad[1], rad[0]))) > 25:
        return False
    if np.linalg.norm(m - (v + h) / 2) > 0.15 * langd:
        return False
    upp = topp - m
    vinkel = np.degrees(np.arccos(np.clip(upp @ rad / (np.linalg.norm(upp) * langd + 1e-9), -1, 1)))
    return upp[1] < 0 and 60 < vinkel < 120 and 0.4 < np.linalg.norm(upp) / (langd / 2) < 1.6


def basta(kandidater: list[tuple[float, float]]) -> tuple[list, np.ndarray, float]:
    """Det fyrtal kandidater som passar papperets form bäst."""
    if len(kandidater) < 4:
        raise SystemExit(f"hittade {len(kandidater)} kryss, behöver 4. Titta i bilder/kalibrering.jpg")
    if len(kandidater) > 12:
        raise SystemExit(f"{len(kandidater)} kandidater, för många: ange kryssen med --kryss")
    bast = None
    for fyra in itertools.combinations(kandidater, 4):
        pixlar = ordna(list(fyra))
        if not rimlig(pixlar):
            continue
        H, fel = anpassa(pixlar)
        if bast is None or fel < bast[2]:
            bast = (pixlar, H, fel)
    if bast is None:
        raise SystemExit("inga fyra kandidater ser ut som papperets kryss: ange dem med --kryss")
    return bast


def ladda() -> np.ndarray:
    return np.array(json.loads(UT.read_text())["H"])


def pixel_till_cm(H: np.ndarray, px: float, py: float) -> tuple[float, float]:
    p = H @ np.array([px, py, 1.0])
    return float(p[0] / p[2]), float(p[1] / p[2])


def mat_flytt(pixlar: list) -> None:
    """Papperet har flyttats men inte kameran: den gamla kalibreringen säger
    var kryssen ligger nu. Sparar flytten i papper.json."""
    H0 = ladda()
    nu = np.array([pixel_till_cm(H0, *p) for p in pixlar])
    d = (nu - np.array(kryss_cm())).mean(axis=0)
    rest = max(np.hypot(*(n - np.array(c) - d)) for n, c in zip(nu, kryss_cm()))
    print(f"papperet har flyttats {d[0]:+.1f} cm fram och {d[1]:+.1f} cm åt vänster (rest {rest:.1f} cm)")
    if rest > 1.0:
        raise SystemExit("papperet verkar ha vridits, inte bara flyttats: mät kryssen i stället")
    fx, fy = papper_flytt()
    PAPPER.write_text(json.dumps({"fram_cm": round(fx + d[0], 1), "vanster_cm": round(fy + d[1], 1)}) + "\n")


def kalibrera(bild: np.ndarray, kryss: list | None = None, papper_flyttat: bool = False) -> float:
    """Hitta kryssen, spara avbildningen och en bild med kryssen utritade.
    Ger största felet i cm; sparar inte om det är för stort."""
    kandidater = kryss if kryss else hitta_kryss(bild)
    rit = bild.copy()
    for x, y in kandidater:
        cv2.drawMarker(rit, (int(x), int(y)), (0, 160, 255), cv2.MARKER_CROSS, 20, 1)
    (REPO / "bilder").mkdir(exist_ok=True)
    cv2.imwrite(str(REPO / "bilder/kalibrering.jpg"), rit)

    pixlar, H, fel = basta(kandidater)
    if papper_flyttat:
        mat_flytt(pixlar)
        pixlar, H, fel = basta(kandidater)
    for p, c in zip(pixlar, kryss_cm()):
        cv2.drawMarker(rit, (int(p[0]), int(p[1])), (0, 0, 255), cv2.MARKER_CROSS, 30, 2)
        cv2.putText(rit, f"{c[0]},{c[1]}", (int(p[0]) + 8, int(p[1]) - 8),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 255), 1)
    cv2.imwrite(str(REPO / "bilder/kalibrering.jpg"), rit)
    print(f"{len(kandidater)} kandidater, valda kryss (pixel -> cm):")
    for p, c in zip(pixlar, kryss_cm()):
        print(f"  ({p[0]:5.1f}, {p[1]:5.1f}) -> {c}")
    print(f"största återprojektionsfel {fel:.2f} cm, bild i bilder/kalibrering.jpg")
    if fel > MAX_FEL:
        raise SystemExit("för stort fel, sparar inte: titta i bilden och ange kryssen med --kryss")
    UT.write_text(json.dumps({"lage": "titta", "typ": "affin från fyra kryss", "pixlar": pixlar,
                              "cm": kryss_cm(), "H": H.tolist()}, indent=1) + "\n")
    print(f"sparat i {UT}")
    return fel


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--bild", type=Path, default=REPO / "bilder/se/tomt.jpg")
    parser.add_argument("--kryss", nargs=4, metavar="X,Y",
                        help="kryssens pixlar för hand, om sökningen misslyckas (skuggor som nuddar)")
    parser.add_argument("--papper-flyttat", action="store_true",
                        help="papperet har flyttats, kameran inte: mät flytten med den gamla kalibreringen")
    args = parser.parse_args()

    bild = cv2.imread(str(args.bild))
    if bild is None:
        raise SystemExit(f"kan inte läsa {args.bild}")
    kryss = [tuple(float(v) for v in k.split(",")) for k in args.kryss] if args.kryss else None
    kalibrera(bild, kryss, args.papper_flyttat)


if __name__ == "__main__":
    main()
