"""Livebild från handledskameran i webbläsaren, och senaste bilden på disk.

    source .venv/bin/activate
    python -u harness/live.py                 # http://127.0.0.1:8090
    python -u harness/live.py --kamera C920   # annan kamera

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
    def __init__(self, namn: str):
        super().__init__(daemon=True)
        traffar = [(n, e) for n, e in kameror() if namn.lower() in n.lower()]
        if not traffar:
            raise SystemExit(f"ingen kamera med '{namn}' i namnet (python harness/kameratest.py --lista)")
        self.enhet = traffar[0][1]
        self.cap = cv2.VideoCapture(int(self.enhet.removeprefix("/dev/video")), cv2.CAP_V4L2)
        self.cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
        self.jpg = b""
        self.n = 0
        self.lock = threading.Lock()

    def run(self) -> None:
        senast_fil = 0.0
        while True:
            ok, b = self.cap.read()
            if not ok:
                print("kameran gav ingen bild, försöker igen", flush=True)
                time.sleep(0.5)
                continue
            ren = cv2.imencode(".jpg", b, [cv2.IMWRITE_JPEG_QUALITY, 90])[1].tobytes()
            if time.monotonic() - senast_fil > 0.5:           # ren bild till disk, utan kors
                tmp = FIL.with_suffix(".tmp.jpg")
                tmp.write_bytes(ren)
                os.replace(tmp, FIL)
                senast_fil = time.monotonic()
            h, w = b.shape[:2]
            cv2.line(b, (w // 2 - 12, h // 2), (w // 2 + 12, h // 2), (0, 255, 255), 1)
            cv2.line(b, (w // 2, h // 2 - 12), (w // 2, h // 2 + 12), (0, 255, 255), 1)
            with self.lock:
                self.jpg = cv2.imencode(".jpg", b, [cv2.IMWRITE_JPEG_QUALITY, 80])[1].tobytes()
                self.n += 1


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--kamera", default="USB2.0_CAM1")
    parser.add_argument("--port", type=int, default=8090)
    args = parser.parse_args()
    FIL.parent.mkdir(exist_ok=True)

    kam = Kamera(args.kamera)
    kam.start()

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
