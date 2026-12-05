"""Demo: armen vaknar, ser sig omkring, nickar, vinkar, klappar och somnar.

Rörelserna är tidsstyrda banor (smoothstep): banan bestämmer farten, så
`--fart 2` gör allt dubbelt så snabbt. Rörelserna är symmetriska kring
mittläget, så de fungerar oavsett åt vilket håll en led räknar plus. Armen
återvänder till läget den startade i.

    source .venv/bin/activate
    python -u harness/demo_hej.py               # cirka 12 s
    python -u harness/demo_hej.py --fart 2      # dubbelt så snabbt

Säkerhet:
- Basen MÅSTE vara fastspänd: i mittläget sticker underarmen ut framåt, och
  snabba svep kan välta en lös arm.
- Nedräkning innan start. Ctrl-C stoppar direkt och armen håller sitt läge.
- Banan flyttar målet högst `MAX_STEG` grader per kommando relativt förra
  kommandot, så ett hopp i banan blir aldrig ett hopp i armen.
- Nödstopp på riktigt: dra ur strömmen till styrkortet (armen faller då).
"""

import argparse
import os
import time

from forsta_rorelse import STANDARDPORT, anslut, leder

LEDER = ["shoulder_pan", "shoulder_lift", "elbow_flex", "wrist_flex", "wrist_roll", "gripper"]
MITT = {"shoulder_pan": 0.0, "shoulder_lift": 0.0, "elbow_flex": 0.0,
        "wrist_flex": 0.0, "wrist_roll": 0.0}
MAX_STEG = 8.0      # grader (gripdon: procent) per kommando, cirka 100 kommandon/s
DT = 0.01


class Bana:
    def __init__(self, robot, fart: float):
        self.robot = robot
        self.fart = fart
        self.senast: dict[str, float] = {}

    def _skicka(self, mal: dict[str, float]) -> None:
        ut = {}
        for k, v in mal.items():
            forra = self.senast.get(k, v)
            v = max(forra - MAX_STEG, min(forra + MAX_STEG, v))
            self.senast[k] = v
            ut[f"{k}.pos"] = v
        self.robot.send_action(ut)

    def glid(self, mal: dict[str, float], sekunder: float, vanta: bool = True) -> None:
        """Flytta lederna i mal längs en mjuk bana på sekunder / fart.

        vanta=False hoppar över efterlöpet: nästa rörelse börjar direkt, även
        om leden inte är framme. Ger snabba svängningar (skaka, nicka).
        """
        nu = leder(self.robot)
        start = {k: nu[k] for k in mal}
        for k in mal:
            self.senast.setdefault(k, nu[k])
        langd = sekunder / self.fart
        t0 = time.monotonic()
        while True:
            t = min(1.0, (time.monotonic() - t0) / langd)
            s = t * t * (3 - 2 * t)
            self._skicka({k: start[k] + (v - start[k]) * s for k, v in mal.items()})
            if t >= 1.0:
                break
            time.sleep(DT)
        if not vanta:
            return
        # kort efterlöp så att leden hinner ikapp innan nästa rörelse
        slut = time.monotonic() + 0.3 / self.fart
        while time.monotonic() < slut:
            if all(abs(leder(self.robot)[k] - v) < 3.0 for k, v in mal.items()):
                return
            self._skicka(mal)
            time.sleep(DT)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--port", default=os.environ.get("ARM_PORT", STANDARDPORT))
    parser.add_argument("--fart", type=float, default=1.0,
                        help="1 = cirka 12 s, 2 = dubbelt så snabbt (max 3)")
    parser.add_argument("--nedrakning", type=int, default=5)
    parser.add_argument("--varv", type=int, default=1, help="antal varv, 0 = tills Ctrl-C")
    args = parser.parse_args()
    fart = max(0.2, min(3.0, args.fart))

    print("Kontrollera: basen fastspänd, fritt runt armen. Ctrl-C avbryter.")
    for n in range(args.nedrakning, 0, -1):
        print(f"  startar om {n} ...", flush=True)
        time.sleep(1)

    robot = anslut(args.port, steg=None)
    bana = Bana(robot, fart)
    try:
        hem = leder(robot)
        g0 = hem["gripper"]
        oppen = min(g0 + 45, 90)
        print("startläge:", {k: round(v, 1) for k, v in hem.items()})
        varv = 0
        while args.varv == 0 or varv < args.varv:
            varv += 1
            if varv > 1:
                time.sleep(2.0)
                print(f"\nvarv {varv}")
            t0 = time.monotonic()

            print("vaknar"); bana.glid(MITT, 1.8)
            print("ser sig omkring")
            bana.glid({"shoulder_pan": 30}, 0.5)
            bana.glid({"shoulder_pan": -30}, 0.8)
            bana.glid({"shoulder_pan": 0}, 0.5)
            print("nickar")
            for _ in range(2):
                bana.glid({"wrist_flex": 25}, 0.3)
                bana.glid({"wrist_flex": -25}, 0.4)
            bana.glid({"wrist_flex": 0}, 0.3)
            print("vinkar")
            for _ in range(3):
                bana.glid({"wrist_roll": 45}, 0.3)
                bana.glid({"wrist_roll": -45}, 0.45)
            bana.glid({"wrist_roll": 0}, 0.3)
            print("klappar")
            for _ in range(3):
                bana.glid({"gripper": oppen}, 0.2)
                bana.glid({"gripper": g0}, 0.2)
            print("somnar"); bana.glid({k: hem[k] for k in LEDER}, 1.8)
            print(f"klart på {time.monotonic() - t0:.1f} s:",
                  {k: round(v, 1) for k, v in leder(robot).items()})
    except KeyboardInterrupt:
        print("AVBRUTET: armen håller sitt nuvarande läge")
    finally:
        robot.disconnect()


if __name__ == "__main__":
    main()
