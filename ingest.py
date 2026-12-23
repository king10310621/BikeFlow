"""2023 NYC -> CSV and compact per-month aggregates. Python 3.11+."""
from pathlib import Path
import duckdb,zipfile,time,sys,shutil,json,hashlib,urllib.request
R=Path(__file__).resolve().parent
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def extract(root,m,partial=False):
    path=root/'2023.zip'
    if not path.exists():urllib.request.urlretrieve('https://s3.amazonaws.com/tripdata/2023-citibike-tripdata.zip',path)
    with zipfile.ZipFile(path) as z:
        f=next(x for x in z.infolist() if not x.filename.startswith('_') and x.filename.endswith(f'2023{m}-citibike-tripdata.zip'))
        if partial:
            while not set(range(f.header_offset//4194304*4194304,f.header_offset+f.compress_size+256,4194304))<=set(map(int,(root/'parts').read_text().split())):
                time.sleep(5)
        sub=root/f'{m}.zip'
        with z.open(f) as s,sub.open('wb') as target:shutil.copyfileobj(s,target)
    folder=root/'csv'/m
    folder.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(sub) as inner:
        for e in inner.infolist():
            name=Path(e.filename).name
            if not name.endswith('.csv') or name.startswith('.') or '__MACOSX' in e.filename:continue
            with inner.open(e) as src,(folder/name).open('wb') as out:
                header=src.readline()
                assert header.decode('utf-8-sig').strip().split(',')=='ride_id rideable_type started_at ended_at start_station_name start_station_id end_station_name end_station_id start_lat start_lng end_lat end_lng member_casual'.split()
                out.write(header)
                shutil.copyfileobj(src,out)
    return folder

def ingest(root,m,partial=False):
    out=root/'agg'/m
    out.mkdir(parents=True,exist_ok=True)
    status=out/'quality.json'
    if status.exists():return
    folder=extract(root,m,partial)
    print(m,'extracted',flush=True)
    c=duckdb.connect(config={'threads':3,'memory_limit':'1250MB','temp_directory':str(root/'spill'),'preserve_insertion_order':False})
    c.read_csv(str(folder/'*.csv'),all_varchar=True).create_view('raw')
    c.execute("""create temp table checked as with t as (
     select ride_id id,try_cast(started_at as timestamp) t,try_cast(ended_at as timestamp) u,start_station_id s,end_station_id d,
      start_station_name sn,end_station_name dn,try_cast(start_lat as double) la,try_cast(start_lng as double) lo,
      try_cast(end_lat as double) ea,try_cast(end_lng as double) eo,member_casual typ from raw)
     select *,epoch_ms(u)-epoch_ms(t) ms, case
       when id is null then 'format'
       when not coalesce(regexp_full_match(s,'[A-Za-z0-9._-]+') and regexp_full_match(d,'[A-Za-z0-9._-]+'),false) then 'station'
       when t is null or u is null then 'time'
       when ms not between 60000 and 7200000 then 'duration'
       when not coalesce(la>40.45 and la<40.95 and ea>40.45 and ea<40.95 and lo> -74.30 and lo< -73.65 and eo> -74.30 and eo< -73.65,false) then 'geo'
       when typ is null or typ not in ('member','casual') then 'user'
       else 'valid' end reason from t""")
    q=dict(c.execute('select reason,count(*) from checked group by 1').fetchall())
    c.execute("create view rides as select * from checked where reason='valid'")
    c.execute("create macro grp(h) as if(isodow(h)<6,'W','E')||case when hour(h) in (7,8) then 'AM' when hour(h) in (17,18) then 'PM' else 'REST' end")
    c.execute("""create view events as select s st,sn nm,t h,la lat,lo lon,1 a,0 b from rides union all select d,dn,u,ea,eo,0,1 from rides""")
    def copy(name,query):
        c.execute(f"copy ({query}) to '{(out/(name+'.parquet')).as_posix().replace(chr(39),chr(39)*2)}' (format parquet,compression zstd)")
    copy('id','select id from checked')
    copy('events',"""select st,h::date dt,hour(h) hr,sum(a)::integer o,sum(b)::integer i from events group by 1,2,3""")
    copy('locations','select st,nm,sum(lat) lat,sum(lon) lon,count(*) n from events group by 1,2')
    copy('grid','select grp(h) g,floor((lon+74)*168.6)::int x,floor((lat-40.75)*222.4)::int y,sum(a)::int o,sum(b)::int i from events group by 1,2,3')
    copy('od','select grp(t) g,s,d,count(*)::int n from rides group by 1,2,3')
    copy('times','select t::date dt,hour(t) hr,typ,count(*) n,sum(ms)::bigint ms from rides group by 1,2,3')
    c.close()
    q['month']=m
    q['csv']={p.name:[p.stat().st_size,sha(p)] for p in sorted(folder.glob('*.csv'))}
    status.write_text(json.dumps(q),encoding='utf8')
    print(m,q['valid'],flush=True)

if __name__=='__main__':
    root=Path(sys.argv[1]).resolve()
    root.mkdir(parents=True,exist_ok=True)
    for i in range(1,13):ingest(root,f'{i:02}','--partial' in sys.argv)
    print('zip',sha(root/'2023.zip'))
