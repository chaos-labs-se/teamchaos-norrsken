"""Ny bild av tomt bord och ny kalibrering, i tittläget som armen faktiskt når.

    source .venv/bin/activate
    python -u harness/live.py --se      # i en egen flik, äger kameran
    python -u harness/ny_tomt.py

1. Enter: armen går till tittläget (ingen får hålla i den).
2. Ta bort allt från papperet, Enter: bilden av tomt bord sparas och
   kryssen kalibreras från den.
3. Lägg tillbaka föremålen. live.py läser in den nya bilden själv.

Kör det när något har ändrats i bild: lådan, en servett, papperet, ljuset.
Bilden tas i läget armen når med till_lage, samma rörelse som sorteraren
gör, så att sorteraren ser samma bild som igenkänningen jämför mot.
"""

import argparse
import os
import shutil
import time

import cv2

from forsta_rorelse import REPO, STANDARDPORT, anslut, leder
from greppa import Arm
from kalibrera import kalibrera
from lar_in import hamta
from plocka import till_lage
from se import TOMT

LIVE = REPO / "bilder/live.jpg"


def farsk_bild(efter: float) -> None:
    """Vänta tills live.py har skrivit en bildruta efter tidpunkten."""
    slut = time.time() + 5
    while LIVE.stat().st_mtime < efter:
        if time.time() > slut:
            raise SystemExit("ingen ny bild från live.py: kör python -u harness/live.py --se")
        time.sleep(0.05)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--papper-flyttat", action="store_true",
                        help="papperet har flyttats sedan förra kalibreringen (se kalibrera.py)")
    parser.add_argument("--port", default=os.environ.get("ARM_PORT", STANDARDPORT))
    args = parser.parse_args()
    if time.time() - LIVE.stat().st_mtime > 3:
        raise SystemExit("bilder/live.jpg är gammal: starta python -u harness/live.py --se först")

    input("Armen går till tittläget. Ingen får hålla i den. Tryck Enter för att starta: ")
    for n in range(3, 0, -1):
        print(f"  startar om {n} ...", flush=True)
        time.sleep(1)
    robot = anslut(args.port, steg=None)
    try:
        slap = till_lage(Arm(robot), hamta("titta"), 2.0)
        print(f"i tittläget, släp {slap:.1f} grader:", {k: round(v, 1) for k, v in leder(robot).items()})
    finally:
        robot.disconnect()

    input("Ta bort allt från papperet, håll händer och skuggor borta och tryck Enter: ")
    farsk_bild(time.time() + 0.6)            # en bildruta tagen efter Enter
    TOMT.parent.mkdir(parents=True, exist_ok=True)
    tmp = TOMT.with_suffix(".tmp.jpg")
    shutil.copy(LIVE, tmp)
    os.replace(tmp, TOMT)
    print(f"sparade {TOMT}")
    kalibrera(cv2.imread(str(TOMT)), papper_flyttat=args.papper_flyttat)
    print("Klart. Lägg tillbaka föremålen.")


if __name__ == "__main__":
    main()
