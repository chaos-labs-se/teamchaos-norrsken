"""Kameratest för Linux: hittar USB-kameran, läser bilder en stund och säger
om anslutningen håller. Sparar en testbild i bilder/ (gitignorerad).

    source .venv/bin/activate
    python harness/kameratest.py                    # letar efter USB2.0_CAM1
    python harness/kameratest.py --namn Logitech    # annan kamera, del av namnet
    python harness/kameratest.py --lista            # visa alla kameror

Varför: vår USB-kamera kopplade in och ur sig 17 gånger på 11 sekunder och
höll aldrig mer än 0,8 s (glapp i kabeln eller kontakten). Skriptet visar
direkt om en annan dator, port eller kabel gör skillnad.

Läser bara den kamera som matchar namnet, aldrig laptopens egen eller
lokalens mötesrumskamera.
"""

import argparse
import glob
import os
import time
from pathlib import Path

import cv2

REPO = Path(__file__).resolve().parents[1]


def kameror() -> list[tuple[str, str]]:
    """(namn i /dev/v4l/by-id, /dev/videoN) för de bildströmmar som finns nu."""
    ut = []
    for lank in sorted(glob.glob("/dev/v4l/by-id/*-video-index0")):
        mal = os.path.realpath(lank)
        if os.path.exists(mal):                      # gamla länkar kan peka på ingenting
            ut.append((os.path.basename(lank), mal))
    return ut


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--namn", default="USB2.0_CAM1", help="del av kamerans namn")
    parser.add_argument("--sekunder", type=float, default=20.0)
    parser.add_argument("--lista", action="store_true")
    args = parser.parse_args()

    if args.lista:
        for namn, enhet in kameror():
            print(f"{enhet}  {namn}")
        return

    traffar = [(n, e) for n, e in kameror() if args.namn.lower() in n.lower()]
    if not traffar:
        raise SystemExit(f"ingen kamera med '{args.namn}' i namnet. Kör --lista, "
                         "och kolla `journalctl -k -f` medan du kopplar in den.")
    namn, enhet = traffar[0]
    index = int(enhet.removeprefix("/dev/video"))
    print(f"testar {enhet} ({namn}) i {args.sekunder:.0f} s")

    cap = cv2.VideoCapture(index, cv2.CAP_V4L2)
    if not cap.isOpened():
        raise SystemExit("kameran syns men går inte att öppna: kopplades den ur precis?")

    bilder, missar, forsvann, sparad = 0, 0, 0, None
    t0 = time.monotonic()
    while time.monotonic() - t0 < args.sekunder:
        if not os.path.exists(enhet):
            forsvann += 1
            print(f"  {time.monotonic() - t0:5.1f} s: kameran FÖRSVANN från USB")
            cap.release()
            while time.monotonic() - t0 < args.sekunder and not os.path.exists(enhet):
                time.sleep(0.05)
            if not os.path.exists(enhet):
                break
            print(f"  {time.monotonic() - t0:5.1f} s: tillbaka, öppnar igen")
            time.sleep(0.5)
            cap = cv2.VideoCapture(index, cv2.CAP_V4L2)
            continue
        ok, bild = cap.read()
        if ok:
            bilder += 1
            if bilder == 30:                        # efter att exponeringen satt sig
                Path(REPO / "bilder").mkdir(exist_ok=True)
                sparad = REPO / "bilder" / "kameratest.jpg"
                cv2.imwrite(str(sparad), bild)
                h, w = bild.shape[:2]
                print(f"  testbild {w}x{h} sparad: {sparad}")
        else:
            missar += 1
            time.sleep(0.02)
    cap.release()

    tid = time.monotonic() - t0
    print(f"\n{bilder} bilder på {tid:.1f} s ({bilder / tid:.1f} bilder/s), "
          f"{missar} missade läsningar, försvann {forsvann} gånger")
    if forsvann == 0 and bilder > 10 * tid:
        print("RESULTAT: kameran håller")
    elif forsvann:
        print("RESULTAT: kameran tappar USB. Kabel, kontakt eller ström")
    else:
        print("RESULTAT: kameran är kvar men ger få bilder. Prova en annan port")


if __name__ == "__main__":
    main()
