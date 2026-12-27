// Drive the guided controls with a real completed Stockfish report.
const vm=require('node:vm'),assert=require('node:assert/strict'),fs=require('node:fs')
const fixture=JSON.parse(require('node:child_process').execFileSync('python3',['-c',
 'from test_game_review import review_data;import json; print(json.dumps(review_data()))'],{cwd:__dirname}))
class El{
 constructor(tag='',text=''){
  this.tag=tag;this.textContent=text;this.children=[];this.style={};this.dataset={}
  this.classList={toggle(){},add(){},remove(){}}
 }
 append(...els){this.children.push(...els)}
 replaceChildren(...els){this.children=els}
 setAttribute(){}
 cloneNode(){const n=new El();n.append(new El());return n}
 set id(id){elements[id]=this}
 get lastElementChild(){return this.children.at(-1)}
}
const read=f=>fs.readFileSync(__dirname+'/'+f,'utf8')
const html=read('analyze.html')
const elements=Object.fromEntries([...html.matchAll(/id="([^"]+)"/g)].map(m=>[m[1],new El()]))
const $=name=>{assert(elements[name],name);return elements[name]}
function put(parent,tag,text){const el=new El(tag,text);parent.append(el);return el}
function find(el,text){
 if(el.textContent===text)return el
 for(const child of el.children){const item=find(child,text);if(item)return item}
}
const ctx={$,put,document:{addEventListener(){}},Option:El,game:fixture.game,total:7,players:['White','Black'],
 id:'single',index:0,cache:new Map(),flip:false,fmt:String,percent:String,tone:String,num:String,arrow:()=>'',pause(){},pauseLine(){},
 select(i){ctx.index=i},paint(board,position){board.position=position},
 async api(op,data){
  assert.equal(data.id,'single')
  if(op==='detail')return fixture.detail
  assert.equal(op,'gameReview')
  return data.retry==null?fixture.report:fixture.puzzle
 }}
vm.runInNewContext(read('roadmap.js')+'\n'+read('game-review.js')+'\nconst guided=createGameReview();guided.ready()',ctx)
async function test(){
 await $('guidedMode').onclick()
 assert.equal($('guidedReview').hidden,false)
 assert(find($('grStats'),'Blunder'))
 $('grMoves').value='5';$('grMoves').onchange()
 assert.equal($('grBoard').position,fixture.game.moves[5].board)
 await find($('grCoach'),'Show mate').onclick()
 assert(find($('grCoach'),'6 Qxf7#'))
 await find($('grCoach'),'Retry move').onclick()
 assert.equal($('grRetry').hidden,false)
 assert.equal($('grStage').hidden,true)
 find($('grRetry'),'Return to review').onclick()
 assert.equal($('grStage').hidden,false)
 find($('grCoach'),'Next key →').onclick()
 $('deepMode').onclick()
 assert.equal(ctx.index,6)
 assert.equal($('guidedReview').hidden,true)
 console.log('Mode switching, guided navigation, mate preview and retry controls passed')
}
test().catch(e=>{console.error(e);process.exitCode=1})
