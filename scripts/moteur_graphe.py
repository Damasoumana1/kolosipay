"""Variables de graphe causales : chaque transaction ne voit que les transactions strictement anterieures.

Les transactions sont lues dans l'ordre du temps. Toutes celles d'une meme minute sont interrogees
avant d'etre ajoutees au graphe. Pour borner le cout, les motifs explorent les K derniers voisins distincts.
"""
import numpy as np
from numba import njit

K = 20
NOMS_LOCAL = ["src_nb_dest", "src_nb_orig", "dst_nb_orig", "dst_nb_dest", "paire_vue", "src_transit", "dst_transit"]
NOMS_MOTIF = ["retour_2", "cycle_3", "cycle_4", "regroupement", "fan_in_24h", "fan_out_24h"]

@njit(cache=True)
def _case(cles, cle, masque):
    h = (cle * np.int64(-7046029254386353131))
    i = (h ^ (h >> 32)) & masque
    while cles[i] != -1 and cles[i] != cle:
        i = (i + 1) & masque
    return i

@njit(cache=True)
def _temps(cles, temps, a, b, n, masque):
    i = _case(cles, a * n + b, masque)
    return temps[i] if cles[i] != -1 else -1

@njit(cache=True)
def calculer(src, dst, t, montant, n, bits):
    """t en minutes, trie. Retourne une matrice (transactions, variables)."""
    m = len(src)
    masque = np.int64((1 << bits) - 1)
    cles = np.full(1 << bits, -1, np.int64)
    temps = np.zeros(1 << bits, np.int32)          # derniere date de chaque arete
    vs = np.full((n, K), -1, np.int32); ts = np.zeros((n, K), np.int32)   # destinataires recents
    ve = np.full((n, K), -1, np.int32); te = np.zeros((n, K), np.int32)   # emetteurs recents
    ds = np.zeros(n, np.int32); de = np.zeros(n, np.int32)                # degres distincts
    recu = np.zeros(n); emis = np.zeros(n)
    X = np.zeros((m, 13), np.float32)
    i = 0
    while i < m:
        j = i
        while j < m and t[j] == t[i]:
            j += 1
        for q in range(i, j):
            a, b, now = np.int64(src[q]), np.int64(dst[q]), t[q]
            X[q, 0] = ds[a]; X[q, 1] = de[a]; X[q, 2] = de[b]; X[q, 3] = ds[b]
            X[q, 4] = _temps(cles, temps, a, b, n, masque) >= 0
            X[q, 5] = emis[a] / recu[a] if recu[a] > 0 else -1   # compte de passage : emis proche de recu
            X[q, 6] = emis[b] / recu[b] if recu[b] > 0 else -1
            X[q, 7] = _temps(cles, temps, b, a, n, masque) >= 0
            c3 = 0; c4 = 0
            for u in range(min(ds[b], K)):
                x = np.int64(vs[b, u])
                if x == a:
                    continue
                if _temps(cles, temps, x, a, n, masque) > ts[b, u]:      # b -> x -> a, dates croissantes
                    c3 += 1
                for v in range(min(de[a], K)):
                    y = np.int64(ve[a, v])
                    if y == b or y == x or te[a, v] <= ts[b, u]:
                        continue
                    w = _temps(cles, temps, x, y, n, masque)             # b -> x -> y -> a
                    if ts[b, u] < w < te[a, v]:
                        c4 += 1
            X[q, 8] = c3; X[q, 9] = c4
            # Regroupement : une source s a paye a et d'autres comptes x qui ont deja paye b
            meilleur = 0
            for u in range(min(de[a], K)):
                s = np.int64(ve[a, u]); c = 0
                if s == b:
                    continue
                for v in range(min(de[b], K)):
                    x = np.int64(ve[b, v])
                    if x == a or x == s:
                        continue
                    w = _temps(cles, temps, s, x, n, masque)
                    if 0 <= w < te[b, v]:
                        c += 1
                meilleur = max(meilleur, c)
            X[q, 10] = meilleur
            f = 0
            for v in range(min(de[b], K)):
                f += now - te[b, v] <= 1440
            X[q, 11] = f
            f = 0
            for u in range(min(ds[a], K)):
                f += now - ts[a, u] <= 1440
            X[q, 12] = f
        for q in range(i, j):
            a, b = np.int64(src[q]), np.int64(dst[q])
            emis[a] += montant[q]; recu[b] += montant[q]
            h = _case(cles, a * n + b, masque)
            if cles[h] == -1:
                cles[h] = a * n + b
                p = ds[a] % K; vs[a, p] = b; ts[a, p] = t[q]; ds[a] += 1
                p = de[b] % K; ve[b, p] = a; te[b, p] = t[q]; de[b] += 1
            else:                                                       # arete connue : on rafraichit sa date
                for u in range(min(ds[a], K)):
                    if vs[a, u] == b: ts[a, u] = t[q]
                for v in range(min(de[b], K)):
                    if ve[b, v] == a: te[b, v] = t[q]
            temps[h] = t[q]
        i = j
    return X
