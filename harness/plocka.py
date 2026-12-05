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
OVER = 0.07          # m över bordet innan och efter greppet (verklig höjd)
GREPP = 0.01         # m, spetsens verkliga höjd när gripdonet stängs
# Var spetsen verkligen är minus var modellen tror att den är, i cm (fram,
# vänster, upp). Mätt 2026-12-05 i det höga tittläget: spetsen fördes för
# hand till nedre mittkrysset två gånger, modellen sa (20.7, 4.0, 2.1) och
# (19.2, 4.3, 1.9) när den var vid (24.8, 0.5, 0). Utan den hamnade greppen
# 5 cm för långt bort och 4 cm åt höger: klon tog lådkanten och sköt folien.
KORR_CM = np.array([4.9, -3.6, -2.0])
OPPEN = 70.0         # gripdonet, LeRobots 0-100
STANGD = 0.0


def modell(x_cm: float, y_cm: float, z_m: float) -> tuple[np.ndarray, np.ndarray]:
    """Verklig punkt på bordet (cm fram, cm vänster, m upp) till modellens
    mål och gripriktning."""
    mx, my = x_cm - KORR_CM[0], y_cm - KORR_CM[1]
    mal = PAN_AXEL + np.array([mx / 100, my / 100, z_m - KORR_CM[2] / 100])
    return mal, rikt(mx, my)


def rikt(x_cm: float, y_cm: float) -> np.ndarray:
    """Gripriktningen i planet genom pan-axeln (armen kan bara peka där)."""
    p, l = np.arctan2(y_cm, x_cm), np.deg2rad(LUTNING)
    return np.array([np.cos(l) * np.cos(p), np.cos(l) * np.sin(p), -np.sin(l)])


def nar(arm: Arm, x_cm: float, y_cm: float) -> bool:
    """Når armen ner till (x, y) med rätt gripriktning? Ungefär 10 till 30 cm
    från basen enligt modellen; utanför det står föremålet bara och tittas på."""
    for z in (OVER, GREPP):
        mal, r = modell(x_cm, y_cm, z)
        if not greppa.R_MIN <= np.hypot(mal[0], mal[1]) <= greppa.R_MAX:
            return False
        ny, fel = arm.kin.ik(arm.plan, mal, r)
        _, rr = arm.kin.fk(ny)
        if fel > 0.004 or np.degrees(np.arccos(np.clip(rr @ r, -1, 1))) > 10:
            return False
    return True


def till_lage(arm: Arm, lage: dict[str, float], sek: float = 2.0) -> float:
    """Till ett inlärt läge i ledrummet (gripdonet rörs inte).

    Handleden orkar inte vika sig långt samtidigt som resten rör sig: den
    fastnade två gånger runt 13° och gick i överlastskydd. Stora
    handledsrörelser görs därför för sig, långsamt: ska handleden vikas ner
    går resten först (spetsen stannar högt), ska den vikas upp går den först.
    Sist rättar armen in sig: tyngden får axeln att stanna några grader
    före målet (7,7° i det höga tittläget), och då stämmer varken bilden av
    tomt bord eller kalibreringen. Målet skjuts förbi tills leden är där,
    som i Arm.vanta(), men inte för handleden: dess extra kraft utlöste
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
    # först allt utom handleden, sedan handleden för sig med mindre marginal:
    # kameran sitter på handen, så några grader fel där flyttar hela bilden
    for ratta, tak, sek in (([k for k in ARM if k != "wrist_flex"], greppa.MAX_KORR, 4.0),
                            (["wrist_flex"], 6.0, 2.0)):
        slut = time.monotonic() + sek
        while True:
            nu = leder(arm.robot)
            if max(abs(nu[k] - lage[k]) for k in ratta) < 1.0 or time.monotonic() > slut:
                break
            for k in ratta:
                arm.korr[k] = float(np.clip(arm.korr[k] + 0.05 * (lage[k] - nu[k]), -tak, tak))
            arm._skicka()
            time.sleep(0.02)
    nu = leder(arm.robot)
    return max(abs(nu[k] - lage[k]) for k in ARM)


def ovanfor(arm: Arm, mal: np.ndarray, r: np.ndarray, sek: float = 1.5, zmin: float = 0.04) -> float:
    """Från tittläget till punkten ovanför föremålet, i ledrummet.

    Tittläget ligger högt med handleden uppvikt, så handleden ska vrida sig
    långt på vägen ner. Det görs för sig, som i till_lage, och spetsens höjd
    kontrolleras längs båda delarna innan armen rör sig.
    """
    ny, fel = arm.kin.ik(arm.plan, mal, r)
    if fel > 0.004:
        raise SystemExit(f"ik når inte {np.round(mal * 100, 1)} cm (fel {fel * 1000:.1f} mm)")
    start = dict(arm.plan)
    andring = ny["wrist_flex"] - start["wrist_flex"]
    if andring > 25:
        mitt = {**ny, "wrist_flex": start["wrist_flex"]}       # resten först
    elif andring < -25:
        mitt = {**start, "wrist_flex": ny["wrist_flex"]}       # handleden först
    else:
        mitt = start
    for a, b in ((start, mitt), (mitt, ny)):
        for t in np.linspace(0, 1, 40):
            p, _ = arm.kin.fk({k: a[k] + (b[k] - a[k]) * t for k in ARM})
            if p[2] < zmin:
                raise SystemExit(f"banan går ner till {p[2] * 100:.1f} cm över bordet, avbryter")
    return till_lage(arm, ny, sek)


def plocka(arm: Arm, x_cm: float, y_cm: float) -> float:
    """Greppa vid (x, y) cm och lyft. Ger gripdonets läge efter lyftet:
    står det kvar en bit från STANGD sitter något mellan käftarna."""
    mal, r = modell(x_cm, y_cm, GREPP)
    over, _ = modell(x_cm, y_cm, OVER)
    arm.gripdon(OPPEN, 0.5)
    print(f"  ovanför ({x_cm:.1f}, {y_cm:.1f}) cm, släp {ovanfor(arm, over, r, 1.5):.1f} grader")
    print(f"  ner, släp {arm.ga(mal, r):.1f} grader")
    g = arm.gripdon(STANGD, 0.6)
    print(f"  greppar: gripdonet stannade på {g:.0f}")
    print(f"  upp, släp {arm.ga(over, r):.1f} grader")
    # Stannade käftarna mot papperet i stället för runt föremålet, eller
    # gled det ur, stänger de sig hela vägen när armen lyfter: läs igen.
    time.sleep(0.3)
    g = leder(arm.robot)["gripper"]
    print(f"  efter lyftet: gripdonet på {g:.0f}")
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
