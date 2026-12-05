"""Sorteraren: armen tittar, känner igen, plockar metall och plast till lådan
och skakar på huvudet åt det som inte ska dit.

    source .venv/bin/activate
    python -u harness/live.py --se        # i en egen flik: äger kameran, visar livebilden
    python -u harness/sortera.py          # sorterar tills bordet är klart
    python -u harness/sortera.py --torr   # bara titta och tala om vad den skulle göra

Varje varv: armen går till tittläget och står still, tre bildrutor klassas
och röstar (en enstaka bildruta kan vackla), sedan:
- finns metall eller plast: plocka det närmaste och släpp i lådan
  (det inlärda läget "lada_metall"),
- annars: vänd huvudet mot varje föremål som inte ska plockas och skaka på
  det, en gång per föremål,
- när inget är kvar att göra: klart.

Ingen språkmodell och inget nät under körningen: färdigheterna (se, plocka,
gest) är vanlig Python som kodagenten skrev.

Säkerhet: basen fastspänd, ingen nära armen. Ctrl-C stoppar och armen håller
sitt läge.
"""

import argparse
import os
import time
from pathlib import Path

import cv2
import numpy as np

import greppa
from forsta_rorelse import STANDARDPORT, anslut, leder
from gest import Gester
from greppa import Arm
from kalibrera import ladda, pixel_till_cm
from lar_in import hamta
from plocka import OPPEN, PAN_AXEL, plocka, rikt, till_lage
from se import TOMT, Ogon

REPO = Path(__file__).resolve().parents[1]
LIVE = REPO / "bilder/live.jpg"
PLOCKA = {"metall", "plast"}
LADA = {"metall": "lada_metall", "plast": "lada_metall"}
HALLER = 4.0          # gripdonet stannar över detta när något sitter mellan käftarna


def titta(ogon: Ogon, n: int = 3) -> list[dict]:
    """Klassa n färska bildrutor och låt dem rösta. Föremål som syns i
    minst två av dem räknas, med den klass som fick flest röster."""
    fynd = []
    senast = 0.0
    for _ in range(n):
        while LIVE.stat().st_mtime == senast:      # vänta på en ny bildruta från live.py
            time.sleep(0.05)
        senast = LIVE.stat().st_mtime
        bild = cv2.imread(str(LIVE))
        if bild is None:
            continue
        foremal, _ = ogon.titta(bild)
        fynd.append(foremal)
    grupper: list[dict] = []
    for foremal in fynd:
        for f in foremal:
            for g in grupper:
                if np.hypot(f.mitt[0] - g["mitt"][0], f.mitt[1] - g["mitt"][1]) < 40:
                    g["roster"].append(f.klass)
                    break
            else:
                grupper.append({"mitt": f.mitt, "roster": [f.klass]})
    ut = []
    for g in grupper:
        if len(g["roster"]) >= 2:
            klass = max(set(g["roster"]), key=g["roster"].count)
            ut.append({"mitt": g["mitt"], "klass": klass, "roster": g["roster"]})
    return ut


def skaka_mot(arm: Arm, gester: Gester, x: float, y: float) -> None:
    """Vänd huvudet mot (x, y) cm, skaka nej, vänd tillbaka."""
    mal = PAN_AXEL + np.array([x / 100, y / 100, 0.15])
    ny, _ = arm.kin.ik(arm.plan, mal, rikt(x, y))
    start = leder(arm.robot)["shoulder_pan"]
    gester.bana.glid({"shoulder_pan": ny["shoulder_pan"]}, 0.6)
    gester.nej()
    gester.bana.glid({"shoulder_pan": start}, 0.6)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--torr", action="store_true", help="titta och berätta, armen rör sig inte")
    parser.add_argument("--varv", type=int, default=8, help="högst så här många varv")
    parser.add_argument("--port", default=os.environ.get("ARM_PORT", STANDARDPORT))
    args = parser.parse_args()

    if time.time() - LIVE.stat().st_mtime > 3:
        raise SystemExit("bilder/live.jpg är gammal: starta python -u harness/live.py --se först")
    H = ladda()
    ogon = Ogon(cv2.imread(str(TOMT)))
    titta_lage = hamta("titta")
    greppa.MAX_SLAP = 12.0

    if args.torr:
        for f in titta(ogon):
            x, y = pixel_till_cm(H, *f["mitt"])
            gor = "plocka" if f["klass"] in PLOCKA else "skaka nej"
            print(f"  {f['klass']:<10} vid ({x:5.1f}, {y:5.1f}) cm -> {gor}   röster {f['roster']}")
        return

    print("Kontrollera: basen fastspänd, fritt runt armen. Ctrl-C avbryter.")
    for n in range(3, 0, -1):
        print(f"  startar om {n} ...", flush=True)
        time.sleep(1)
    robot = anslut(args.port, steg=None)
    arm = Arm(robot)
    gester = Gester(robot, 1.0)
    nekade: list[tuple[float, float]] = []
    forsok: dict[tuple[int, int], int] = {}
    t0 = time.monotonic()
    try:
        for varv in range(1, args.varv + 1):
            print(f"\nvarv {varv}: tittar")
            till_lage(arm, titta_lage, 2.0)
            arm.gripdon(OPPEN, 0.4)
            time.sleep(1.2)                       # låt armen sätta sig innan bilden
            foremal = []
            for f in titta(ogon):
                x, y = pixel_till_cm(H, *f["mitt"])
                foremal.append({**f, "x": x, "y": y})
                print(f"  ser {f['klass']:<10} vid ({x:5.1f}, {y:5.1f}) cm   röster {f['roster']}")

            plock = [f for f in foremal if f["klass"] in PLOCKA
                     and forsok.get((round(f["x"]), round(f["y"])), 0) < 2]
            if plock:
                f = min(plock, key=lambda f: np.hypot(f["x"], f["y"]))   # närmast basen först
                nyckel = (round(f["x"]), round(f["y"]))
                forsok[nyckel] = forsok.get(nyckel, 0) + 1
                print(f"  plockar {f['klass']} vid ({f['x']:.1f}, {f['y']:.1f}) cm")
                g = plocka(arm, f["x"], f["y"])
                if g > HALLER:
                    print(f"  fick tag i den, till lådan")
                    till_lage(arm, hamta(LADA[f["klass"]]), 2.0)
                    arm.gripdon(OPPEN, 0.4)
                    time.sleep(0.3)
                else:
                    print("  missade, försöker igen nästa varv")
                continue

            nya = [f for f in foremal
                   if all(np.hypot(f["x"] - a, f["y"] - b) > 4 for a, b in nekade)]
            if nya:
                for f in nya:
                    print(f"  nej till {f['klass']} vid ({f['x']:.1f}, {f['y']:.1f}) cm")
                    skaka_mot(arm, gester, f["x"], f["y"])
                    nekade.append((f["x"], f["y"]))
                continue

            print("  inget kvar att göra")
            break
        till_lage(arm, titta_lage, 2.0)
        print(f"\nklart på {time.monotonic() - t0:.0f} s")
    except KeyboardInterrupt:
        print("\nAVBRUTET: armen håller sitt nuvarande läge")
    finally:
        robot.disconnect()


if __name__ == "__main__":
    main()
