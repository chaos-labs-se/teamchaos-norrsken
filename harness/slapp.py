"""Släpp momentet på followern så att armen blir slapp och kan föras för hand.

HÅLL I ARMEN innan du kör: utan moment faller den ner.

    source .venv/bin/activate
    python harness/slapp.py
"""

import argparse
import os
import time

from forsta_rorelse import STANDARDPORT, anslut


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--port", default=os.environ.get("ARM_PORT", STANDARDPORT))
    args = parser.parse_args()

    print("HÅLL I ARMEN. Momentet släpps om 3 s, Ctrl-C avbryter.")
    for n in (3, 2, 1):
        print(f"  {n} ...", flush=True)
        time.sleep(1)
    robot = anslut(args.port)
    robot.bus.disable_torque(num_retry=3)
    robot.disconnect()
    print("momentet är av, armen är slapp")


if __name__ == "__main__":
    main()
