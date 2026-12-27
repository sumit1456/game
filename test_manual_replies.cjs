// Exercise the actual click handlers with stubbed boards, timers and API responses.
const fs=require('node:fs'), vm=require('node:vm'), assert=require('node:assert/strict')
const read=file=>fs.readFileSync(__dirname+'/'+file,'utf8')
const elements={}
const $=id=>elements[id]??={classList:{toggle(){}},replaceChildren(){},append(){},options:[{textContent:'Opening'}],selectedIndex:0}
const board=read('board.html')
function snippet(source,start,end){
 const i=source.indexOf(start),j=source.indexOf(end,i)
 assert(i>=0&&j>i)
 return source.slice(i,j)
}
async function test(){
 const sent=[],scheduled=[]
 const main={$,localStorage:{getItem:()=>'off'},state:{},otherTurn:()=>true,waitingForOpponent:()=>true,chat:()=>false,setTimeout:f=>scheduled.push(f),send:op=>sent.push(op)}
 vm.runInNewContext(snippet(board,'function scheduleOpponent()', 'async function send('),main)
 main.scheduleOpponent()
 assert.equal(scheduled.length,0)
 $('manualReply').onclick()
 assert.deepEqual(sent,['reply'])
 $('autoReply').checked=true
 main.scheduleOpponent()
 assert.equal(scheduled.length,1)
 const boardCtx={$,state:{side:'w',moves:['e2e4']},studyMode:false,puzzleMode:false}
 vm.runInNewContext(snippet(board,'const flipped=', 'const pieces=')+';this.pickable=mine;this.locked=waitingForOpponent;const chat=()=>false',boardCtx)
 assert(boardCtx.locked())
 $('autoReply').checked=false
 assert(!boardCtx.locked()&&boardCtx.pickable('p')&&!boardCtx.pickable('P'))
 boardCtx.state.moves.push('c7c5')
 assert(!boardCtx.locked()&&boardCtx.pickable('P')&&!boardCtx.pickable('p'))
 const frames=[]
 const puzzle={$,state:null,busy:false,drag:null,flipped:()=>false,paintPosition:s=>frames.push(s.last),animateMove:async()=>{}}
 vm.runInNewContext(read('puzzles.js').split('for(const menu of [phaseMenu,sourceMenu,difficultyMenu]){')[0]+
  "\npuzzle={states:['start','e2e4','e7e5','g1f3'].map((last,i)=>({last,side:i%2?'b':'w',legal:['x']}))};resetPuzzle()",puzzle)
 await puzzle.puzzleMove('e2e4',true)
 assert.deepEqual(frames,['start','e2e4'])
 assert.equal($('puzzleReply').hidden,false)
 await $('puzzleReply').onclick()
 assert.deepEqual(frames,['start','e2e4','e7e5'])
 assert.equal($('puzzleReply').hidden,true)
 const study=read('study.js'),lines=[{move:'e2e4',board:{},label:'e4'}],draws=[]
 const studyContext={$,studyLimit:()=>1,archiveName:()=>'',collection:{games:[{}]},studyText(){},
  studyPost:async()=>({side:'w',players:['one','two'],moves:[],recent:[],i:0,actual:lines,best:lines,attempt:lines}),
  waitingForOpponent:()=>false,document:{createElement:()=>({append(){}})},paintPosition:(_,move)=>draws.push(move)}
 vm.runInNewContext(snippet(study,'function renderStudy()', 'let directory=')+snippet(study,'async function showStudy(', 'async function studyReplay('),studyContext)
 await studyContext.showStudy(0,0,true,'e2e4',true)
 assert.deepEqual(draws,['e2e4'])
 console.log('Manual board, puzzle and study checks passed')
}
test().catch(e=>{console.error(e);process.exitCode=1})
