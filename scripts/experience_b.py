# Usage : python experience_b.py <ibm.parquet> <HI-Small_Patterns.txt> <dossier_resultats> [processus]
# Q2 : les variables de graphe ameliorent-elles la detection par rapport aux variables transactionnelles ?
import hashlib
import sys
from functools import lru_cache
from pathlib import Path
import numpy as np
import pandas as pd
from joblib import Parallel, delayed, parallel_config
from sklearn.metrics import average_precision_score, roc_auc_score
from comparer_methodes import GRAINES, MAX_NORMALES, TIRAGES, ap_ponderees, scores
from moteur_graphe import NOMS_LOCAL, NOMS_MOTIF

COUPURE = 5 * 24 - 1            # jours 1 a 5 : entrainement ; jours 6 a 10 : test
BUDGETS = [1000, 5000, 20000]
TRANSAC = ["montant", "meme_banque"] + [f"{p}_{v}" for p in ("emis", "recu") for v in ("n", "moy", "max", "gap")]
GLOBAL = ["pr_src", "pr_dst", "meme_commu", "taille_src", "taille_dst"]
JEUX = {
    "Transaction + historique": TRANSAC,
    "+ relation nouvelle": TRANSAC + ["paire_vue"],
    "+ voisinage": TRANSAC + NOMS_LOCAL,
    "+ voisinage + motifs": TRANSAC + NOMS_LOCAL + NOMS_MOTIF,
    "+ graphe complet": TRANSAC + NOMS_LOCAL + NOMS_MOTIF + GLOBAL,
    "Graphe complet sans relation nouvelle": [v for v in TRANSAC + NOMS_LOCAL + NOMS_MOTIF + GLOBAL if v != "paire_vue"],
    "Référence avec raccourcis": TRANSAC + ["format", "devise"],
    "Graphe complet avec raccourcis": TRANSAC + NOMS_LOCAL + NOMS_MOTIF + GLOBAL + ["format", "devise"],
}

def lire_motifs(chemin):
    """Associe chaque transaction d'un reseau decrit a son motif."""
    lignes, motif, num = [], None, -1
    for l in Path(chemin).read_text().splitlines():
        if l.startswith("BEGIN"):
            motif, num = l.split(" - ")[1].split(":")[0].strip(), num + 1
        elif l.startswith("END"):
            motif = None
        elif motif and l.strip():
            lignes.append((l.strip(), motif, num))
    return pd.DataFrame(lignes, columns=["ligne", "motif", "reseau"])

@lru_cache(maxsize=1)
def donnees(chemin):
    """Chargees une fois par processus. Les transactions normales d'entrainement sont tirees ici, une fois pour toutes."""
    d = pd.read_parquet(chemin, columns=list(dict.fromkeys(sum(JEUX.values(), []) + ["step", "y", "id"])))
    d = d.astype({c: "float32" for c in d.columns if c not in ("step", "y", "id")}).rename(columns={"montant": "amount"})
    train, test = d[d.step <= COUPURE], d[d.step > COUPURE].copy()
    neg = train[train.y == 0]
    return pd.concat([train[train.y == 1], neg.sample(min(len(neg), MAX_NORMALES), random_state=0)]), test

def une_tache(chemin, methode, nom, graine):
    f = ["amount" if v == "montant" else v for v in JEUX[nom]]
    train, test = donnees(chemin)
    p = scores(methode, train, test, f, graine)
    y, pas = test.y.to_numpy(), (test.step - COUPURE - 1).to_numpy()
    n = pas.max() + 1
    poids = np.random.default_rng(0).multinomial(n, np.full(n, 1 / n), size=TIRAGES)
    ordre = np.argsort(-p, kind="stable")
    r = {"variables": nom, "methode": methode, "graine": graine, "taux_fraude": y.mean(),
         "PR-AUC": average_precision_score(y, p), "ROC-AUC": roc_auc_score(y, p)}
    for b in BUDGETS:
        r[f"P@{b}"] = y[ordre[:b]].mean(); r[f"R@{b}"] = y[ordre[:b]].sum() / y.sum()
    rang = np.empty(len(p), int); rang[ordre] = np.arange(len(p))
    fraude = y == 1
    return r, ap_ponderees(y, p, pas, poids), pd.DataFrame({"id": test.id.to_numpy()[fraude], "rang": rang[fraude], "graine": graine})

def avec_reprise(chemin, methode, nom, graine):
    """Garde chaque modele evalue sur disque ; recalcule si les donnees ou les variables changent."""
    empreinte = repr((methode, nom, graine, JEUX[nom], COUPURE, MAX_NORMALES, TIRAGES, Path(chemin).stat().st_mtime_ns))
    f = Path(chemin).with_name("cache_experience_b") / (hashlib.sha1(empreinte.encode()).hexdigest() + ".pkl")
    if not f.exists():
        f.parent.mkdir(exist_ok=True)
        pd.to_pickle(une_tache(chemin, methode, nom, graine), f.with_suffix(".tmp"), compression=None)
        f.with_suffix(".tmp").replace(f)
    return pd.read_pickle(f, compression=None)

def main(chemin, motifs, sortie, processus):
    # Rappel par motif : chaque fraude est reliee a sa ligne du CSV. Controle fait avant l'entrainement.
    m = lire_motifs(motifs).set_index("ligne").motif
    fraudes = pd.read_parquet(chemin, columns=["id", "y", "step"]).query("y == 1")
    voulus = set(fraudes.id)
    with open(Path(motifs).with_name("HI-Small_Trans.csv")) as fh:
        next(fh); lignes_csv = {i: l.strip() for i, l in enumerate(fh, 1) if i in voulus}
    brutes = fraudes.id.map(lignes_csv)
    assert brutes.str.endswith(",1").all() and (brutes.str[8:10].astype(int) - 1 == fraudes.step // 24).all(), "appariement incorrect"
    type_motif = pd.Series(brutes.map(m).fillna("(sans motif décrit)").to_numpy(), index=fraudes.id)
    print("fraudes par motif", type_motif.value_counts().to_dict(), flush=True)

    taches = [("Gradient boosting", v, g) for v in JEUX for g in range(GRAINES)]
    taches += [("Random Forest", v, g) for v in ("Transaction + historique", "+ graphe complet") for g in range(GRAINES)]
    taches += [("Montant décroissant", "Transaction + historique", 0)]
    with parallel_config("loky", inner_max_num_threads=1):
        res = Parallel(n_jobs=processus, verbose=10, batch_size=1)(delayed(avec_reprise)(chemin, *t) for t in taches)
    brut = pd.DataFrame([r for r, _, _ in res]); brut["i"] = range(len(res))
    lignes, tirages, rangs = [], {}, []
    for (v, m), g in brut.groupby(["variables", "methode"], sort=False):
        b = np.mean([res[i][1] for i in g.i], axis=0); tirages[(v, m)] = b
        lignes.append({"variables": v, "methode": m, **g.drop(columns=["variables", "methode", "graine", "i"]).mean(),
                       "ic_bas": np.quantile(b, .025), "ic_haut": np.quantile(b, .975), "ecart_type_graines": g["PR-AUC"].std(ddof=0)})
        if m == "Gradient boosting":
            rangs += [res[i][2].assign(variables=v) for i in g.i]
    gb, rf = "Gradient boosting", "Random Forest"
    ref = "Transaction + historique"
    comp = [((ref, gb), (ref, "Montant décroissant")), (("+ relation nouvelle", gb), (ref, gb)), (("+ voisinage", gb), ("+ relation nouvelle", gb)), (("+ voisinage + motifs", gb), ("+ voisinage", gb)),
            (("+ graphe complet", gb), ("+ voisinage + motifs", gb)), (("+ graphe complet", gb), (ref, gb)), (("+ graphe complet", gb), ("+ relation nouvelle", gb)), (("Graphe complet sans relation nouvelle", gb), (ref, gb)), (("+ graphe complet", rf), (ref, rf)),
            (("Référence avec raccourcis", gb), (ref, gb)), (("Graphe complet avec raccourcis", gb), ("Référence avec raccourcis", gb))]
    ecarts = pd.DataFrame([{"variante": " / ".join(a), "base": " / ".join(b), "gain": (d := tirages[a] - tirages[b]).mean(),
                            "ic_bas": np.quantile(d, .025), "ic_haut": np.quantile(d, .975)} for a, b in comp])
    rangs = pd.concat(rangs)
    rangs["motif"] = rangs.id.map(type_motif)
    par_motif = rangs.assign(**{f"R@{b}": rangs["rang"] < b for b in BUDGETS}).groupby(["variables", "motif"], sort=False).agg(
        n=("id", "nunique"), **{f"R@{b}": (f"R@{b}", "mean") for b in BUDGETS}).reset_index()
    sortie.mkdir(exist_ok=True)
    for nom, t in [("graphe", pd.DataFrame(lignes)), ("graphe_ecarts", ecarts), ("graphe_motifs", par_motif)]:
        t.round(6).to_csv(sortie / f"{nom}_ibm.csv", index=False); print(t.round(4).to_string(), flush=True)

if __name__ == "__main__":
    import experience_b     # par son nom : les processus paralleles peuvent ainsi garder les donnees en cache
    experience_b.main(sys.argv[1], sys.argv[2], Path(sys.argv[3]), int(sys.argv[4]) if len(sys.argv) > 4 else 2)
