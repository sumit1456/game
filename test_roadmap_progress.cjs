// Run with node test_roadmap_progress.cjs. Simulate completed lines without a browser.
const assert=require('node:assert/strict'), vm=require('node:vm'), fs=require('node:fs')
class Element {
 constructor(tag,text=''){
  this.tag=tag;this.textContent=text;this.children=[];this.isConnected=true;this.style={};this.dataset={}
  this.classList={add(){},toggle(){},remove(){}}
 }
 get lastElementChild(){return this.children.at(-1)}
 replaceChildren(){this.children=[]}
 setAttribute(){}
 scrollIntoView(){}
 add(option){this.children.push(option)}
}
const calls=[]
const root=new Element('div'), saved=new Map(), loaded=[], timers=[]
const position=i=>({game:0,i,best:'e4',scores:[1,0]})
const topic=(title,...ids)=>({title,examples:ids.map(position)})
const report={roadmap:{modules:[topic('First',2,4),topic('Second',2,6)],sides:{},resting:[],repeated:[]}}
const ctx={
 $:()=>root,sourceName:()=>'',fmt:String,exampleLink(){},Option:Element,
 localStorage:{getItem:k=>saved.get(k),setItem:(k,v)=>saved.set(k,v)},
 put(parent,tag,text){const e=new Element(tag,text);parent.children.push(e);return e},
 paint(board){board.children=['e2','e4'].map(sq=>({dataset:{sq},setAttribute(){},closest(){return this},classList:{add(){}}}))},
 wait:()=>new Promise(resolve=>timers.push(resolve)),
 async api(_,args){
  const base={board:{},legal:['e2e4'],label:'e4',move:'e2e4',score:20,branch:'start',
   steps:[{move:'e2e4',board:{},legal:[],label:'e4',why:'test'}]}
  if(args.position){loaded.push(args.position[1]);return base}
  calls.push(args.move)
  if(args.move==='reply'||args.branch==='manual')return {...base,branch:'later',label:'c5'}
  if(args.branch==='later')return {...base,grade:'Good',result:'Draw by repetition',score:0}
  return {...base,grade:'Best',replyDue:true,blackTurn:true,branch:args.manual?'manual':'auto',score:50,steps:args.manual?base.steps:[]}
 }
}
vm.runInNewContext(fs.readFileSync(__dirname+'/roadmap.js','utf8'),ctx)
const open=()=>ctx.renderRoadmap(report,[{gameId:1}],'test')
const tick=()=>new Promise(resolve=>setImmediate(resolve))
const content=()=>root.children[1].children[1]
const area=()=>content().children[5]
const tools=()=>area().children[1].children
const control=name=>[...tools(),...tools()[6].children].find(b=>b.textContent===name)
const checkbox=()=>tools().at(-1).children[0]
function toggle(on){
 checkbox().checked=on
 return checkbox().onchange()
}
function solve(){
 const board=area().children[0].children[1]
 for(const i of [0,1])board.onclick({target:board.children[i]})
}
async function run(){
 open();await tick()
 assert.equal(checkbox().checked,true)
 await toggle(false)
 const training=area().children[0].children[1]
 const pointer={pointerId:1,button:0,target:training.children[0],clientX:12,clientY:120}
 training.setPointerCapture=()=>{}
 training.contains=cell=>training.children.includes(cell)
 training.querySelector=selector=>selector==='.sel b'?{style:{}}:null
 ctx.document={elementFromPoint:()=>training.children[1]}
 training.onpointerdown(pointer)
 training.onpointermove({...pointer,clientY:20})
 training.children[1].classList.contains=tag=>tag==='legal'
 training.onpointerup({...pointer,clientY:20})
 training.onclick({target:training.children[1],detail:1})
 await tick()
 assert.equal(tools()[2].textContent,'e4 · Best move')
 assert.equal(control('✓ Position complete').hidden,false)
 assert.equal(checkbox().checked,false)
 assert.match(tools()[1].textContent,/50/)
 assert.deepEqual(loaded,[2])
 assert.deepEqual(calls,['e2e4'])
 assert.equal(timers.length,0)
 control('Show line').onclick()
 assert.equal(tools()[0].textContent,'Stockfish line')
 control('Back to game').onclick()
 timers.shift()();await tick()
 assert.equal(tools()[0].textContent,'Black to move')
 solve();await tick()
 assert.equal(tools()[0].textContent,'White to move')
 control('Undo move').onclick()
 assert.equal(tools()[0].textContent,'Black to move')
 await toggle(true)
 solve();await tick()
 assert.equal(tools()[0].textContent,'Draw by repetition')
 assert.match(tools()[2].textContent,/Good/)
 assert.deepEqual(calls,['e2e4','e2e4','reply','e2e4'])
 assert.equal(timers.length,0)
 control('Next position →').onclick();await tick()
 control('Hint').onclick();solve();await tick()
 assert.equal(control('✓ Lesson complete').hidden,false)
 assert.equal(root.children[1].children[0].children[0].dataset.complete,'true')
 control('Next lesson →').onclick();await tick()
 assert.deepEqual(loaded,[2,4,6])
 assert.equal(content().children[1].textContent,'Second')
 open();await tick()
 assert.equal(loaded.at(-1),6)
 await toggle(false)
 solve();await tick()
 assert.equal(tools()[0].textContent,'Black to move')
 assert.equal(control('✓ Lesson complete').hidden,false)
 calls.length=0
 await toggle(true)
 assert.deepEqual(calls,['reply'])
 assert.equal(tools()[0].textContent,'White to move')
 solve();await tick()
 assert.deepEqual(calls,['reply','e2e4'])
 assert.equal(tools()[0].textContent,'Draw by repetition')
 assert.equal(checkbox().checked,true)
 control('Finish roadmap').onclick()
 assert.equal(content().children[0].textContent,'Roadmap complete!')
 open()
 assert.equal(content().children[0].textContent,'Roadmap complete!')
 const html=fs.readFileSync(__dirname+'/analyze.html','utf8')
 const coach=new Element('div')
 ctx.$=()=>coach
 ctx.reviewId='review'
 ctx.drills=[position(4)]
 ctx.drillVersion=0
 vm.runInNewContext(html.slice(html.indexOf('async function openDrill('),html.indexOf('async function reviewRecent(')),ctx)
 await ctx.openDrill(0)
 const b=coach.children[0].children[1]
 calls.length=0
 for(const i of [0,1])b.onclick({target:b.children[i]})
 await tick()
 assert.deepEqual(calls,['e2e4','reply'])
 assert.equal(timers.length,0)
 assert.equal(coach.children[1].children[0].textContent,'White to move')
 ctx.$=()=>root
 saved.clear()
 calls.length=0
 open();await tick()
 assert.equal(checkbox().checked,true)
 solve();await tick()
 assert.deepEqual(calls,['e2e4','reply'])
 assert.equal(tools()[0].textContent,'White to move')
 console.log('Manual roadmap and personal coach progression passed')
}
run().catch(e=>{console.error(e);process.exitCode=1})
