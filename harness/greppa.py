"""Greppa folibollen med handledskameran (visuell styrning i små steg).

Två lägen:

    python -u harness/greppa.py --titta            # gå till tittläget, leta, spara bild
    python -u harness/greppa.py --boll 330,250     # närma sig bollen och greppa

Tittläget: gripdonets spets cirka 14 cm över bordet, kameran 45 grader nedåt.
Greppet: gripdonet öppnas, sedan går spetsen 1 cm i taget längs gripriktningen
mot bordet och därefter framåt längs bordet. Efter varje steg tittar kameran:
sidfelet rättas med shoulder_pan och djupfelet med en framåt/bakåt-justering.
När bollen ligger mellan käftarna i bilden stängs gripdonet och armen lyfter
6 cm.

Lärdomar från första försöket (inbyggda här):
- Servona är mjuka (P = 16) och släpar under tyngden. Banan räknas därför från
  de PLANERADE lederna, och varje steg väntar tills servona är framme.
- Gripriktningen är låst, annars glider kameran uppåt.
- Detektorn kräver liten, kompakt, glansig klump med rimlig storlek.

Säkerhet: basen fastspänd, ingen nära armen. Spetsen går aldrig under Z_MIN
och aldrig närmare basen än R_MIN. Varje delsteg får ändra en led högst
MAX_LED grader. Släpar en led mer än MAX_SLAP grader avbryts det. Armen
håller sitt läge när skriptet slutar.
"""

import argparse
import json
import os
import time
import warnings
from pathlib import Path

import cv2
import ikpy.chain
import numpy as np

import boll
from demo_hej import Bana
from forsta_rorelse import STANDARDPORT, anslut, leder

warnings.filterwarnings("ignore")
REPO = Path(__file__).resolve().parents[1]
URDF = REPO / "docs/SO101-documentation/sim-model/so101_new_calib.urdf"
KALIBRERING = REPO / "calibration/robots/so_follower/chaos_follower.json"
KAMERA = "/dev/v4l/by-id/usb-Sonix_Technology_Co.__Ltd._USB2.0_CAM1_USB2.0_CAM1-video-index0"
ARM = ["shoulder_pan", "shoulder_lift", "elbow_flex", "wrist_flex", "wrist_roll"]

TITT_POS = np.array([0.22, 0.0, 0.14])
LUTNING = 45.0       # gripriktningen, grader under vågrätt
DELSTEG_M = 0.004    # längsta delsteg i rummet
Z_MIN = 0.02
R_MIN = 0.12
R_MAX = 0.40
MAX_LED = 6.0
MAX_SLAP = 8.0
MAX_KORR = 15.0
MAX_STEG = 30
Y_GREPP = 380        # bollens mitt i bilden när den ligger mellan käftarna
Y_AXEL = 240         # ungefär där gripriktningen pekar i bilden
X_MITT = 325
X_TOL = 30


def riktning(pan_grader):
    p, l = np.deg2rad(pan_grader), np.deg2rad(LUTNING)
    return np.array([np.cos(l) * np.cos(p), np.cos(l) * np.sin(p), -np.sin(l)])


def forskjutning():
    """Grader att lägga till LeRobots vinkel för att få URDF:ens vinkel.

    LeRobot räknar 0 grader från mitten av ledens kalibrerade omfång, URDF:en
    från kalibreringsläget (rått värde 2047). Med vår kalibrering skiljer det
    upp till 8 grader per led, cirka 3,5 cm vid spetsen.
    """
    kal = json.loads(KALIBRERING.read_text())
    return {n: ((kal[n]["range_min"] + kal[n]["range_max"]) / 2 - 2047) * 360 / 4095 for n in ARM}


class Kinematik:
    def __init__(self, rattning=True):
        self.kedja = ikpy.chain.Chain.from_urdf_file(
            str(URDF), tip="gripper_frame_link",
            active_links_mask=[False, True, True, True, True, False, False])
        self.forsk = forskjutning() if rattning else {n: 0.0 for n in ARM}

    def _q(self, d):
        q = np.zeros(len(self.kedja.links))
        for i, n in enumerate(ARM, start=1):
            q[i] = np.deg2rad(d[n] + self.forsk[n])
        return q

    def fk(self, d):
        T = self.kedja.forward_kinematics(self._q(d))
        return T[:3, 3], T[:3, 2]

    def ik(self, d, pos, rikt):
        q = self.kedja.inverse_kinematics(
            target_position=pos, target_orientation=rikt,
            orientation_mode="Z", initial_position=self._q(d))
        ut = {n: float(np.rad2deg(q[i])) - self.forsk[n] for i, n in enumerate(ARM, start=1)}
        ut["wrist_roll"] = d["wrist_roll"]
        fel = np.linalg.norm(self.kedja.forward_kinematics(q)[:3, 3] - pos)
        return ut, fel


class Arm:
    def __init__(self, robot, rattning=True):
        self.robot = robot
        self.bana = Bana(robot, 1.0)
        self.kin = Kinematik(rattning)
        self.plan = {k: v for k, v in leder(robot).items() if k in ARM}
        self.korr = {k: 0.0 for k in ARM}

    def _skicka(self):
        self.bana._skicka({k: self.plan[k] + self.korr[k] for k in ARM})

    def glid(self, sek):
        """Glid till planen (plus korrigeringen) längs en mjuk bana."""
        self.bana.glid({k: self.plan[k] + self.korr[k] for k in ARM}, sek)

    def vanta(self, timeout=3.0):
        """Skicka planen tills servona är framme. Returnerar största släpet.

        Servona är mjuka och sjunker under tyngden, så målet skjuts förbi
        planen (integrerande korrigering, högst MAX_KORR) tills leden är där.
        Korrigeringen sparas till nästa steg, tyngden är ungefär densamma.
        """
        slut = time.monotonic() + timeout
        while True:
            nu = leder(self.robot)
            slap = max(abs(nu[k] - self.plan[k]) for k in ARM)
            if slap < 1.5 or time.monotonic() > slut:
                break
            for k in ARM:
                self.korr[k] = float(np.clip(self.korr[k] + 0.05 * (self.plan[k] - nu[k]), -MAX_KORR, MAX_KORR))
            self._skicka()
            time.sleep(0.02)
        if slap > MAX_SLAP:
            raise SystemExit(f"servona släpar {slap:.1f} grader, avbryter")
        return slap

    def ga(self, mal, rikt):
        """Rak linje i rummet till mal med gripriktningen rikt."""
        if mal[2] < Z_MIN - 1e-4 or not R_MIN <= np.hypot(mal[0], mal[1]) <= R_MAX:
            raise SystemExit(f"målet {np.round(mal, 3)} är utanför det tillåtna området")
        start, rstart = self.kin.fk(self.plan)
        vinkel = np.degrees(np.arccos(np.clip(rstart @ rikt, -1, 1)))
        n = max(1, int(np.ceil(max(np.linalg.norm(mal - start) / DELSTEG_M, vinkel / 3))))
        for i in range(1, n + 1):
            s = i / n
            p = start + (mal - start) * s
            r = rstart + (rikt - rstart) * s
            ny, fel = self.kin.ik(self.plan, p, r / np.linalg.norm(r))
            andring = max(abs(ny[k] - self.plan[k]) for k in ARM)
            if fel > 0.003 or andring > MAX_LED:
                raise SystemExit(f"ik: fel {fel*1000:.1f} mm, {andring:.1f} grader i ett delsteg, avbryter")
            self.plan = ny
            self.glid(0.12)
        return self.vanta()

    def ga_led(self, mal, rikt, sek=3.0):
        """Stor förflyttning i ledrummet, efter kontroll att spetsen håller sig högt."""
        ny, fel = self.kin.ik(self.plan, mal, rikt)
        if fel > 0.003:
            raise SystemExit(f"ik når inte {np.round(mal, 3)} (fel {fel*1000:.1f} mm)")
        for t in np.linspace(0, 1, 50):
            p, _ = self.kin.fk({k: self.plan[k] + (ny[k] - self.plan[k]) * t for k in ARM})
            if p[2] < 0.08 or np.hypot(p[0], p[1]) < R_MIN:
                raise SystemExit("ledbanan går för nära bordet eller basen, avbryter")
        self.plan = ny
        self.glid(sek)
        return self.vanta()

    def gripdon(self, mal, sek=0.8):
        self.bana.glid({"gripper": mal}, sek)
        time.sleep(0.3)
        return leder(self.robot)["gripper"]


class Kamera:
    def __init__(self):
        self.cap = cv2.VideoCapture(KAMERA, cv2.CAP_V4L2)
        t = time.monotonic()
        while time.monotonic() - t < 3:
            self.cap.read()
        self.mapp = REPO / "bilder/greppa"
        self.mapp.mkdir(parents=True, exist_ok=True)
        for f in self.mapp.glob("*.jpg"):
            f.unlink()
        self.n = 0

    def bild(self):
        for _ in range(5):
            self.cap.grab()
        ok, b = self.cap.read()
        if not ok:
            raise SystemExit("kameran gav ingen bild")
        return b

    def spara(self, b, traffar, text):
        b = b.copy()
        for i, t in enumerate(traffar):
            cv2.circle(b, (int(t[0]), int(t[1])), int(t[2] / 2) + 4, (0, 255, 0) if i == 0 else (0, 0, 255), 2)
            cv2.putText(b, str(i), (int(t[0]) + 10, int(t[1]) - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 2)
        cv2.line(b, (X_MITT, 0), (X_MITT, 479), (255, 0, 0), 1)
        cv2.line(b, (0, Y_GREPP), (639, Y_GREPP), (255, 0, 0), 1)
        cv2.putText(b, text, (10, 25), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 255), 2)
        namn = self.mapp / f"{self.n:02d}.jpg"
        cv2.imwrite(str(namn), b)
        self.n += 1
        return namn


def titta(arm, kam):
    print("går till tittläget")
    slap = arm.ga_led(TITT_POS, riktning(0))
    print(f"  framme, släp {slap:.1f} grader:", {k: round(v, 1) for k, v in leder(arm.robot).items()})
    time.sleep(0.5)
    b = kam.bild()
    k = boll.kandidater(b)
    namn = kam.spara(b, k, "titta")
    for i, (x, y, bw, t) in enumerate(k[:6]):
        print(f"  kandidat {i}: ({x:.0f}, {y:.0f}) {bw} px, textur {t:.0f}")
    print(f"  bild: {namn}")


def greppa(arm, kam, start):
    sist, bredd = start, None
    t = boll.hitta(kam.bild(), sist, radie=80)
    if not t:
        raise SystemExit("hittar inte bollen vid angivet läge, avbryter")
    sist, bredd = t[:2], t[2]
    print(f"boll vid ({t[0]:.0f}, {t[1]:.0f}), {t[2]} px")

    print(f"öppnar gripdonet: {arm.gripdon(60):.1f}")

    # vilket håll rör sig bilden när shoulder_pan ökar?
    pan0 = arm.plan["shoulder_pan"]
    t0 = boll.hitta(kam.bild(), sist, bredd)
    arm.plan["shoulder_pan"] = pan0 + 3; arm.glid(0.5); arm.vanta()
    t1 = boll.hitta(kam.bild(), t0[:2] if t0 else sist, bredd)
    arm.plan["shoulder_pan"] = pan0; arm.glid(0.5); arm.vanta()
    if not (t0 and t1) or abs(t1[0] - t0[0]) < 3:
        raise SystemExit("kunde inte mäta kamerans riktning mot shoulder_pan")
    px_per_grad = (t1[0] - t0[0]) / 3
    print(f"pan: {px_per_grad:+.1f} px per grad")

    missar = 0
    for steg in range(MAX_STEG):
        b = kam.bild()
        t = boll.hitta(b, sist, bredd)
        if not t:
            missar += 1
            kam.spara(b, boll.kandidater(b), f"steg {steg}: ingen boll")
            if missar >= 4:
                raise SystemExit("tappade bollen, armen håller sitt läge")
            continue
        missar = 0
        if steg > 0 and t[1] < sist[1] - 60:
            kam.spara(b, [t], f"steg {steg}: bollen gick bort")
            raise SystemExit("bollen rörde sig bort i bilden, avbryter")
        sist, bredd = t[:2], t[2]
        ex, ey = t[0] - X_MITT, t[1] - Y_AXEL
        pos, _ = arm.kin.fk(arm.plan)
        kam.spara(b, [t], f"steg {steg}: ({t[0]:.0f},{t[1]:.0f}) {t[2]}px z {pos[2]*100:.1f}cm")
        print(f"steg {steg}: boll ({t[0]:.0f}, {t[1]:.0f}) {t[2]} px, ex {ex:+.0f}, spets z {pos[2]*100:.1f} cm")
        if t[1] >= Y_GREPP and abs(ex) <= X_TOL and pos[2] <= Z_MIN + 0.015:
            print("bollen ligger mellan käftarna")
            break

        # sidfelet: vrid shoulder_pan direkt (hela armen följer med), resten från kinematiken
        arm.plan["shoulder_pan"] += float(np.clip(-0.6 * ex / px_per_grad, -3, 3))
        pos, rikt = arm.kin.fk(arm.plan)
        fram = np.array([rikt[0], rikt[1], 0.0]) / np.linalg.norm(rikt[:2])
        if pos[2] > Z_MIN + 0.003:
            # ned längs gripriktningen, plus djupjustering om bollen ligger långt från axeln
            mal = pos + 0.01 * rikt + float(np.clip(-ey * 0.0001, -0.008, 0.008)) * fram
            mal[2] = max(Z_MIN, mal[2])
        else:
            mal = pos + 0.008 * fram
            mal[2] = Z_MIN
        arm.ga(mal, rikt)
        time.sleep(0.2)
    else:
        raise SystemExit("nådde inte bollen på MAX_STEG steg")

    g = arm.gripdon(0, 1.0)
    time.sleep(0.7)
    g = leder(arm.robot)["gripper"]
    print(f"stängde, gripdonet stannade på {g:.1f}")
    pos, rikt = arm.kin.fk(arm.plan)
    print("lyfter 6 cm")
    arm.ga(pos + np.array([0, 0, 0.06]), rikt)
    time.sleep(0.5)
    g2 = leder(arm.robot)["gripper"]
    kam.spara(kam.bild(), [], f"lyft, gripdon {g2:.1f}")
    print(f"efter lyft: gripdonet {g2:.1f} (0 = helt stängt)")
    print("TROLIGEN GREPPAD" if g2 > 5 else "gripdonet är nästan helt stängt: troligen missad")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--port", default=os.environ.get("ARM_PORT", STANDARDPORT))
    p.add_argument("--titta", action="store_true", help="gå till tittläget och leta")
    p.add_argument("--boll", help="bollens läge i bilden från --titta, x,y")
    p.add_argument("--nedrakning", type=int, default=5)
    a = p.parse_args()
    if not a.titta and not a.boll:
        p.error("ange --titta eller --boll x,y")

    kam = Kamera()
    print("Kontrollera: basen fastspänd, ingen nära armen. Strömmen ur = nödstopp.")
    for n in range(a.nedrakning, 0, -1):
        print(f"  startar om {n} ...", flush=True)
        time.sleep(1)
    robot = anslut(a.port, steg=None)
    try:
        arm = Arm(robot)
        if a.titta:
            titta(arm, kam)
        else:
            greppa(arm, kam, tuple(float(v) for v in a.boll.split(",")))
    except KeyboardInterrupt:
        print("AVBRUTET: armen håller sitt nuvarande läge")
    finally:
        robot.disconnect()
        kam.cap.release()
        print("slut, bilder i bilder/greppa/")


if __name__ == "__main__":
    main()
