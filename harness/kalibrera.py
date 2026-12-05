"""Kalibrera handledskameran i tittläget: pixel i bilden -> centimeter på bordet.

    source .venv/bin/activate
    python harness/kalibrera.py                     # använder bilder/se/tomt.jpg
    python harness/kalibrera.py --bild bilder/live.jpg

Papperet har sex kryss, mätta från mitten av armens vridbara bas (pan-axeln):
två rader på 20 och 28 cm rakt fram, var och en med ett kryss i mitten och
ett 8 cm åt vardera sidan. Skriptet hittar kryssen i bilden (mörka, tunna
streck av rätt storlek), sorterar dem i rader och kolumner och räknar en
homografi. Resultatet sparas i harness/kalibrering.json, och en bild med
kryssen utritade i bilder/kalibrering.jpg: titta på den innan du litar på
siffrorna.

Gäller bara i det inlärda tittläget ("titta" i poser.json): flyttas armen,
kameran eller papperet måste det göras om.
"""

import argparse
import json
from pathlib import Path

import cv2
import numpy as np

REPO = Path(__file__).resolve().parents[1]
UT = Path(__file__).resolve().parent / "kalibrering.json"

# (framåt, åt vänster) i cm från pan-axeln, i ordningen rad för rad, vänster till höger i bilden
RADER_CM = {28: [(28, 8), (28, 0), (28, -8)], 20: [(20, 8), (20, 0), (20, -8)]}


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
        if 25 <= b <= 110 and 25 <= h <= 110 and 0.6 < b / h < 1.7 and fyllnad < 0.45:
            ut.append((float(mitt[i][0]), float(mitt[i][1])))
    return ut


def ordna(kryss: list[tuple[float, float]]) -> tuple[list, list]:
    """Två rader om tre: övre raden i bilden är längst fram (28 cm)."""
    if len(kryss) != 6:
        raise SystemExit(f"hittade {len(kryss)} kryss, behöver 6. Titta i bilder/kalibrering.jpg")
    efter_y = sorted(kryss, key=lambda p: p[1])
    pixlar, cm = [], []
    for rad, fram in ((efter_y[:3], 28), (efter_y[3:], 20)):
        for p, mal in zip(sorted(rad, key=lambda p: p[0]), RADER_CM[fram]):
            pixlar.append(p)
            cm.append(mal)
    return pixlar, cm


def ladda() -> np.ndarray:
    return np.array(json.loads(UT.read_text())["H"])


def pixel_till_cm(H: np.ndarray, px: float, py: float) -> tuple[float, float]:
    p = H @ np.array([px, py, 1.0])
    return float(p[0] / p[2]), float(p[1] / p[2])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--bild", type=Path, default=REPO / "bilder/se/tomt.jpg")
    parser.add_argument("--kryss", nargs=6, metavar="X,Y",
                        help="kryssens pixlar för hand, om sökningen misslyckas (skuggor som nuddar)")
    args = parser.parse_args()

    bild = cv2.imread(str(args.bild))
    if args.kryss:
        kryss = [tuple(float(v) for v in k.split(",")) for k in args.kryss]
    else:
        kryss = hitta_kryss(bild)
    rit = bild.copy()
    for x, y in kryss:
        cv2.drawMarker(rit, (int(x), int(y)), (0, 0, 255), cv2.MARKER_CROSS, 30, 2)
    (REPO / "bilder").mkdir(exist_ok=True)
    cv2.imwrite(str(REPO / "bilder/kalibrering.jpg"), rit)

    pixlar, cm = ordna(kryss)
    H, _ = cv2.findHomography(np.float32(pixlar), np.float32(cm))
    fel = [np.hypot(*(np.array(pixel_till_cm(H, *p)) - c)) for p, c in zip(pixlar, cm)]
    for p, c in zip(pixlar, cm):
        cv2.putText(rit, f"{c[0]},{c[1]}", (int(p[0]) + 8, int(p[1]) - 8),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 255), 1)
    cv2.imwrite(str(REPO / "bilder/kalibrering.jpg"), rit)
    UT.write_text(json.dumps({"lage": "titta", "pixlar": pixlar, "cm": cm, "H": H.tolist()}, indent=1) + "\n")
    print("kryss (pixel -> cm):")
    for p, c in zip(pixlar, cm):
        print(f"  ({p[0]:5.1f}, {p[1]:5.1f}) -> {c}")
    print(f"största återprojektionsfel {max(fel):.2f} cm. Sparat i {UT}, bild i bilder/kalibrering.jpg")


if __name__ == "__main__":
    main()
