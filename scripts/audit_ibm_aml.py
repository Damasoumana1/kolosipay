# Usage : python audit_ibm_aml.py <HI-Small_Trans.csv>
import duckdb,sys
c=duckdb.connect()
c.execute(f"""create table t as select column00 as ts, column01||'_'||column02 as src, column03||'_'||column04 as dst,
 column07::double as paid, column08 as cur, column09 as fmt, column10::int as y
 from read_csv('{sys.argv[1]}',header=false,skip=1,timestampformat='%Y/%m/%d %H:%M',
 columns={{'column00':'TIMESTAMP','column01':'VARCHAR','column02':'VARCHAR','column03':'VARCHAR','column04':'VARCHAR','column05':'DOUBLE','column06':'VARCHAR','column07':'DOUBLE','column08':'VARCHAR','column09':'VARCHAR','column10':'INTEGER'}})""")
def q(n,s): print('##',n); print(c.execute(s).df().to_string()); print()
q('global','select count(*) n,sum(y) blanchiment,avg(y)*100 pct,min(ts),max(ts),(select count(*) from (select src from t union select dst from t)) comptes from t')
q('jour',"select ts::date jour,count(*) n,sum(y) y,round(avg(y)*100,3) pct from t group by 1 order by 1")
q('format','select fmt,count(*) n,sum(y) y,round(avg(y)*100,3) pct from t group by 1 order by 2 desc')
q('boucles sur soi','select (src=dst) soi,count(*) n,sum(y) y from t group by 1')
q('devises','select count(distinct cur) from t')
q('comptes des deux cotes','select count(*) from (select src from t where src<>dst intersect select dst from t where src<>dst)')
q('degre sortant','select quantile_cont(k,[.5,.9,.99,1]) from (select count(*) k from t where src<>dst group by src)')
