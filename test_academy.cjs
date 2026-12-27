// Use real Stockfish lesson frames with a small DOM stand-in for browser actions.
const assert=require('node:assert/strict'), fs=require('node:fs'), vm=require('node:vm')
const {execFileSync}=require('node:child_process')
const data=JSON.parse(execFileSync('python3',['-c',`
import tempo,academy,json,calculation
e=tempo.Engine()
try:
 print(json.dumps(dict(catalog=dict(academy.catalog([]),themes=calculation.THEMES,topics={k:v[0] for k,v in calculation.LOCAL.items()}),sets={k:academy.Practice(e,k).data for k in academy.LESSONS})))
finally:e.close()
`],{cwd:__dirname,maxBuffer:4000000}))
const html=fs.readFileSync(__dirname+'/board.html','utf8')
class Element{
 constructor(){this.children=[];this.classList={toggle(){}};this.value=''}
 append(...items){this.children.push(...items)}
 replaceChildren(...items){this.children=items}
}
const elements=new Map([...html.matchAll(/id="([^"]+)"/g)].map(m=>[m[1],new Element()]))
const $=id=>{assert(elements.has(id),id);return elements.get(id)}
const saved=new Map()
const ctx={$,practicePage:'test',URLSearchParams,location:{hash:'',search:''},document:{body:new Element(),createElement:()=>new Element()},
 localStorage:{getItem:k=>saved.get(k),setItem:(k,v)=>saved.set(k,v)},manual:[],busy:false,state:null,selected:'',
 fetch:async(_,opts)=>{const d=JSON.parse(opts.body);return {ok:true,json:async()=>d.task==='curriculum'?data.catalog:data.sets[d.key]}},
 paintPosition(){},drawArrows(){},notify(...args){throw Error(args.join(' '))}}
vm.runInNewContext(fs.readFileSync(__dirname+'/study.js','utf8'),ctx)
const tick=()=>new Promise(resolve=>setImmediate(resolve))
async function run(){
 await tick()
 assert.equal(ctx.state.turn,'w')
 for(const [query,key] of [['pawn pushes','advancedPawn'],['piece sacrifices','invasion'],['pawn sacrifice','open-b'],
   ['down material','central-bishop'],['Carlsen','rip-shield'],['zugzwang','zugzwang'],['forks','fork'],
   ['Sicilian','sicilian'],['Ruy Lopez','ruy'],['mate in 2','mateIn2'],['forced moves','forced']]){
  const entries=Array.from(ctx.studyMatches(query,data.catalog).values()).flat()
  assert(entries.some(item=>item.key===key),query)
 }
 assert.equal(ctx.studyMatches('notachessword',data.catalog).size,0)
 $('studyQuery').value='pawn sacrifice'
 $('studyQuery').oninput()
 const game=$('topicResults').children.find(b=>b.textContent==='Pawn sacrifice for an open file')
 await game.onclick()
 assert.equal($('studyQuery').value,'')
 $('academyReveal').onclick()
 assert.match($('balance').textContent,/down 1.*Stockfish/)
 await ctx.openLesson('candidates')
 const first=data.sets.candidates.frames
 ctx.studyGuess(first[1].last)
 assert.equal(ctx.state.turn,'b')
 ctx.studyGuess(first[2].last)
 ctx.studyGuess(first[3].last)
 assert.equal(saved.get('tempo.academy.candidates'),'yes')
 assert.equal($('academyNext').hidden,false)
 $('academyNext').onclick();await tick()
 assert.equal(ctx.state.turn,'b')
 $('academyReveal').onclick()
 assert.equal(saved.has('tempo.academy.forced'),false)
 $('academyRetry').onclick()
 $('mentalLine').value='Qa1+ Nb1 Bxb2#'
 $('checkLine').onclick()
 assert.equal(saved.get('tempo.academy.forced'),'yes')
 $('lineBack').onclick()
 assert.equal(ctx.state.turn,'b')
 $('assessment').onclick();await tick()
 for(let i=0;i<5;i++){
  assert.equal($('academyHint').hidden,true)
  const frames=vm.runInNewContext('course.frames',ctx)
  $('mentalLine').value=frames.slice(1).map(x=>x.last).join(' ')
  $('checkLine').onclick()
  $('academyNext').onclick();await tick()
 }
 assert.equal(saved.get('tempo.calculationResult'),'5')
 assert.equal($('academyHint').hidden,false)
 assert.match(html,/id="lessonReply" checked/)
 const original=ctx.fetch
 await ctx.openLesson('italian')
 const line=data.sets.italian.frames
 $('lessonReply').checked=true
 await ctx.studyGuess(line[1].last)
 assert.equal(ctx.state.last,line[2].last)
 $('variationUndo').onclick()
 assert.equal($('lessonReply').checked,false)
 assert.equal(ctx.state.turn,'b')
 const alt=ctx.state.legal.find(m=>m!==line[2].last)
 const requests=[]
 ctx.sleep=async()=>{}
 ctx.fetch=async(_,opts)=>{
  const d=JSON.parse(opts.body)
  requests.push(d)
  return {ok:true,json:async()=>({game:'variant',line:['move'],played:line[1],final:d.undo?line[1]:line[2],replied:d.auto})}
 }
 await ctx.studyGuess(alt)
 assert.equal(requests[0].move,alt)
 assert.equal(requests[0].auto,false)
 assert.equal(requests[0].offset,1)
 assert.equal(ctx.state.vsEngine,false)
 await $('variationUndo').onclick()
 assert.equal(ctx.state.turn,'b')
 $('lessonReply').checked=true
 await $('lessonReply').onchange()
 assert.equal(requests[2].resume,true)
 assert.equal(requests[2].auto,true)
 assert.equal(ctx.state.turn,'w')
 await $('variationBack').onclick()
 assert.equal(ctx.state.turn,'w')
 assert.equal(ctx.state.last,line[2].last)
 ctx.fetch=original
 const drill=data.sets.candidates
 ctx.fetch=async(_,opts)=>{
  const request=JSON.parse(opts.body)
  assert.equal(request.task,'calculation')
  return {ok:true,json:async()=>({...drill,credit:'Example game',choices:[{score:'+1.2',line:'Qxe5+'}],
   lesson:{title:'Calculate',key:'drill',group:'Calculation',theory:'Predict',goal:'Solve',takeaway:'Compare'}})}
 }
 $('drillSource').value='stockfish'
 $('drillTheme').options=[{}]
 $('drillTheme').value='calculate'
 $('drillDepth').value='auto'
 await $('calculationTab').onclick()
 assert.equal($('calculationPanel').hidden,false)
 assert.equal($('candidateCard').hidden,true)
 for(let i=0;i<3;i++){
  $('mentalLine').value=first.slice(1).map(x=>x.label).join(' ')
  $('checkLine').onclick()
  assert.equal($('candidateCard').hidden,false)
  await $('academyNext').onclick()
 }
 const stats=()=>JSON.parse(saved.get('tempo.calc.stockfish.calculate'))
 assert.equal(stats().level,5)
 $('academyReveal').onclick()
 $('academyRetry').onclick()
 $('mentalLine').value=first.slice(1).map(x=>x.label).join(' ')
 $('checkLine').onclick()
 assert.deepEqual(stats(),{attempts:4,correct:3,streak:0,level:3})
 assert.equal(saved.has('tempo.academy.drill'),false)
 console.log('Academy board input, forecast, review, test and progress passed')
}
run().catch(e=>{console.error(e);process.exitCode=1})
