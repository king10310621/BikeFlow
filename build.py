from pathlib import Path
import json
R=Path(__file__).resolve().parent
def read(name):return json.loads((R/'results'/f'{name}.json').read_text(encoding='utf8'))
data=read('annual')
data['bench']=json.loads((R/'emr/summary.json').read_text(encoding='utf8'))
for name in ['scores','dispatch','policy','spatial','impact']:data[name]=read(name)
data['shore']=json.loads((R/'shore.json').read_text())
page=(R/'dashboard.html.in').read_text(encoding='utf8').replace('__DATA__',json.dumps(data,ensure_ascii=False,separators=(',',':'),allow_nan=False).replace('<','\\u003c'))
(R/'BikeFlow.html').write_text(page,encoding='utf8')
