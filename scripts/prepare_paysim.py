# Usage : python prepare_paysim.py <paysim.csv> <sortie.parquet>
# Historique du destinataire : uniquement les heures strictement anterieures.
import sys
import duckdb

def preparer(csv, sortie):
    duckdb.connect().execute(f"""
    copy (
      with t as (select * from read_csv_auto('{csv}')),
      h as (select nameDest, step, count(*) n, sum(amount::decimal(18,2)) s, max(amount) m
            from t group by nameDest, step),
      p as (select nameDest, step,
              coalesce(sum(n) over w, 0)::bigint n_prev, coalesce(sum(s) over w, 0)::double s_prev,
              coalesce(max(m) over w, 0) m_prev, step - max(step) over w gap
            from h window w as (partition by nameDest order by step
                                rows between unbounded preceding and 1 preceding))
      select step, (type='TRANSFER')::int is_tr, amount, step%24 hr, oldbalanceOrg obo, newbalanceOrig nbo,
             oldbalanceDest obd, newbalanceDest nbd, n_prev, s_prev, m_prev, gap, isFraud y
      from t join p using (nameDest, step)
      where type in ('TRANSFER','CASH_OUT') and step <= 720
      order by step, nameOrig, nameDest, amount, type
    ) to '{sortie}' (format parquet)""")

if __name__ == "__main__":
    preparer(sys.argv[1], sys.argv[2])
