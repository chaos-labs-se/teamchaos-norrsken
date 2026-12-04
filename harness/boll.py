"""Hitta folibollen i kamerabilden: liten, ljus och glansig (mycket textur)."""
import cv2
import numpy as np


def kandidater(bild, troskel=200, min_struktur=6.0, min_yta=60, max_bredd=230):
    """Alla ljusa, kompakta klumpar med struktur som (x, y, bredd, textur), bäst först.

    Strukturen (utsmetad Laplace) skiljer skrynklig folie (cirka 9) från
    lampans släta reflex i bordet (cirka 3), som är nästan lika ljus.
    """
    gra = cv2.cvtColor(bild, cv2.COLOR_BGR2GRAY)
    h, w = gra.shape
    lap = np.abs(cv2.Laplacian(cv2.GaussianBlur(gra, (3, 3), 0), cv2.CV_32F))
    struktur = cv2.GaussianBlur(lap, (15, 15), 0)
    ljus = ((gra > troskel) & (struktur > min_struktur)).astype(np.uint8)
    ljus = cv2.morphologyEx(ljus, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    n, _, stats, cent = cv2.connectedComponentsWithStats(ljus)
    ut = []
    for i in range(1, n):
        x, y, bw, bh, yta = stats[i]
        if yta < min_yta or bw > max_bredd or bh > max_bredd:
            continue
        if not 0.4 < bw / bh < 2.5:                 # kablar och kanter är avlånga
            continue
        if x <= 1 or y <= 1 or x + bw >= w - 1:      # papper som går ut ur bilden
            continue
        fyllnad = yta / (bw * bh)
        if fyllnad < 0.35:
            continue
        ruta = gra[y:y + bh, x:x + bw].astype(float)
        textur = float(ruta.std())                   # folie: glans och skuggor
        ut.append((float(cent[i][0]), float(cent[i][1]), int(bw), textur))
    return sorted(ut, key=lambda k: -k[3])


NIVAER = [(200, 6.0), (220, 10.0), (230, 12.0)]


def hitta(bild, nara=None, bredd=None, radie=170):
    """Kandidaten närmast förra läget (eller den glansigaste), med rimlig storlek."""
    bast = None
    # flera nivåer: nära bordet flyter bollen ihop med reflexen på den mildaste
    alla = [k for tr, st in NIVAER for k in kandidater(bild, troskel=tr, min_struktur=st)]
    if nara is None:
        alla.sort(key=lambda k: -k[3])
    for x, y, bw, textur in alla:
        avst = 0.0 if nara is None else float(np.hypot(x - nara[0], y - nara[1]))
        if avst > radie:
            continue
        if bredd is not None and not 0.6 * bredd <= bw <= 2.0 * bredd + 20:
            continue
        if nara is None:
            return x, y, bw
        if bast is None or avst < bast[0]:
            bast = (avst, x, y, bw)
    return None if bast is None else bast[1:]
