"""Lär in ett läge för hand: momentet släpps, du för armen dit, Enter sparar.

    source .venv/bin/activate
    python -u harness/lar_in.py titta           # sparar läget "titta" i harness/poser.json
    python -u harness/lar_in.py titta --bild    # tar också en bild med handledskameran

Efter Enter slås momentet på igen och armen håller läget. Lägena används av
skripten med `poser.hamta("titta")`.

Säkerhet: HÅLL I ARMEN när momentet släpps, annars faller den.
"""

import argparse
import json
import os
import shutil
import time
from pathlib import Path

import cv2

from forsta_rorelse import REPO, STANDARDPORT, anslut, leder

POSER = Path(__file__).resolve().parent / "poser.json"


def hamta(namn: str) -> dict[str, float]:
    return json.loads(POSER.read_text())[namn]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("namn", help="lägets namn, till exempel titta")
    parser.add_argument("--bild", action="store_true", help="ta en bild med handledskameran")
    parser.add_argument("--vanta", type=float, default=0,
                        help="sekunder att föra armen i stället för Enter (när ingen terminal finns)")
    parser.add_argument("--port", default=os.environ.get("ARM_PORT", STANDARDPORT))
    args = parser.parse_args()

    robot = anslut(args.port, steg=None)
    try:
        if not args.vanta:
            input("HÅLL I ARMEN och tryck Enter, då släpps momentet: ")
        print("HÅLL I ARMEN. Momentet släpps om 3 s, Ctrl-C avbryter.")
        for n in range(3, 0, -1):
            print(f"  {n} ...", flush=True)
            time.sleep(1)
        robot.bus.disable_torque(num_retry=3)
        if args.vanta:
            print(f"Momentet är av. För armen till läget '{args.namn}' och håll den still.", flush=True)
            for n in range(int(args.vanta), 0, -1):
                print(f"  läser läget om {n} ...", flush=True)
                time.sleep(1)
        else:
            input(f"Momentet är av. För armen till läget '{args.namn}', håll den still och tryck Enter: ")

        lage = leder(robot)
        # mål = där armen står, sedan moment på: armen håller läget utan ryck
        robot.bus.sync_write("Goal_Position",
                             robot.bus.sync_read("Present_Position", normalize=False, num_retry=3),
                             normalize=False)
        robot.bus.enable_torque(num_retry=3)
        print("momentet är på, armen håller läget (släpp försiktigt)")

        poser = json.loads(POSER.read_text()) if POSER.exists() else {}
        poser[args.namn] = {k: round(v, 1) for k, v in lage.items()}
        POSER.write_text(json.dumps(poser, indent=2, ensure_ascii=False) + "\n")
        print(f"sparade '{args.namn}':", poser[args.namn])

        if args.bild:
            fil = REPO / "bilder" / f"{args.namn}.jpg"
            fil.parent.mkdir(exist_ok=True)
            live = REPO / "bilder/live.jpg"
            time.sleep(0.6)                     # en färsk bildruta efter att armen stannat
            if live.exists() and time.time() - live.stat().st_mtime < 2:
                shutil.copy(live, fil)          # live.py äger kameran, ta dess senaste bild
            else:
                from se import Kamera
                cv2.imwrite(str(fil), Kamera().bild())
            print(f"bild: {fil}")
    except KeyboardInterrupt:
        print("\nAVBRUTET")
    finally:
        robot.disconnect()


if __name__ == "__main__":
    main()
