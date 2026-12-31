# Usage : python test_moteur_graphe.py
# Motifs construits a la main, comparaison avec une version naive, et test de causalite.
import numpy as np
from moteur_graphe import K, NOMS_LOCAL, NOMS_MOTIF, calculer

COL = {n: i for i, n in enumerate(NOMS_LOCAL + NOMS_MOTIF)}

def lancer(aretes, n=60):
    a = np.array(aretes, dtype=np.int64)
    return calculer(a[:, 0].astype(np.int32), a[:, 1].astype(np.int32), a[:, 2].astype(np.int32), np.ones(len(a)), n, 16)

def naif(aretes):
    res = []
    for a, b, t in aretes:
        der = {}
        for x, y, u in aretes:
            if u < t: der[(x, y)] = max(u, der.get((x, y), -1))
        s = lambda k: {y: u for (x, y), u in der.items() if x == k}
        e = lambda k: {x: u for (x, y), u in der.items() if y == k}
        c3 = sum(der.get((x, a), -1) > u for x, u in s(b).items() if x != a)
        c4 = sum(1 for x, u in s(b).items() if x != a for y, v in e(a).items()
                 if y not in (b, x) and u < der.get((x, y), -1) < v)
        rg = max([sum(1 for x, v in e(b).items() if x not in (a, o) and 0 <= der.get((o, x), -1) < v)
                  for o in e(a) if o != b] or [0])
        res.append([len(s(a)), len(e(a)), len(e(b)), len(s(b)), (a, b) in der, (b, a) in der, c3, c4, rg,
                    sum(t - v <= 1440 for v in e(b).values()), sum(t - u <= 1440 for u in s(a).values())])
    return np.array(res, float)

def test_motifs():
    assert lancer([(0, 1, 1), (1, 0, 2)])[1, COL["retour_2"]] == 1
    assert lancer([(0, 1, 1), (1, 2, 2), (2, 0, 3)])[2, COL["cycle_3"]] == 1
    assert lancer([(1, 2, 1), (0, 1, 2), (2, 0, 3)])[2, COL["cycle_3"]] == 0      # dates dans le desordre
    assert lancer([(0, 1, 1), (1, 2, 2), (2, 3, 3), (3, 0, 4)])[3, COL["cycle_4"]] == 1
    r = lancer([(0, 1, 1), (0, 2, 1), (0, 3, 1), (1, 9, 2), (2, 9, 3), (3, 9, 4)])
    assert r[:, COL["regroupement"]].tolist() == [0, 0, 0, 0, 1, 2]

def graphe_aleatoire(graine, n=14, m=250):   # moins de K voisins : le plafond n'intervient pas
    g = np.random.default_rng(graine)
    t = np.sort(g.integers(0, 4000, m))
    return [(int(a), int((a + d) % n), int(u)) for a, d, u in zip(g.integers(0, n, m), g.integers(1, n, m), t)]

def test_version_naive():
    c = [COL[k] for k in ["src_nb_dest", "src_nb_orig", "dst_nb_orig", "dst_nb_dest", "paire_vue"] + NOMS_MOTIF]
    for s in range(8):
        a = graphe_aleatoire(s)
        assert np.array_equal(lancer(a)[:, c], naif(a))

def test_causalite():
    a = graphe_aleatoire(99)
    coupe = next(i for i in range(120, len(a)) if a[i][2] != a[i - 1][2])
    assert np.array_equal(lancer(a)[:coupe], lancer(a[:coupe]))                  # le futur ne change rien
    b = [(x, y, 5) for x, y, _ in a[:20]]
    assert not lancer(b).clip(0).any()                                            # meme minute : rien n'est visible

if __name__ == "__main__":
    for nom, f in list(globals().items()):
        if nom.startswith("test_"): f(); print("ok", nom)
