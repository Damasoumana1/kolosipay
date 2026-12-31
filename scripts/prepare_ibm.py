# Usage : python prepare_ibm.py <HI-Small_Trans.csv> <sortie.parquet>
# Transactions entre comptes differents, du 1er au 10 septembre 2022.
import random
import sys
import time
import duckdb
import igraph as ig
import numpy as np
import pandas as pd
from moteur_graphe import NOMS_LOCAL, NOMS_MOTIF, calculer

def charger(csv):
    c = duckdb.connect(config={"memory_limit": "3GB"})
    c.execute(f"""create table brut as select b1||'_'||a1 s, b2||'_'||a2 d,
      (epoch(ts)/60)::bigint m, * from read_csv('{csv}', header=false, skip=1, parallel=false, timestampformat='%Y/%m/%d %H:%M',
      columns={{'ts':'TIMESTAMP','b1':'VARCHAR','a1':'VARCHAR','b2':'VARCHAR','a2':'VARCHAR','recu':'DOUBLE','dr':'VARCHAR',
      'paye':'DOUBLE','dp':'VARCHAR','format':'VARCHAR','y':'INTEGER'}})""")
    # rowid suit l'ordre du fichier (row_number() sans ordre ne le garantit pas) : id = numero de ligne, en-tete exclu.
    c.execute("create view periode as select rowid + 1 id, * from brut where ts < '2022-09-11'")
    # Cours constants, deduits des operations de change du fichier (aucun lien avec l'etiquette).
    c.execute("create table cours as select dp, median(recu/paye) r from brut where dr='US Dollar' and paye>0 and ts < '2022-09-11' group by dp")
    c.execute("create table comptes as select n, (row_number() over (order by n) - 1)::int k from (select s n from periode union select d from periode)")
    c.execute("""create table t as select id, a.k src, b.k dst, (m - (select min(m) from brut))::int tmin, paye*r montant,
      (b1=b2)::int meme_banque, (dense_rank() over (order by format)-1)::int format, (dense_rank() over (order by p.dp)-1)::int devise, y
      from periode p join cours using (dp) join comptes a on a.n=s join comptes b on b.n=d where s<>d""")
    def hist(cle, p):
        return f"""select {cle}, tmin, coalesce(sum(n) over w,0)::float {p}_n, coalesce(sum(v) over w/sum(n) over w,0)::float {p}_moy,
          coalesce(max(x) over w,0)::float {p}_max, (tmin-max(tmin) over w)::float {p}_gap
          from (select {cle}, tmin, count(*) n, sum(montant::decimal(28,4))::double v, max(montant) x from t group by {cle}, tmin)
          window w as (partition by {cle} order by tmin rows between unbounded preceding and 1 preceding)"""
    df = c.execute(f"""with e as ({hist('src','emis')}), r as ({hist('dst','recu')})
      select * from t join e using (src, tmin) join r using (dst, tmin) order by tmin, id""").df()
    return df, c.execute("select count(*) from comptes").fetchone()[0]

def global_quotidien(df, n):
    """PageRank et communautes du graphe des jours precedents, recalcules chaque jour."""
    jour = (df.tmin // 1440).to_numpy()
    s, d = df.src.to_numpy(np.int64), df.dst.to_numpy(np.int64)
    G = np.zeros((len(df), 5), np.float32); G[:, 3:] = -1
    for j in range(1, jour.max() + 1):
        cle = np.unique(s[jour < j] * n + d[jour < j])
        noeuds, inv = np.unique(np.r_[cle // n, cle % n], return_inverse=True)
        ar = inv.reshape(2, -1).T
        g = ig.Graph(n=len(noeuds), edges=ar, directed=True)
        pr = np.zeros(n); pr[noeuds] = np.array(g.pagerank()) * len(noeuds)
        random.seed(0); ig.set_random_number_generator(random)
        com = np.full(n, -1); com[noeuds] = g.as_undirected().community_leiden("modularity", n_iterations=2).membership
        taille = np.bincount(com[noeuds])
        q = jour == j; a, b = s[q], d[q]
        G[q] = np.c_[pr[a], pr[b], (com[a] == com[b]) & (com[a] >= 0), np.where(com[a] >= 0, taille[com[a]], -1), np.where(com[b] >= 0, taille[com[b]], -1)]
    return pd.DataFrame(G, columns=["pr_src", "pr_dst", "meme_commu", "taille_src", "taille_dst"], index=df.index)

def preparer(csv, sortie):
    t0 = time.time(); df, n = charger(csv); print("lecture et historique", round(time.time() - t0), "s", len(df), n, flush=True)
    t0 = time.time()
    X = calculer(df.src.to_numpy(np.int32), df.dst.to_numpy(np.int32), df.tmin.to_numpy(np.int32), df.montant.to_numpy(float), n, 23)
    print("moteur de graphe", round(time.time() - t0), "s", flush=True)
    for i, c in enumerate(NOMS_LOCAL + NOMS_MOTIF): df[c] = X[:, i]
    del X; t0 = time.time()
    df = df.join(global_quotidien(df, n)); print("graphe quotidien", round(time.time() - t0), "s", flush=True)
    df["step"] = df.tmin // 60                 # heure : unite de reechantillonnage
    df.to_parquet(sortie, index=False)

if __name__ == "__main__":
    preparer(sys.argv[1], sys.argv[2])
