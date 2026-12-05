"""Gester: armen svarar med kroppsspråk. "Huvudet" är handleden och gripdonet.

    source .venv/bin/activate
    python -u harness/gest.py ja             # nicka
    python -u harness/gest.py nej            # skaka på huvudet
    python -u harness/gest.py fundera        # luta huvudet och tänka
    python -u harness/gest.py glad           # klappa med gripdonet
    python -u harness/gest.py alla           # alla efter varandra
    python -u harness/gest.py alla --torr    # utan arm: låtsasarm, skriver ut banorna

Rörelserna räknas från läget armen står i, så de fungerar var den än
tittar (till exempel rakt mot föremålet den just känt igen). Varje mål
hålls inom ledens kalibrerade omfång med `MARGINAL` grader kvar.

Säkerhet: basen fastspänd. Små och snabba rörelser, nedräkning innan.
Ctrl-C stoppar och armen håller sitt läge.
"""

import argparse
import json
import os
import time

from demo_hej import Bana
from forsta_rorelse import REPO, STANDARDPORT, leder

KALIBRERING = REPO / "calibration/robots/so_follower/chaos_follower.json"
MARGINAL = 5.0


def granser() -> dict[str, float]:
    """Hur långt varje led får gå från 0 i LeRobots grader (0 = mitten av omfånget)."""
    kal = json.loads(KALIBRERING.read_text())
    ut = {}
    for led, k in kal.items():
        if led == "gripper":
            continue
        ut[led] = (k["range_max"] - k["range_min"]) / 2 * 360 / 4095 - MARGINAL
    return ut


class Gester:
    def __init__(self, robot, fart: float = 1.0):
        self.robot = robot
        self.bana = Bana(robot, fart)
        self.grans = granser()

    def _glid(self, mal: dict[str, float], sek: float, vanta: bool = True) -> None:
        ut = {}
        for led, v in mal.items():
            g = self.grans.get(led)
            ut[led] = v if g is None else max(-g, min(g, v))
        self.bana.glid(ut, sek, vanta)

    def ja(self) -> None:
        """Nicka två gånger."""
        w = leder(self.robot)["wrist_flex"]
        for _ in range(2):
            self._glid({"wrist_flex": w + 20}, 0.25)
            self._glid({"wrist_flex": w - 12}, 0.3)
        self._glid({"wrist_flex": w}, 0.25)

    def nej(self) -> None:
        """Skaka på huvudet tre gånger, sista svepet mindre."""
        p = leder(self.robot)["shoulder_pan"]
        for utslag in (12, 12, 7):
            self._glid({"shoulder_pan": p + utslag}, 0.2)
            self._glid({"shoulder_pan": p - utslag}, 0.3)
        self._glid({"shoulder_pan": p}, 0.25)

    def fundera(self) -> None:
        """Luta huvudet åt sidan, vänta lite, räta upp det."""
        nu = leder(self.robot)
        r, w = nu["wrist_roll"], nu["wrist_flex"]
        self._glid({"wrist_roll": r + 25, "wrist_flex": w + 8}, 0.6)
        time.sleep(0.6 / self.bana.fart)
        self._glid({"wrist_roll": r, "wrist_flex": w}, 0.5)

    def glad(self) -> None:
        """Klappa två gånger med gripdonet."""
        g = leder(self.robot)["gripper"]
        oppen = min(g + 35, 90)
        for _ in range(2):
            self._glid({"gripper": oppen}, 0.18)
            self._glid({"gripper": g}, 0.18)


class Latsasarm:
    """Följer varje kommando direkt. Sparar vart lederna gick, för --torr."""

    def __init__(self):
        self.pos = {"shoulder_pan": 2.0, "shoulder_lift": -40.0, "elbow_flex": 35.0,
                    "wrist_flex": 60.0, "wrist_roll": 0.0, "gripper": 5.0}
        self.min = dict(self.pos)
        self.max = dict(self.pos)
        self.kommandon = 0

    def get_observation(self) -> dict[str, float]:
        return {f"{k}.pos": v for k, v in self.pos.items()}

    def send_action(self, act: dict[str, float]) -> None:
        self.kommandon += 1
        for k, v in act.items():
            led = k.removesuffix(".pos")
            self.pos[led] = v
            self.min[led] = min(self.min[led], v)
            self.max[led] = max(self.max[led], v)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("gest", choices=["ja", "nej", "fundera", "glad", "alla"])
    parser.add_argument("--fart", type=float, default=1.0, help="0,5-2")
    parser.add_argument("--torr", action="store_true", help="låtsasarm, ingen riktig arm")
    parser.add_argument("--port", default=os.environ.get("ARM_PORT", STANDARDPORT))
    args = parser.parse_args()
    fart = max(0.5, min(2.0, args.fart))
    namn = ["ja", "nej", "fundera", "glad"] if args.gest == "alla" else [args.gest]

    if args.torr:
        robot = Latsasarm()
    else:
        from forsta_rorelse import anslut
        print("Kontrollera: basen fastspänd, fritt runt armen. Ctrl-C avbryter.")
        for n in range(3, 0, -1):
            print(f"  startar om {n} ...", flush=True)
            time.sleep(1)
        robot = anslut(args.port, steg=None)

    g = Gester(robot, fart)
    try:
        start = leder(robot)
        if not args.torr:
            # vakna till mittläget först, så att gesterna inte slår i bordet
            g.bana.glid({k: 0.0 for k in g.grans}, 1.8)
        for n in namn:
            t = time.monotonic()
            getattr(g, n)()
            print(f"{n}: {time.monotonic() - t:.1f} s")
            time.sleep(0.4)
        if not args.torr:
            g.bana.glid(start, 1.8)                 # tillbaka till där armen stod
        if args.torr:
            print(f"{robot.kommandon} kommandon. Ledernas utslag (min till max):")
            for led in robot.pos:
                print(f"  {led:<13} {robot.min[led]:6.1f} till {robot.max[led]:6.1f}"
                      f"   gräns ±{g.grans.get(led, 100):.0f}")
    except KeyboardInterrupt:
        print("AVBRUTET: armen håller sitt nuvarande läge")
    finally:
        if not args.torr:
            robot.disconnect()


if __name__ == "__main__":
    main()
