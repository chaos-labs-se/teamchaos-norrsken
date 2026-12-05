"""Livebild från handledskameran i webbläsaren, och senaste bilden på disk.

    source .venv/bin/activate
    python -u harness/live.py                 # http://127.0.0.1:8090
    python -u harness/live.py --kamera C920   # annan kamera
    python -u harness/live.py --se            # med igenkänningen utritad live

Bara ett program åt gången kan läsa kameran. Därför äger live.py den och
skriver senaste bildrutan till bilder/live.jpg två gånger i sekunden. Andra
skript läser den filen i stället för kameran, till exempel:

    python harness/se.py --bild bilder/live.jpg --tomt
    python harness/se.py --bild bilder/live.jpg --live

Lyssnar bara på 127.0.0.1, syns alltså bara på den här datorn.
"""

import argparse
import os
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import cv2

from kameratest import kameror

REPO = Path(__file__).resolve().parents[1]
FIL = REPO / "bilder/live.jpg"

SIDA = b"""<!doctype html><meta charset="utf-8"><title>Handledskameran</title>
<style>body{margin:0;background:#111;color:#ddd;font:14px system-ui;display:grid;place-items:center;min-height:100vh}
img{max-width:100vw;max-height:92vh;image-rendering:auto}p{margin:6px}</style>
<img src="/strom" alt="livebild"><p>Handledskameran, live. Korset = bildens mitt.</p>"""


class Kamera(threading.Thread):
    def __init__(self, namn: str, exponering: int = 0):
        super().__init__(daemon=True)
        self.namn = namn
        self.exponering = exponering
        if not self._oppna():
            raise SystemExit(f"ingen kamera med '{namn}' i namnet (python harness/kameratest.py --lista)")
        self.jpg = b""
        self.n = 0
        self.lock = threading.Lock()
        self.ra = None          # senaste bilden utan ritningar, för igenkänningen
        self.igenk = None       # Igenkanning-tråden, om --se

    def _oppna(self) -> bool:
        traffar = [(n, e) for n, e in kameror() if self.namn.lower() in n.lower()]
        if not traffar:
            return False
        self.enhet = traffar[0][1]
        self.cap = cv2.VideoCapture(int(self.enhet.removeprefix("/dev/video")), cv2.CAP_V4L2)
        self.cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
        if self.exponering:
            # Automatiken mäter på det svarta bordet och bränner ut papperet.
            # Fast exponering ger också samma ljus som bilden av tomt bord.
            # V4L2: 1 = manuell, tiden i enheter om 0,1 ms.
            self.cap.set(cv2.CAP_PROP_AUTO_EXPOSURE, 1)
            self.cap.set(cv2.CAP_PROP_EXPOSURE, self.exponering)
        return self.cap.isOpened()

    def run(self) -> None:
        senast_fil = 0.0
        fel = 0
        while True:
            ok, b = self.cap.read()
            if not ok:
                # USB-kameran kan koppla ur och in sig; den gamla anslutningen
                # är då död, så öppna den på nytt
                fel += 1
                if fel >= 5:
                    print(time.strftime("%H:%M:%S"), "kameran borta, öppnar den igen", flush=True)
                    self.cap.release()
                    time.sleep(1.0)
                    self._oppna()
                    fel = 0
                time.sleep(0.2)
                continue
            fel = 0
            ren = cv2.imencode(".jpg", b, [cv2.IMWRITE_JPEG_QUALITY, 90])[1].tobytes()
            if time.monotonic() - senast_fil > 0.5:           # ren bild till disk, utan kors
                tmp = FIL.with_suffix(".tmp.jpg")
                tmp.write_bytes(ren)
                os.replace(tmp, FIL)
                senast_fil = time.monotonic()
            with self.lock:
                self.ra = b.copy()
            h, w = b.shape[:2]
            if self.igenk:
                b = self.igenk.rita(b)
            else:
                cv2.line(b, (w // 2 - 12, h // 2), (w // 2 + 12, h // 2), (0, 255, 255), 1)
                cv2.line(b, (w // 2, h // 2 - 12), (w // 2, h // 2 + 12), (0, 255, 255), 1)
            with self.lock:
                self.jpg = cv2.imencode(".jpg", b, [cv2.IMWRITE_JPEG_QUALITY, 80])[1].tobytes()
                self.n += 1


PLOCKA = {"metall", "plast"}
STATUS = REPO / "bilder/status.txt"     # skrivs av sortera.py medan den kör


def sorterarens_status() -> str | None:
    """Vad sorteraren gör just nu, eller None om den inte kör."""
    try:
        if time.time() - STATUS.stat().st_mtime > 120:
            return None
        return STATUS.read_text().strip() or None
    except OSError:
        return None


def ascii(text: str) -> str:
    return text.translate(str.maketrans("åäöÅÄÖ", "aaoAAO"))    # OpenCV kan inte rita å, ä, ö


class Igenkanning(threading.Thread):
    """Kör se.Ogon på senaste bilden hela tiden och ritar ut svaren.

    Läser om bilden av tomt bord när filen ändras, så att `se.py --tomt`
    fungerar medan livebilden går.
    """

    def __init__(self, kam: "Kamera"):
        super().__init__(daemon=True)
        from se import TOMT, Ogon
        self.kam, self.tomt_fil = kam, TOMT
        self.tid = TOMT.stat().st_mtime
        self.ogon = Ogon(cv2.imread(str(TOMT)))
        self.foremal = []
        self.ms = 0.0

    def run(self) -> None:
        while True:
            if self.tomt_fil.stat().st_mtime != self.tid:
                self.tid = self.tomt_fil.stat().st_mtime
                self.ogon.tomt = cv2.imread(str(self.tomt_fil))
            with self.kam.lock:
                ra = None if self.kam.ra is None else self.kam.ra.copy()
            if ra is None:
                time.sleep(0.1)
                continue
            t = time.monotonic()
            self.foremal, _ = self.ogon.titta(ra)
            self.ms = (time.monotonic() - t) * 1000
            time.sleep(0.15)

    def rita(self, b):
        from se import ENGELSKA, rita
        st = sorterarens_status()
        # Rutorna stämmer bara när armen står i tittläget: medan den rör sig
        # jämförs bilden med fel bild av tomt bord och allt blir "föremål".
        if st is None or st in ("looking", "done"):
            b = rita(b, self.foremal, ENGELSKA)
            for f in self.foremal:
                gor = "PICK" if f.klass in PLOCKA else "NO"
                cv2.putText(b, gor, (f.x + 4, f.y + f.h - 8), cv2.FONT_HERSHEY_SIMPLEX, 0.8,
                            (40, 220, 40) if gor == "PICK" else (40, 40, 230), 2)
            rad = f"sees {len(self.foremal)} objects, {self.ms:.0f} ms per frame, local, no network"
        else:
            rad = "local, no network"
        cv2.rectangle(b, (0, 0), (b.shape[1], 26), (20, 20, 20), -1)
        cv2.putText(b, rad, (8, 18), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (230, 230, 230), 1)
        if st:
            h = b.shape[0]
            cv2.rectangle(b, (0, h - 44), (b.shape[1], h), (20, 20, 20), -1)
            cv2.putText(b, ascii(st.upper()), (12, h - 14), cv2.FONT_HERSHEY_SIMPLEX, 0.9,
                        (80, 230, 255), 2)
        return b


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--kamera", default="USB2.0_CAM1")
    parser.add_argument("--port", type=int, default=8090)
    parser.add_argument("--se", action="store_true", help="känn igen föremålen och rita ut dem live")
    parser.add_argument("--exponering", type=int, default=80,
                        help="fast exponering i 0,1 ms (80 passar vitt papper på mörkt bord), 0 = automatik")
    args = parser.parse_args()
    FIL.parent.mkdir(exist_ok=True)

    kam = Kamera(args.kamera, args.exponering)
    kam.start()
    if args.se:
        kam.igenk = Igenkanning(kam)
        kam.igenk.start()

    class Svar(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_GET(self):
            if self.path == "/":
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.end_headers()
                self.wfile.write(SIDA)
            elif self.path == "/strom":
                self.send_response(200)
                self.send_header("Content-Type", "multipart/x-mixed-replace; boundary=ram")
                self.end_headers()
                forra = -1
                try:
                    while True:
                        with kam.lock:
                            n, jpg = kam.n, kam.jpg
                        if n != forra and jpg:
                            self.wfile.write(b"--ram\r\nContent-Type: image/jpeg\r\n\r\n" + jpg + b"\r\n")
                            forra = n
                        time.sleep(0.03)
                except (BrokenPipeError, ConnectionResetError):
                    pass
            else:
                self.send_error(404)

    print(f"livebild från {kam.enhet}: http://127.0.0.1:{args.port}  (senaste bilden: {FIL})", flush=True)
    ThreadingHTTPServer(("127.0.0.1", args.port), Svar).serve_forever()


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
