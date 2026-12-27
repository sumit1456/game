// Check square and piece identity through normal moves, redraws and flips.
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict')
const html=fs.readFileSync(__dirname+'/analyze.html','utf8')
class Node {
 constructor(){
  this.dataset={};this.style={};this.classList={toggle(){},remove(){}}
  this.children=[]
 }
 append(...items){for(const el of items){this.children.push(el);el.parentElement=this}}
 replaceChildren(...items){this.children=items}
 remove(){this.parentElement.children=[];this.parentElement=null}
 querySelector(sel){
  if(sel==='b')return this.children[0]
  const cell=this.children.find(c=>c.dataset.sq===sel.split('"')[1])
  return sel.endsWith(' b')?cell.children[0]:cell
 }
 animate(){return {}}
}
const ctx={document:{createElement:()=>new Node()},flip:false}
vm.runInNewContext(html.slice(html.indexOf('function point('),html.indexOf('function currentBoard(')),ctx)
const board=new Node()
const start=Object.fromEntries(Array.from({length:64},(_,i)=>['abcdefgh'[i%8]+(8-Math.floor(i/8)),'.']))
Object.assign(start,{e2:'P',e1:'K',e8:'k',h1:'R'})
ctx.paint(board,start,null,false)
const cells=board.children.slice()
const king=board.querySelector('[data-sq="e1"] b')
const after={...start,e2:'.',e4:'P'}
const move={move:'e2e4',label:'e4'}
ctx.paint(board,after,move,true)
const pawn=board.querySelector('[data-sq="e4"] b')
ctx.paint(board,after,move,false)
assert.equal(board.querySelector('[data-sq="e4"] b'),pawn)
assert.equal(board.querySelector('[data-sq="e1"] b'),king)
assert.equal(board.querySelector('[data-sq="e2"] b'),undefined)
assert(cells.every((c,i)=>c===board.children[i]))
ctx.paint(board,start,null,false,true)
assert.equal(board.children[0].dataset.sq,'h1')
assert.equal(board.children.length,64)
console.log('Replay preserves all 64 squares and unaffected pieces')
const scores=new Node()
const fields={scores}
const statsContext={document:ctx.document,$:id=>fields[id]??=new Node(),players:['You','Stockfish'],
 rows:[{i:0,accuracy:90,grade:'Good'}],errors:['Blunder'],total:3,graph(){},list(){},
 index:0,game:{moves:[{label:'e4'}]},num:String,tone:String,lead:String,fmt:String}
vm.runInNewContext(html.slice(html.indexOf('function stats()'),html.indexOf('function graph()'))+
 html.slice(html.indexOf('function summary()'),html.indexOf('function meter()')),statsContext)
statsContext.stats()
assert.equal(scores.children[0].children[1].textContent,'90.0%')
assert.equal(scores.children[1].children[1].textContent,'—')
statsContext.rows.push({i:1,accuracy:75,grade:'Good'},{i:2,accuracy:20,grade:'Blunder'})
statsContext.stats()
assert.equal(scores.children[0].children[1].textContent,'55.0%')
assert.equal(scores.children[1].children[1].textContent,'75.0%')
statsContext.summary()
assert.equal(fields.moveAccuracy.textContent,'Move accuracy · 90.0%')
assert(html.indexOf('id="scores"')<html.indexOf('id="gameHeading"'))
console.log('White, Black and individual move accuracy passed')
