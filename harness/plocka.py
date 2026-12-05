"""Plocka: från tittläget ner till ett föremål, greppa, lyft, släpp i lådan.

    source .venv/bin/activate
    python -u harness/plocka.py --bord 20,0            # plocka vid 20 cm fram, 0 åt sidan
    python -u harness/plocka.py --pixel 351,341        # där föremålet syns i bilden
    python -u harness/plocka.py --bord 20,0 --torr     # bara räkna, armen rör sig inte
    python -u harness/plocka.py --bord 20,0 --lada metall   # släpp i lådan "lada_metall"

Koordinater i cm från mitten av armens vridbara bas: framåt, och åt vänster
sett bakifrån armen. --pixel räknas om med kalibreringen (kalibrera.py),
som bara gäller i tittläget.

Rörelsen: gripdonet öppnas, spetsen går ovanför föremålet (7 cm upp) i
ledrummet, sedan rakt ner till greppet, stänger, lyfter rakt upp. Med
--lada går armen till det inlärda läget "lada_NAMN" och släpper. Sist
tillbaka till tittläget.

Säkerhet: basen fastspänd, ingen nära armen. Spetsen går aldrig under
GREPP. Sjunker en led mer än 12 grader avbryts det. Ctrl-C stoppar.
"""

import argparse
import os
import time

import numpy as np

import greppa
from forsta_rorelse import STANDARDPORT, anslut, leder
from greppa import ARM, Arm
from lar_in import hamta

PAN_AXEL = np.array([0.0388, 0.0, 0.0])    # pan-axeln i URDF:ens basram
LUTNING = 65.0       # gripriktningen, grader under vågrätt (nästan rakt ner)
OVER = 0.07          # m över bordet innan och efter greppet
GREPP = 0.025        # m, spetsens höjd när gripdonet stängs
OPPEN = 70.0         # gripdonet, LeRobots 0-100
STANGD = 0.0


def rikt(x_cm: float, y_cm: float) -> np.ndarray:
    """Gripriktningen i planet genom pan-axeln (armen kan bara peka där)."""
    p, l = np.arctan2(y_cm, x_cm), np.deg2rad(LUTNING)
    return np.array([np.cos(l) * np.cos(p), np.cos(l) * np.sin(p), -np.sin(l)])


def ga_led(arm: Arm, mal: np.ndarray, r: np.ndarray, sek: float, zmin: float = 0.04) -> float:
    """Som Arm.ga_led men med lägre golv: tittläget ligger själv under 8 cm."""
    ny, fel = arm.kin.ik(arm.plan, mal, r)
    if fel > 0.004:
        raise SystemExit(f"ik når inte {np.round(mal * 100, 1)} cm (fel {fel * 1000:.1f} mm)")
    for t in np.linspace(0, 1, 40):
        p, _ = arm.kin.fk({k: arm.plan[k] + (ny[k] - arm.plan[k]) * t for k in ARM})
        if p[2] < zmin:
            raise SystemExit(f"banan går ner till {p[2] * 100:.1f} cm över bordet, avbryter")
    arm.plan = ny
    arm.glid(sek)
    return arm.vanta()


def till_lage(arm: Arm, lage: dict[str, float], sek: float = 2.0) -> float:
    """Till ett inlärt läge i ledrummet (gripdonet rörs inte).

    Handleden orkar inte vika sig långt samtidigt som resten rör sig: den
    fastnade två gånger runt 13° och gick i överlastskydd. Stora
    handledsrörelser görs därför för sig, långsamt: ska handleden vikas ner
    går resten först (spetsen stannar högt), ska den vikas upp går den först.
    Sedan väntar armen in målet utan Arm.vanta(), vars extra kraft utlöste
    skyddet.
    """
    nu = leder(arm.robot)
    ovrigt = {k: lage[k] for k in ARM if k != "wrist_flex"}
    hand = {"wrist_flex": lage["wrist_flex"]}
    andring = lage["wrist_flex"] - nu["wrist_flex"]
    if andring > 25:
        arm.bana.glid(ovrigt, sek)
        arm.bana.glid(hand, 3.0)
    elif andring < -25:
        arm.bana.glid(hand, 2.0)
        arm.bana.glid(ovrigt, sek)
    else:
        arm.bana.glid({k: lage[k] for k in ARM}, sek)
    arm.plan = {k: lage[k] for k in ARM}
    arm.korr = {k: 0.0 for k in ARM}
    slut = time.monotonic() + 4.0
    while True:
        nu = leder(arm.robot)
        slap = max(abs(nu[k] - lage[k]) for k in ARM)
        if slap < 4.0 or time.monotonic() > slut:
            return slap
        time.sleep(0.05)


def plocka(arm: Arm, x_cm: float, y_cm: float) -> float:
    """Greppa vid (x, y) cm och lyft. Ger gripdonets läge efter stängning:
    står det kvar en bit från STANGD sitter något mellan käftarna."""
    r = rikt(x_cm, y_cm)
    mal = PAN_AXEL + np.array([x_cm / 100, y_cm / 100, GREPP])
    over = mal + [0, 0, OVER - GREPP]
    arm.gripdon(OPPEN, 0.5)
    print(f"  ovanför ({x_cm:.1f}, {y_cm:.1f}) cm, släp {ga_led(arm, over, r, 1.5):.1f} grader")
    print(f"  ner, släp {arm.ga(mal, r):.1f} grader")
    g = arm.gripdon(STANGD, 0.6)
    print(f"  greppar: gripdonet stannade på {g:.0f}")
    print(f"  upp, släp {arm.ga(over, r):.1f} grader")
    return g


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    plats = parser.add_mutually_exclusive_group(required=True)
    plats.add_argument("--bord", metavar="X,Y", help="cm fram, cm åt vänster")
    plats.add_argument("--pixel", metavar="X,Y", help="pixel i tittlägets bild")
    parser.add_argument("--lada", help="släpp i det inlärda läget lada_NAMN")
    parser.add_argument("--torr", action="store_true", help="bara räkna, ingen arm")
    parser.add_argument("--port", default=os.environ.get("ARM_PORT", STANDARDPORT))
    args = parser.parse_args()

    if args.pixel:
        from kalibrera import ladda, pixel_till_cm
        x, y = pixel_till_cm(ladda(), *(float(v) for v in args.pixel.split(",")))
        print(f"pixel {args.pixel} -> ({x:.1f}, {y:.1f}) cm")
    else:
        x, y = (float(v) for v in args.bord.split(","))
    titta = hamta("titta")
    greppa.MAX_SLAP = 12.0

    if args.torr:
        from gest import Latsasarm
        robot = Latsasarm()
        robot.pos.update(titta)
    else:
        print("Kontrollera: basen fastspänd, fritt runt armen. Ctrl-C avbryter.")
        for n in range(3, 0, -1):
            print(f"  startar om {n} ...", flush=True)
            time.sleep(1)
        robot = anslut(args.port, steg=None)

    arm = Arm(robot)
    if args.torr:
        arm.bana.fart = 20
    try:
        print("till tittläget")
        till_lage(arm, titta, 1.5)
        print(f"plockar vid ({x:.1f}, {y:.1f}) cm")
        plocka(arm, x, y)
        if args.lada:
            print(f"till lådan {args.lada}")
            till_lage(arm, hamta(f"lada_{args.lada}"), 2.0)
            arm.gripdon(OPPEN, 0.4)
        print("tillbaka till tittläget")
        till_lage(arm, titta, 2.0)
        print("klart:", {k: round(v, 1) for k, v in leder(robot).items()})
    except KeyboardInterrupt:
        print("\nAVBRUTET: armen håller sitt nuvarande läge")
    finally:
        if not args.torr:
            robot.disconnect()


if __name__ == "__main__":
    main()
