"""Precision: hur nära hamnar spetsen där kinematiken tror att den är?

    source .venv/bin/activate
    python -u harness/precision.py                  # gradförskjutningen rättad, P = 16
    python -u harness/precision.py --p 32           # styvare servon
    python -u harness/precision.py --utan-rattning  # som i går, för jämförelse

Förberedelse: rita kryss på ett papper på bordet, mätta från mitten av armens
vridbara bas (pan-axeln): x rakt framåt från armen, y åt sidan. Punkterna
står i PUNKTER_CM. Spetsen (mitt mellan käftarnas toppar) stannar --hojd över
varje kryss. Mät hur långt från krysset den är, framåt/bakåt och åt sidan,
och mät höjden. Tryck Enter för nästa punkt.

Säkerhet: basen fastspänd, ingen nära armen. Mellan punkterna lyfter armen
till 10 cm. Sjunker armen mer än 15 grader avbryts det. Ctrl-C stoppar och armen håller sitt läge.
"""

import argparse
import os
import time

import numpy as np

from forsta_rorelse import STANDARDPORT, anslut, leder
import greppa
from greppa import TITT_POS, Arm, riktning

PUNKTER_CM = [(20, 0), (28, 0), (20, 8), (20, -8)]
PAN_AXEL = np.array([0.0388, 0.0, 0.0])     # pan-axeln i URDF:ens basram (base_link)
OVER = 0.10


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--p", type=int, default=16, help="servonas P, 16 eller 32")
    parser.add_argument("--utan-rattning", action="store_true")
    parser.add_argument("--hojd", type=float, default=6.0, help="cm över bordet, börja högt")
    parser.add_argument("--port", default=os.environ.get("ARM_PORT", STANDARDPORT))
    args = parser.parse_args()

    print(f"P = {args.p}, gradförskjutningen {'INTE ' if args.utan_rattning else ''}rättad")
    print("Kontrollera: basen fastspänd, fritt runt armen. Ctrl-C avbryter.")
    for n in range(3, 0, -1):
        print(f"  startar om {n} ...", flush=True)
        time.sleep(1)

    hojd = args.hojd / 100
    # Mätningen ska visa hur mycket armen sjunker, så spärren får ge mer
    # utrymme än i greppet (8 grader). Höjden över kryssen är marginalen.
    greppa.MAX_SLAP = 15.0
    robot = anslut(args.port, steg=None, p=args.p)
    arm = Arm(robot, rattning=not args.utan_rattning)
    try:
        # Direkt från viloläget till tittläget i ledrummet. Banan stiger hela
        # vägen (armbåge och handled lyfter, axeln står nästan still), medan
        # det utsträckta mittläget fick axelservot att gå i överlastskydd.
        # ga_led vägrar här eftersom viloläget i sig ligger nära bordet.
        print("går till tittläget")
        titt, _ = arm.kin.ik(arm.plan, TITT_POS, riktning(0))
        arm.bana.glid(titt, 2.5)
        arm.plan = titt
        print(f"  framme, släp {arm.vanta():.1f} grader")
        for i, (x, y) in enumerate(PUNKTER_CM, start=1):
            mal = PAN_AXEL + np.array([x / 100, y / 100, hojd])
            pan = np.degrees(np.arctan2(y, x))      # sett från pan-axeln, armen kan bara peka i det planet
            rikt = riktning(pan)
            # mellan punkterna i ledrummet: en rak linje i rummet skulle vrida
            # gripriktningen ur planet armen kan peka i
            arm.ga_led(mal + [0, 0, OVER - hojd], rikt, sek=1.5)
            slap = arm.ga(mal, rikt)
            nu = leder(robot)
            print(f"\npunkt {i}: x = {x} cm framåt, y = {y} cm åt sidan, spetsen ska vara {args.hojd:.0f} cm över bordet")
            print(f"  släp {slap:.1f} grader, leder: {({k: round(v, 1) for k, v in nu.items()})}")
            input("  mät och tryck Enter ")
            arm.ga(mal + [0, 0, OVER - hojd], rikt)
        print("\ntillbaka till tittläget")
        arm.ga_led(TITT_POS, riktning(0))
    except KeyboardInterrupt:
        print("\nAVBRUTET: armen håller sitt nuvarande läge")
    finally:
        robot.disconnect()


if __name__ == "__main__":
    main()
