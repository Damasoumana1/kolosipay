# Usage : python baseline_leakage.py <configuration> <entree.parquet>
import sys
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import average_precision_score, roc_auc_score

CONFIGS = {
    "A_all_balances": ["is_tr", "amount", "hr", "obo", "nbo", "obd", "nbd"],
    "B_no_balances": ["is_tr", "amount", "hr"],
    "C_no_balances_no_hour": ["is_tr", "amount"],
    "D_no_balances_no_hour_desthist": ["is_tr", "amount", "n_prev", "s_prev", "m_prev", "gap"],
}

def evaluer(config, data, graines=3):
    """Retourne (scores par graine, etiquettes du test, predictions de la premiere graine)."""
    f = CONFIGS[config]
    train, test = data[data.step <= 354], data[data.step > 354]
    neg = train[train.y == 0].sample(300_000, random_state=0)
    app = pd.concat([train[train.y == 1], neg])
    lignes, premiere = [], None
    for s in range(graines):
        m = HistGradientBoostingClassifier(max_iter=200, learning_rate=0.05, random_state=s, early_stopping=True)
        p = m.fit(app[f], app.y).predict_proba(test[f])[:, 1]
        premiere = p if premiere is None else premiere
        tete = np.argsort(-p, kind="stable")[:1000]
        lignes.append((average_precision_score(test.y, p), roc_auc_score(test.y, p), test.y.values[tete].mean()))
    return pd.DataFrame(lignes, columns=["PR-AUC", "ROC-AUC", "P@1000"]), test.y.values, premiere

if __name__ == "__main__":
    r, y, _ = evaluer(sys.argv[1], pd.read_parquet(sys.argv[2]))
    print(sys.argv[1], f"test={len(y)} fraudes={y.sum()}", "moyenne", r.mean().round(4).to_dict(), "ecart-type", r.std(ddof=0).round(4).to_dict())
