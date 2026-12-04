"""Skicka en åtgärd till Atech-kortet och skriv ut kortets textsvar.

Används med diagnosprojekten: `arm_diag` (firmware/), `scan` (busscan) och
`probe` (pinprobe). Atechs `Board.call` läser bara JSON-rader, men
diagnosen skrivs som vanlig text, därför läser vi porten själva.

    python firmware/diagnostik/fraga.py arm_diag
    python firmware/diagnostik/fraga.py scan --port /dev/ttyACM1
"""

import argparse
import json
import time

import serial


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("action", help="åtgärden att skicka, t.ex. arm_diag")
    parser.add_argument("--port", default="/dev/ttyACM0")
    parser.add_argument("--sekunder", type=float, default=5.0)
    args = parser.parse_args()

    with serial.Serial(args.port, 115200, timeout=0.3) as port:
        time.sleep(0.3)
        port.reset_input_buffer()
        port.write((json.dumps({"action": args.action, "value": ""}) + "\n").encode())
        slut = time.time() + args.sekunder
        while time.time() < slut:
            rad = port.readline().decode(errors="replace").rstrip()
            if rad:
                print(rad)
            if '"type":"ack"' in rad:
                break


if __name__ == "__main__":
    main()
