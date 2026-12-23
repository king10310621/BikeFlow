process.chdir(__dirname);const fs=require('fs'), vm=require('vm'),assert=require('node:assert/strict')
const html=fs.readFileSync('BikeFlow.html','utf8')
const js=html.split('<script>')[1].split('</script>')[0], els={}
const canvas=new Proxy({}, {get(t,k){return t[k]??(()=>{})}})
const ctx={window:{devicePixelRatio:1,scrollTo:()=>{}},document:{getElementById:id=>els[id]??=( {id,focus(){ctx.document.activeElement=this},style:{},getContext:()=>canvas,clientWidth:800,clientHeight:550})}}
vm.createContext(ctx)
vm.runInContext(js,ctx)
for(let i of [0,1,2,3,4,5,6,7,8,0,7]){
 vm.runInContext('gotoTab('+i+')',ctx)
 assert(els.title.textContent.length>0)
 assert(!/NaN|undefined|Infinity/.test(els.cards.innerHTML))
}
vm.runInContext('tourGo(7)',ctx)
let n=0
const data=JSON.parse(fs.readFileSync('emr/summary.json'))
for(let x of [4,20,42])for(let base of ['local2','local8','local14','local24','limited'])for(let m of ['median','mean']){
 vm.runInContext("baseline='"+base+"';scaleN="+x+";metric='"+m+"';render()",ctx)
 const expected=(data[x][base][m]/data[x].emr[m]).toFixed(2)+'×'
 assert(els.cards.innerHTML.includes(expected))
 assert(els.explanation.textContent.includes(expected))
 assert(els.explanation.textContent.includes(data[x][base][m]>data[x].emr[m]?'云端并行组更快':base==='limited'?'云端受限组更快':'线程更快'))
 assert(els.side.innerHTML.includes(data[x].sha256))
 for(let s of data[x].emr.sec)assert(els.perf.innerHTML.includes(s.toFixed(4)))
 assert(!els.perf.hidden&&els.map.hidden)
 n++
}
console.log('PASS: nine tabs and '+n+' benchmark views with guidance')

const run=q=>vm.runInContext(q,ctx)
const impact=JSON.parse(fs.readFileSync('results/impact.json'))
run('tourGo(5);peakRoute(1444)')
assert(els.side.innerHTML.includes('本峰共 2 条线路，净调入 5 辆'))
assert(els.side.innerHTML.includes('3 辆 · 590 m')&&els.side.innerHTML.includes('2 辆 · 400 m'))
run('focusRoute(edges.findIndex(e=>e[1]===1444 && e[2]===2))')
assert.equal(run('edges[route][3]'),400)
run('backToPeak()')
assert.equal(run('routeStation'),-1)
for(const i of [5,6]){
 run('tourGo('+i+')')
 for(const j of [32,0,41]){
  run('choosePeak('+j+');peakRoute('+impact[200].peaks[j].stations[0][0]+')')
  assert.equal(run('guideStep'),i)
  assert(els.side.innerHTML.includes('当前线路'))
  assert(els.explanation.textContent.includes('模拟调运'))
  run('backToPeak()')
  assert.equal(run('selectedPeak'),j)
  assert.equal(run('guideStep'),i)
  assert.equal(run('tab'),8)
  assert.equal(run('against'),i===5?'none':'history')
 }
}
const press=(key,tagName='BUTTON',repeat=false)=>ctx.window.onkeydown({target:{tagName},key,repeat,preventDefault(){}})
run('tourGo(0)')
press('ArrowLeft');press('ArrowRight','SELECT');press('ArrowRight','INPUT');press('ArrowRight','BUTTON',true)
assert.equal(run('guideStep'),0)
for(let j=1;j<=7;j++){press('ArrowRight');assert.equal(run('guideStep'),j)}
press('ArrowLeft');assert.equal(run('guideStep'),6)
press('Escape');assert(els.tour.hidden)
run('tourGo(7)');press('ArrowRight');assert(els.tour.hidden)
console.log('PASS: keyboard, finish and guided route round trips')
for(let i=0;i<8;i++){
 run('tourGo('+i+')')
 assert.equal(run('guideStep'),i)
 assert(els.tour.innerHTML.includes((i+1)+' / 8'))
 if(i<2)assert.equal(run('rows[pick].f'),i?-16625:14156)
 if(i===5)assert(els.side.innerHTML.includes('-138'))
 if(i===6)assert(els.cards.innerHTML.includes('37 / 42'))
}
run('tourGo(-1);gotoTab(8)')
let views=0
for(const [b,d] of Object.entries(impact)){
 for(const [k,x] of Object.entries(d.pairs)){
  run('budget='+b+';against="'+k+'"')
  for(let j=0;j<42;j++){
    run('choosePeak('+j+')')
    assert(!/NaN|undefined|Infinity/.test(els.side.innerHTML+els.perf.innerHTML))
    assert.equal((els.perf.innerHTML.match(/aria-pressed=/g)||[]).length,42)
    assert(els.cards.innerHTML.includes(x.wins+' / 42'))
    assert(els.side.innerHTML.includes(d.peaks[j].hurt+' 站'))
    assert(els.side.innerHTML.includes('相对'+run('opponents.find(x=>x[0]===against)[1]')))
    views++
  }
 }
 for(let j=0;j<42;j++){
   const [id,,net]=d.peaks[j].stations[0]
   run('choosePeak('+j+');peakRoute('+id+')')
   assert.equal(run('tab'),3);assert.equal(run('date*2+(band==="PM"?1:0)'),j)
   assert(run('edges[route].slice(0,2).includes('+id+')'))
   assert(els.side.innerHTML.includes('净调'+(net>=0?'入':'出')+' '+Math.abs(net)+' 辆'))
   run('gotoTab(8)')
 }
}
console.log('PASS: '+views+' calendar comparisons, 126 map jumps, 8 tour steps')

