# Usage : python comparer_methodes.py <paysim|banksim> <entree.parquet> <dossier_resultats> [processus]
# Memes methodes, memes hyperparametres et meme regle de decoupage pour les deux jeux.
import sys
from pathlib import Path
import numpy as np
import pandas as pd
from joblib import Parallel, delayed, parallel_config
from sklearn.ensemble import HistGradientBoostingClassifier, IsolationForest, RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import FunctionTransformer, StandardScaler

GRAINES, TIRAGES, BUDGET, MAX_NORMALES = 5, 500, 1000, 300_000
JEUX = {
    "paysim": {"coupure": 354, "variables": {
        "Référence": ["is_tr", "amount", "n_prev", "s_prev", "m_prev", "gap"]}},
    "banksim": {"coupure": 89, "variables": {
        "Référence": ["amount", "cli_n", "cli_moy", "cli_max", "cli_gap"],
        "Montant seul": ["amount"],
        "Référence + historique commerçant": ["amount", "cli_n", "cli_moy", "cli_max", "cli_gap", "mar_n", "mar_moy"],
        "Référence + catégorie": ["amount", "cli_n", "cli_moy", "cli_max", "cli_gap", "categorie"]}},
}
METHODES = ["Montant décroissant", "Régression logistique", "Isolation Forest", "Random Forest", "Gradient boosting"]
DETERMINISTES = {"Montant décroissant", "Régression logistique"}

def par_blocs(f, x, taille=200_000):
    """Predit par blocs : meme resultat, memoire bornee."""
    return np.concatenate([f(x.iloc[i:i + taille]) for i in range(0, len(x), taille)])

def scores(methode, train, test, f, graine):
    if methode == "Montant décroissant":
        return test.amount.to_numpy()
    if methode == "Isolation Forest":  # sans etiquettes : tirage au taux de fraude naturel
        x = train.sample(min(len(train), MAX_NORMALES), random_state=graine)
        m = make_pipeline(SimpleImputer(strategy="constant", fill_value=-1), IsolationForest(n_estimators=200, random_state=graine)).fit(x[f])
        return -par_blocs(m.score_samples, test[f])
    neg = train[train.y == 0]
    x = pd.concat([train[train.y == 1], neg.sample(min(len(neg), MAX_NORMALES), random_state=0)])
    if methode == "Régression logistique":
        m = make_pipeline(SimpleImputer(strategy="constant", fill_value=-1),
                          FunctionTransformer(lambda v: np.sign(v) * np.log1p(np.abs(v))), StandardScaler(), LogisticRegression(max_iter=1000))
    elif methode == "Random Forest":
        m = make_pipeline(SimpleImputer(strategy="constant", fill_value=-1),
                          RandomForestClassifier(n_estimators=100, min_samples_leaf=20, random_state=graine))
    else:
        m = HistGradientBoostingClassifier(max_iter=200, learning_rate=0.05, early_stopping=True, random_state=graine)
    m.fit(x[f], x.y)
    return par_blocs(lambda b: m.predict_proba(b)[:, 1], test[f])

def ap_ponderees(y, p, pas, poids):
    """PR-AUC exacte pour chaque tirage ; les ex aequo sont regroupes comme dans scikit-learn.
    On compte par periode les transactions au-dessus de chaque score de fraude, puis on pondere."""
    seuils = np.unique(p[y == 1])                       # croissants ; seuls ces scores contribuent
    k, n = len(seuils), poids.shape[1]
    rang = np.searchsorted(seuils, p, side="right") - 1  # -1 : sous toutes les fraudes
    ok = rang >= 0
    def cumul(masque):
        h = np.bincount(rang[masque] * n + pas[masque], minlength=k * n).reshape(k, n)
        return np.cumsum(h[::-1], axis=0).astype(float) @ poids.T.astype(float)
    tot, tp = cumul(ok), cumul(ok & (y == 1))
    gain = np.diff(tp, axis=0, prepend=0)
    return (gain * tp / np.maximum(tot, 1)).sum(axis=0) / tp[-1]

def une_tache(jeu, chemin, methode, nom_vars, graine):
    d = pd.read_parquet(chemin)
    cfg = JEUX[jeu]
    train, test = d[d.step <= cfg["coupure"]], d[d.step > cfg["coupure"]]
    p = scores(methode, train, test, cfg["variables"][nom_vars], graine)
    y, montant = test.y.to_numpy(), test.amount.to_numpy()
    pas = (test.step - test.step.min()).to_numpy()
    n = pas.max() + 1
    # Reechantillonnage des periodes entieres ; memes tirages pour toutes les methodes.
    poids = np.random.default_rng(0).multinomial(n, np.full(n, 1 / n), size=TIRAGES)
    tete = np.argsort(-p, kind="stable")[:BUDGET]
    ap = average_precision_score(y, p)
    assert abs(ap - ap_ponderees(y, p, pas, np.ones((1, n), int))[0]) < 1e-9
    return {"variables": nom_vars, "methode": methode, "graine": graine, "taux_fraude": y.mean(), "PR-AUC": ap,
            "ROC-AUC": roc_auc_score(y, p), "P@1000": y[tete].mean(),
            "montant_intercepte": (montant * y)[tete].sum() / (montant * y).sum()}, ap_ponderees(y, p, pas, poids)

def comparer(jeu, chemin, processus=4):
    taches = [(m, "Référence", g) for m in METHODES for g in range(1 if m in DETERMINISTES else GRAINES)]
    taches += [("Gradient boosting", v, g) for v in JEUX[jeu]["variables"] if v != "Référence" for g in range(GRAINES)]
    with parallel_config("loky", inner_max_num_threads=1):
        res = Parallel(n_jobs=processus)(delayed(une_tache)(jeu, chemin, *t) for t in taches)
    brut = pd.DataFrame([r for r, _ in res])
    brut["boot"] = [b for _, b in res]
    lignes, tirages = [], {}
    for (v, m), g in brut.groupby(["variables", "methode"], sort=False):
        b = np.mean(np.stack(g.boot), axis=0)
        tirages[(v, m)] = b
        moy = g[["taux_fraude", "PR-AUC", "ROC-AUC", "P@1000", "montant_intercepte"]].mean()
        lignes.append({"jeu": jeu, "variables": v, "methode": m, **moy, "ic_bas": np.quantile(b, .025),
                       "ic_haut": np.quantile(b, .975), "ecart_type_graines": g["PR-AUC"].std(ddof=0)})
    ref = [m for m in METHODES]
    paires = [{"jeu": jeu, "methode_1": a, "methode_2": b,
               "ecart_moyen": (d := tirages[("Référence", a)] - tirages[("Référence", b)]).mean(),
               "ic_bas": np.quantile(d, .025), "ic_haut": np.quantile(d, .975)}
              for i, a in enumerate(ref) for b in ref[i + 1:]]
    return pd.DataFrame(lignes), pd.DataFrame(paires)

if __name__ == "__main__":
    jeu, chemin, sortie = sys.argv[1], sys.argv[2], Path(sys.argv[3])
    sortie.mkdir(exist_ok=True)
    r, p = comparer(jeu, chemin, int(sys.argv[4]) if len(sys.argv) > 4 else 4)
    r.round(6).to_csv(sortie / f"comparaison_{jeu}.csv", index=False)
    p.round(6).to_csv(sortie / f"ecarts_{jeu}.csv", index=False)
    print(r.drop(columns=["jeu"]).round(4).to_string()); print(p.round(4).to_string())
