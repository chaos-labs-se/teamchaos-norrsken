"""Första rörelsen: läs followerns leder, öppna gripdonet och stäng det igen.

Grunden för harnessen. Visar hur vi ansluter med kalibreringen i repot,
läser lederna i grader och flyttar en led säkert.

    source .venv/bin/activate
    python harness/forsta_rorelse.py
    python harness/forsta_rorelse.py --port COM5        # Windows
    ARM_PORT=/dev/ttyACM0 python harness/forsta_rorelse.py

Säkerhet:
- max_relative_target begränsar varje kommando till några grader (eller
  procent för gripdonet) från där servot är just då. Därför skickar vi målet
  i en loop tills leden är framme: en enda send_action räcker inte.
- Momentet släpps inte vid frånkoppling, annars faller armen. Den håller
  sitt läge tills strömmen bryts eller momentet slås av.
"""

import argparse
import os
import time
from pathlib import Path

from lerobot.robots.so_follower import SO101Follower, SO101FollowerConfig

REPO = Path(__file__).resolve().parents[1]
STANDARDPORT = "/dev/serial/by-id/usb-1a86_USB_Single_Serial_5B14031689-if00"


def anslut(port: str, steg: float | None = 5.0, p: int = 16) -> SO101Follower:
    """steg = max_relative_target i grader per kommando, None stänger av den.

    Gränsen räknas från där servot ÄR, så den bromsar också: med LeRobots
    mjuka servoinställning (P = 16) kryper armen. Tidsstyrda banor
    (se demo_hej.py) behöver den inte.

    p = servonas P-koefficient. LeRobot använder 16 (mjukt, armen sjunker
    8-10 grader under tyngden), Feetechs standard är 32 (styvare).
    """
    cfg = SO101FollowerConfig(
        port=port,
        id="chaos_follower",
        calibration_dir=REPO / "calibration/robots/so_follower",
        max_relative_target=steg,
        disable_torque_on_disconnect=False,
        position_p_coefficient=p,
    )
    robot = SO101Follower(cfg)
    # Har armen flyttats för hand med momentet av står servonas mål kvar på
    # det gamla läget, och då rycker armen dit när connect() slår på momentet.
    # Sätt målet till där armen står först.
    robot.bus.connect()
    robot.bus.sync_write("Goal_Position",
                         robot.bus.sync_read("Present_Position", normalize=False, num_retry=3),
                         normalize=False)
    robot.bus.disconnect(disable_torque=False)
    robot.connect(calibrate=False)
    # is_calibrated läser alla servon utan omförsök; en enstaka störning på
    # bussen ("Parsing error") ska inte stoppa oss.
    for forsok in range(3):
        try:
            kalibrerad = robot.is_calibrated
            break
        except ConnectionError:
            if forsok == 2:
                robot.disconnect()
                raise
            time.sleep(0.2)
    if not kalibrerad:
        robot.disconnect()
        raise SystemExit("ingen kalibrering för chaos_follower, se docs/setup.md steg 3")
    return robot


def leder(robot: SO101Follower) -> dict[str, float]:
    return {k.removesuffix(".pos"): v for k, v in robot.get_observation().items()}


def flytta(robot: SO101Follower, led: str, mal: float, tolerans: float = 1.5,
           timeout: float = 4.0, dt: float = 0.03) -> float:
    """Skicka målet tills leden är inom toleransen eller tiden har gått."""
    slut = time.monotonic() + timeout
    while time.monotonic() < slut:
        nu = leder(robot)[led]
        if abs(nu - mal) <= tolerans:
            return nu
        robot.send_action({f"{led}.pos": mal})
        time.sleep(dt)
    return leder(robot)[led]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--port", default=os.environ.get("ARM_PORT", STANDARDPORT))
    parser.add_argument("--oppna", type=float, default=40.0,
                        help="hur mycket gripdonet öppnas, 0-100 (standard 40)")
    args = parser.parse_args()

    robot = anslut(args.port)
    try:
        fore = leder(robot)
        print("före: ", {k: round(v, 1) for k, v in fore.items()})
        g0 = fore["gripper"]
        oppen = min(g0 + args.oppna, 90.0)
        print(f"öppnar gripdonet {g0:.1f} -> {oppen:.1f}: nådde {flytta(robot, 'gripper', oppen):.1f}")
        print(f"stänger gripdonet -> {g0:.1f}: nådde {flytta(robot, 'gripper', g0):.1f}")
        print("efter:", {k: round(v, 1) for k, v in leder(robot).items()})
    finally:
        robot.disconnect()
        print("frånkopplad, momentet är kvar på (armen håller sitt läge)")


if __name__ == "__main__":
    main()
