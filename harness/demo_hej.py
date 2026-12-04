"""Demo: armen vaknar, ser sig omkring, nickar, vinkar, klappar och somnar.

Alla rörelser är mjuka (smoothstep) och symmetriska kring mittläget, så de
fungerar oavsett åt vilket håll en led räknar plus. Armen återvänder till
läget den startade i.

    source .venv/bin/activate
    python harness/demo_hej.py

Säkerhet:
- Basen MÅSTE vara fastspänd: i mittläget sticker underarmen ut framåt.
- Nedräkning innan start. Ctrl-C stoppar direkt och armen håller sitt läge.
- max_relative_target begränsar varje kommando till 4 grader.
- Nödstopp på riktigt: dra ur strömmen till styrkortet (armen faller då).
"""

import argparse
import os
import time

from forsta_rorelse import STANDARDPORT, anslut, leder

LEDER = ["shoulder_pan", "shoulder_lift", "elbow_flex", "wrist_flex", "wrist_roll", "gripper"]
MITT = {"shoulder_pan": 0.0, "shoulder_lift": 0.0, "elbow_flex": 0.0,
        "wrist_flex": 0.0, "wrist_roll": 0.0}


def glid(robot, mal: dict[str, float], sekunder: float, hz: float = 40.0) -> None:
    """Flytta lederna i mal mjukt till målet under given tid, vänta in dem."""
    start = leder(robot)
    steg = max(1, int(sekunder * hz))
    for i in range(1, steg + 1):
        t = i / steg
        s = t * t * (3 - 2 * t)
        robot.send_action({f"{k}.pos": start[k] + (v - start[k]) * s for k, v in mal.items()})
        time.sleep(1 / hz)
    slut = time.monotonic() + 1.5
    while time.monotonic() < slut:
        nu = leder(robot)
        if all(abs(nu[k] - v) < 2.0 for k, v in mal.items()):
            return
        robot.send_action({f"{k}.pos": v for k, v in mal.items()})
        time.sleep(1 / hz)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--port", default=os.environ.get("ARM_PORT", STANDARDPORT))
    parser.add_argument("--nedrakning", type=int, default=8)
    args = parser.parse_args()

    print("Kontrollera: basen fastspänd, fritt runt armen. Ctrl-C avbryter.")
    for n in range(args.nedrakning, 0, -1):
        print(f"  startar om {n} ...", flush=True)
        time.sleep(1)

    robot = anslut(args.port, steg=4.0)
    try:
        hem = leder(robot)
        g0 = hem["gripper"]
        print("startläge:", {k: round(v, 1) for k, v in hem.items()})

        print("vaknar"); glid(robot, MITT, 3.5)
        print("ser sig omkring")
        glid(robot, {"shoulder_pan": 25}, 1.0)
        glid(robot, {"shoulder_pan": -25}, 1.6)
        glid(robot, {"shoulder_pan": 0}, 1.0)
        print("nickar")
        for _ in range(2):
            glid(robot, {"wrist_flex": 20}, 0.5)
            glid(robot, {"wrist_flex": -20}, 0.7)
        glid(robot, {"wrist_flex": 0}, 0.5)
        print("vinkar")
        for _ in range(2):
            glid(robot, {"wrist_roll": 40}, 0.5)
            glid(robot, {"wrist_roll": -40}, 0.8)
        glid(robot, {"wrist_roll": 0}, 0.5)
        print("klappar")
        for _ in range(2):
            glid(robot, {"gripper": min(g0 + 45, 90)}, 0.4)
            glid(robot, {"gripper": g0}, 0.4)
        print("somnar"); glid(robot, {k: hem[k] for k in LEDER}, 3.5)
        print("klart:", {k: round(v, 1) for k, v in leder(robot).items()})
    except KeyboardInterrupt:
        print("AVBRUTET: armen håller sitt nuvarande läge")
    finally:
        robot.disconnect()


if __name__ == "__main__":
    main()
