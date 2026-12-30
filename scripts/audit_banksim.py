# Usage : python audit_banksim.py <bs140513_032310.csv>
import sys
import duckdb
c = duckdb.connect()
c.execute(f"create table t as select * from read_csv('{sys.argv[1]}', header=true, quote='''')")
def q(n, s):
    print("##", n); print(c.execute(s).df().to_string()); print()
q("global", "select count(*) n, sum(fraud) fraudes, 100*avg(fraud) pct, min(step), max(step), count(distinct customer) clients, count(distinct merchant) marchands from t")
q("doublons", "select count(*)-(select count(*) from (select distinct * from t)) d from t")
q("constantes", "select count(distinct zipcodeOri) zo, count(distinct zipMerchant) zm from t")
q("categorie", "select category, count(*) n, sum(fraud) f, 100*avg(fraud) pct, median(amount) med, median(amount) filter (fraud=1) med_f from t group by 1 order by pct desc")
q("marchands", "select merchant, count(*) n, sum(fraud) f, 100*avg(fraud) pct from t group by 1 order by pct desc")
q("periode", "select step//20 p, count(*) n, sum(fraud) f, 100*avg(fraud) pct from t group by 1 order by 1")
q("fraudes par jour", "select f, count(*) jours from (select step, sum(fraud) f from t group by 1) group by 1 order by 1")
q("clients", "select quantile_cont(n,[0,.5,1]) tx, avg((f>0)::int) part_fraudes, max(f) from (select customer, count(*) n, sum(fraud) f from t group by 1)")
q("montant", "select fraud, quantile_cont(amount,[.01,.5,.9,.99,1]) q, sum((amount=0)::int) zero from t group by 1")
q("age/genre", "select age, gender, count(*) n, 100*avg(fraud) pct from t group by 1,2 order by 1,2")
