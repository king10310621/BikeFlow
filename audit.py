"""Cross-check Java independent annual CSV replay, Python cube and Java partitioner."""
from annual import *
def main(root):
    c=duckdb.connect(config={'memory_limit':'1050MB','threads':3,'temp_directory':str(root/'audit_tmp')})
    c.read_parquet(str(root/'agg'/'??'/'events.parquet')).create_view('ev')
    c.read_csv(str(root/'check.tsv'),columns={'k':'varchar','a':'bigint','b':'bigint'},delimiter='\t',header=False).create_view('java')
    keys,diff=c.execute("""with actual as (select * from java where starts_with(k,'S|')),
     expected as (select 'S|'||st||'|'||dt::varchar||'|'||case when hr in (7,8) then 'AM' when hr in (17,18) then 'PM' else 'REST' end k,sum(o) a,sum(i) b from ev group by 1)
     select count(*),count(*) filter(where actual.a is distinct from expected.a or actual.b is distinct from expected.b)
     from expected full join actual using(k)""").fetchone()
    assert diff==0
    data=read('annual.json')
    q=dict(c.execute("select substr(k,3),a from java where k like 'Q|%'").fetchall())
    assert all(q.get(k,0)==v for k,v in data['quality'].items())
    assert c.execute("select b from java where k='Q|valid'").fetchone()[0]==sum(t[-1] for t in data['times'])
    test=read('spatial.json')['tests']
    seen=set()
    for row in (out/'partition-check.tsv').read_text().splitlines():
        p,k,arr=row.split('\t')
        assert test[p][k]['load']==json.loads(arr)
        seen.add((p,k))
    assert len(seen)==24
    save('audit.json',dict(station_day_band_keys=keys,mismatches=diff,partitions=len(seen),quality=q))
    print(keys,diff,len(seen))
if __name__=='__main__':main(Path(sys.argv[1]))
