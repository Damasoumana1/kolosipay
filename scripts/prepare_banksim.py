# Usage : python prepare_banksim.py <bs140513_032310.csv> <sortie.parquet>
# Historiques client et commercant : uniquement les jours strictement anterieurs.
import sys
import duckdb

def _historique(cle, prefixe):
    return f"""
      select {cle}, step,
        coalesce(sum(n) over w, 0)::bigint {prefixe}_n,
        coalesce(sum(s) over w / sum(n) over w, 0)::double {prefixe}_moy,
        coalesce(max(m) over w, 0) {prefixe}_max, step - max(step) over w {prefixe}_gap
      from (select {cle}, step, count(*) n, sum(amount::decimal(18,2)) s, max(amount) m from t group by {cle}, step)
      window w as (partition by {cle} order by step rows between unbounded preceding and 1 preceding)"""

def preparer(csv, sortie):
    duckdb.connect().execute(f"""
    copy (
      with t as (select row_number() over () id, * from read_csv('{csv}', header=true, quote='''', parallel=false)),
      c as ({_historique('customer', 'cli')}), m as ({_historique('merchant', 'mar')})
      select step, amount, (dense_rank() over (order by category) - 1)::int categorie,
             cli_n, cli_moy, cli_max, cli_gap, mar_n, mar_moy, fraud y
      from t join c using (customer, step) join m using (merchant, step)
      order by id
    ) to '{sortie}' (format parquet)""")

if __name__ == "__main__":
    preparer(sys.argv[1], sys.argv[2])
