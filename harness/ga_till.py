"""Kör armen till ett inlärt läge, till exempel tillbaka till tittläget.

    source .venv/bin/activate
    python -u harness/ga_till.py titta
    python -u harness/ga_till.py lada_metall
    python -u harness/ga_till.py titta --nollstall   # efter överlastskydd (Status 32)

Lägena lärs in med lar_in.py och ligger i harness/poser.json. Rörelsen är
densamma som sorteraren gör mellan lägena (plocka.till_lage): stora
handledsrörelser för sig. Momentet är kvar efteråt, armen håller läget.

Säkerhet: ingen får hålla i armen när den rör sig. Ctrl-C stoppar och armen
håller sitt nuvarande läge.
"""

import argparse
import os
import time

from forsta_rorelse import STANDARDPORT, anslut, leder
from greppa import Arm
from lar_in import hamta
from plocka import till_lage


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("namn", help="lägets namn i poser.json, till exempel titta")
    parser.add_argument("--sek", type=float, default=2.0, help="hur lång tid rörelsen tar")
    parser.add_argument("--nollstall", action="store_true",
                        help="nollställ överlastskyddet först: någon håller armen, momentet släpps en kort stund")
    parser.add_argument("--utan-enter", action="store_true",
                        help="inga frågor: med --nollstall bara nollställning (6 s att lyfta armen), "
                             "annars rör sig armen direkt efter nedräkningen")
    parser.add_argument("--port", default=os.environ.get("ARM_PORT", STANDARDPORT))
    args = parser.parse_args()

    lage = hamta(args.namn)

    def fraga(text: str, sek: float) -> None:
        if args.utan_enter:
            print(text.split(", tryck")[0].split(" och tryck")[0], f"({sek:.0f} s)", flush=True)
            time.sleep(sek)
        else:
            input(text)

    robot = anslut(args.port, steg=None)
    try:
        # Servon i överlastskydd (Status 32) ger nästan ingen kraft. anslut()
        # har redan satt målet till där armen står, så ett snabbt av och på
        # för just de servona nollställer skyddet utan att armen hinner sjunka.
        status = robot.bus.sync_read("Status", normalize=False, num_retry=3)
        for led, v in status.items():
            if v & 32:
                robot.bus.write("Torque_Enable", led, 0, num_retry=3)
                robot.bus.write("Torque_Enable", led, 1, num_retry=3)
                print(f"{led} stod i överlastskydd, nollställt")
        if args.nollstall:
            # En servo i överlastskydd ger nästan ingen kraft tills momentet
            # slås av och på. Armen sjunker då, så någon måste hålla den.
            fraga("HÅLL I ARMEN och tryck Enter, då släpps momentet: ", 3)
            robot.bus.disable_torque(num_retry=3)
            fraga("Momentet är av. Lyft armen en bit från bordet, håll den still och tryck Enter: ", 6)
            robot.bus.sync_write("Goal_Position",
                                 robot.bus.sync_read("Present_Position", normalize=False, num_retry=3),
                                 normalize=False)
            robot.bus.enable_torque(num_retry=3)
            print("servona är nollställda och håller armen där den är")
            if args.utan_enter:
                print("släpp armen; kör sedan utan --nollstall för att flytta den")
                return
        fraga(f"Armen går till '{args.namn}'. Släpp den, stå undan och tryck Enter: ", 0)
        for n in range(3, 0, -1):
            print(f"  startar om {n} ...", flush=True)
            time.sleep(1)
        slap = till_lage(Arm(robot), lage, args.sek)
        print(f"framme i '{args.namn}', släp {slap:.1f} grader:",
              {k: round(v, 1) for k, v in leder(robot).items()})
    except KeyboardInterrupt:
        print("\nAVBRUTET: armen håller sitt nuvarande läge")
    finally:
        robot.disconnect()


if __name__ == "__main__":
    main()
