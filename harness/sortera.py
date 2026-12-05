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
- när inget är kvar att göra: klart, och armen står kvar i tittläget (som
  också är viloläget).

Metall och plast som armen inte når (ungefär 10 till 30 cm från basen,
se plocka.nar) får ligga kvar.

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
from plocka import KORR_CM, OPPEN, PAN_AXEL, modell, nar, plocka, till_lage
from se import ENGELSKA, TOMT, Ogon

REPO = Path(__file__).resolve().parents[1]
LIVE = REPO / "bilder/live.jpg"
STATUS = REPO / "bilder/status.txt"    # vad armen gör, på engelska: live.py skriver ut det i bilden
PLOCKA = {"metall", "plast"}
ORDNING = ["plast", "metall"]   # plasten först: den är lättast att få tag i
LADA = {"metall": "lada_metall", "plast": "lada_metall"}
LADA_RADIE = 14.0     # cm från lådans mitt där armen inte rör något: klon fastnade i kanten 12 cm bort


def status(text: str) -> None:
    tmp = STATUS.with_suffix(".tmp")
    tmp.write_text(text)
    os.replace(tmp, STATUS)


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
                # nara: mitten av rutans nederkant, den del som ligger närmast armen
                grupper.append({"mitt": f.mitt, "nara": (f.mitt[0], f.y + f.h), "roster": [f.klass]})
    ut = []
    for g in grupper:
        if len(g["roster"]) >= 2:
            klass = max(set(g["roster"]), key=g["roster"].count)
            ut.append({"mitt": g["mitt"], "nara": g["nara"], "klass": klass, "roster": g["roster"]})
    return ut


def lada_cm(arm: Arm, namn: str) -> tuple[float, float]:
    """Var lådan står (spetsen i det inlärda lådläget), i cm från pan-axeln."""
    p, _ = arm.kin.fk(hamta(namn))
    return (float((p[0] - PAN_AXEL[0]) * 100 + KORR_CM[0]),
            float((p[1] - PAN_AXEL[1]) * 100 + KORR_CM[1]))


def vid_ladan(lada: tuple[float, float], x: float, y: float) -> bool:
    return bool(np.hypot(x - lada[0], y - lada[1]) < LADA_RADIE)


def grepp_punkt(arm: Arm, H: np.ndarray, f: dict) -> tuple[float, float, bool] | None:
    """Var armen ska ta tag: i mitten om den når dit, annars närmare armen men
    fortfarande en bit in på föremålet (en stor bubbelplast når den i kanten).
    Ger (x, y, i_kanten) i cm, eller None om den inte når någon del."""
    (mx, my), (nx, ny) = f["mitt"], f["nara"]
    for t in (0.0, 0.25, 0.5, 0.7):
        x, y = pixel_till_cm(H, mx + (nx - mx) * t, my + (ny - my) * t)
        if nar(arm, x, y):
            return x, y, t > 0
    return None


def skaka_mot(arm: Arm, gester: Gester, x: float, y: float) -> None:
    """Vänd huvudet mot (x, y) cm, skaka nej, vänd tillbaka."""
    mal, r = modell(x, y, 0.15)
    ny, _ = arm.kin.ik(arm.plan, mal, r)
    start = leder(arm.robot)["shoulder_pan"]
    gester.bana.glid({"shoulder_pan": ny["shoulder_pan"]}, 0.6)
    gester.nej()
    gester.bana.glid({"shoulder_pan": start}, 0.6)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--torr", action="store_true", help="titta och berätta, armen rör sig inte")
    parser.add_argument("--varv", type=int, default=8, help="högst så här många varv")
    parser.add_argument("--plocka", default="plast,metall",
                        help="vilka klasser som plockas, till exempel plast (annan metall och plast får ligga)")
    parser.add_argument("--port", default=os.environ.get("ARM_PORT", STANDARDPORT))
    args = parser.parse_args()

    if time.time() - LIVE.stat().st_mtime > 3:
        raise SystemExit("bilder/live.jpg är gammal: starta python -u harness/live.py --se först")
    H = ladda()
    ogon = Ogon(cv2.imread(str(TOMT)))
    titta_lage = hamta("titta")
    valda = set(args.plocka.split(","))
    greppa.MAX_SLAP = 12.0

    if args.torr:
        from gest import Latsasarm
        latsas = Latsasarm()
        latsas.pos.update(titta_lage)
        arm = Arm(latsas)
        lada = lada_cm(arm, LADA["metall"])
        print(f"  lådan vid ({lada[0]:.1f}, {lada[1]:.1f}) cm, rör inget närmare än {LADA_RADIE:.0f} cm")
        for f in titta(ogon):
            x, y = pixel_till_cm(H, *f["mitt"])
            gor = "skaka nej"
            if vid_ladan(lada, x, y):
                gor = "för nära lådan, rör den inte"
            elif f["klass"] in PLOCKA and f["klass"] not in valda:
                gor = "får ligga (plockas inte i dag)"
            elif f["klass"] in PLOCKA:
                gp = grepp_punkt(arm, H, f)
                gor = ("når inte, låter den ligga" if gp is None else
                       f"plocka vid ({gp[0]:.1f}, {gp[1]:.1f}) cm" + (", i kanten närmast armen" if gp[2] else ""))
            print(f"  {f['klass']:<10} vid ({x:5.1f}, {y:5.1f}) cm -> {gor}   röster {f['roster']}")
        return

    print("Kontrollera: basen fastspänd, fritt runt armen. Ctrl-C avbryter.")
    for n in range(3, 0, -1):
        print(f"  startar om {n} ...", flush=True)
        time.sleep(1)
    robot = anslut(args.port, steg=None)
    arm = Arm(robot)
    gester = Gester(robot, 1.0)
    lada = lada_cm(arm, LADA["metall"])
    nekade: list[tuple[float, float]] = []
    forsok: list[list[float]] = []      # [x, y, antal] per föremål; samma om inom 5 cm
    t0 = time.monotonic()
    try:
        for varv in range(1, args.varv + 1):
            print(f"\nvarv {varv}: tittar")
            status("back to look pose")
            slap = till_lage(arm, titta_lage, 2.0)
            fel = {k: round(v - titta_lage[k], 1) for k, v in leder(robot).items()
                   if k != "gripper" and abs(v - titta_lage[k]) > 1.0}
            print(f"  i tittläget, släp {slap:.1f} grader", fel or "")
            arm.gripdon(OPPEN, 0.4)
            time.sleep(1.2)                       # låt armen sätta sig innan bilden
            status("looking")
            foremal = []
            for f in titta(ogon):
                x, y = pixel_till_cm(H, *f["mitt"])
                foremal.append({**f, "x": x, "y": y})
                print(f"  ser {f['klass']:<10} vid ({x:5.1f}, {y:5.1f}) cm   röster {f['roster']}")

            for f in foremal:
                f["vid_ladan"] = vid_ladan(lada, f["x"], f["y"])
                if f["vid_ladan"]:
                    print(f"  för nära lådan vid ({f['x']:.1f}, {f['y']:.1f}) cm, rör den inte")
            foremal = [f for f in foremal if not f["vid_ladan"]]
            for f in foremal:
                f["grepp"] = grepp_punkt(arm, H, f)
                f["nar"] = f["grepp"] is not None
                if f["klass"] in PLOCKA and not f["nar"]:
                    print(f"  når inte {f['klass']} vid ({f['x']:.1f}, {f['y']:.1f}) cm, låter den ligga")
            def tidigare(f: dict) -> list[float] | None:
                # ett missat föremål flyttar sig någon cm, så jämför på avstånd
                return next((v for v in forsok if np.hypot(f["x"] - v[0], f["y"] - v[1]) < 5), None)
            plock = [f for f in foremal if f["klass"] in valda and f["nar"]
                     and (tidigare(f) or [0, 0, 0])[2] < 2]
            if plock:
                f = min(plock, key=lambda f: (ORDNING.index(f["klass"]), np.hypot(f["x"], f["y"])))
                v = tidigare(f)
                if v is None:
                    forsok.append([f["x"], f["y"], 1])
                else:
                    v[:] = [f["x"], f["y"], v[2] + 1]
                gx, gy, kant = f["grepp"]
                print(f"  plockar {f['klass']} vid ({gx:.1f}, {gy:.1f}) cm"
                      + (", i kanten närmast armen" if kant else ""))
                status(f"picking {ENGELSKA[f['klass']]}")
                g = plocka(arm, gx, gy)
                # Gripdonets läge säger inget om mjuka saker: bubbelplasten
                # trycks ihop så att klon står på 1-2 fast plasten sitter där.
                # Gå alltid till lådan; nästa titt visar om något ligger kvar.
                print(f"  till lådan (gripdonet på {g:.0f})")
                status(f"{ENGELSKA[f['klass']]} to the bin")
                till_lage(arm, hamta(LADA[f["klass"]]), 2.0)
                arm.gripdon(OPPEN, 0.4)
                time.sleep(0.3)
                continue

            # nej bara åt det som inte ska plockas (metall och plast som armen
            # inte når eller inte fick tag i får ligga)
            nya = [f for f in foremal if f["klass"] not in PLOCKA
                   and all(np.hypot(f["x"] - a, f["y"] - b) > 4 for a, b in nekade)]
            if nya:
                for f in nya:
                    print(f"  nej till {f['klass']} vid ({f['x']:.1f}, {f['y']:.1f}) cm")
                    status(f"no: {ENGELSKA.get(f['klass'], f['klass'])} stays")
                    skaka_mot(arm, gester, f["x"], f["y"])
                    nekade.append((f["x"], f["y"]))
                continue

            print("  inget kvar att göra")
            break
        status("back to look pose")
        till_lage(arm, titta_lage, 2.0)
        status("done")
        time.sleep(3)                             # så att det syns i livebilden
        print(f"\nklart på {time.monotonic() - t0:.0f} s")
    except KeyboardInterrupt:
        print("\nAVBRUTET: armen håller sitt nuvarande läge")
    finally:
        STATUS.unlink(missing_ok=True)
        robot.disconnect()


if __name__ == "__main__":
    main()
