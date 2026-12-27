// Puzzle positions are independent of the game session and its move history.
const phaseMenu=$('puzzlePhase'),difficultyMenu=$('puzzleDifficulty'),sourceMenu=$('puzzleSource')
const puzzleControls=[phaseMenu,difficultyMenu,sourceMenu,$('puzzleHint'),$('puzzleWatch'),$('puzzleRetry'),$('puzzleNext')]
let puzzle=null,ply=0,hints=0,helped=false,mistakes=0,finished=false
const phaseName=()=>phaseMenu.options[phaseMenu.selectedIndex].textContent
const progressKey=phase=>'tempo.puzzle.solved.'+phase
const pendingIds=phase=>JSON.parse(localStorage.getItem(progressKey(phase))||'[]')
function puzzleStatus(title,message){
 $('puzzleTurn').textContent=title
 $('puzzleMessage').textContent=message
}
function lockPuzzle(value){
 busy=value
 for(const control of puzzleControls)control.disabled=value
 const pending=!!puzzle&&!finished&&ply%2===1
 $('puzzleReply').hidden=!pending
 $('puzzleReply').disabled=value||!pending
 $('puzzleHint').disabled=value||finished||!puzzle||pending
 $('puzzleWatch').disabled=$('puzzleRetry').disabled=value||!puzzle
}
async function puzzleRequest(payload){
 const res=await fetch('/play',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({...payload,page:practicePage})})
 if(!res.ok)throw Error('Puzzle unavailable')
 return res.json()
}
function renderPuzzle(){
 if(!state)return
 $('mySide').textContent=flipped()?'Black':'White'
 $('myIcon').classList.toggle('white',!flipped())
 $('oppIcon').classList.toggle('white',flipped())
 $('myIcon').textContent=flipped()?'♟':'♙'
 $('oppIcon').textContent=flipped()?'♘':'♞'
 $('opponent').textContent=phaseName()+' · '+(flipped()?'White':'Black')
 $('rating').textContent='Puzzle '+puzzle.rating
 $('puzzlePath').textContent=state.labels.join('  ·  ')
 paintPosition(state,state.last)
}
function place(frame,labels){
 selected='';manual=[]
 state={...frame,turn:frame.side,side:puzzle.states[0].side,result:finished,labels}
 renderPuzzle()
}
function resetPuzzle(){
 ply=0;hints=0;finished=false
 place(puzzle.states[0],[])
 const color=flipped()?'Black':'White'
 puzzleStatus(color+' to move','They played '+state.label+'. '+(state.check?'You’re in check. ':'')+'Find the best continuation.')
 lockPuzzle(false)
}
async function syncProgress(phase,solved){
 // Import existing browser progress and hold unsent IDs until SQLite confirms.
 const key=progressKey(phase)
 const pending=new Set(pendingIds(phase))
 if(solved){
  pending.add(solved)
  localStorage.setItem(key,JSON.stringify([...pending]))
 }
 const ids=[...pending]
 try{
  let count
  for(let i=0;i<Math.max(1,ids.length);i+=500){
   const data=await puzzleRequest({op:'puzzleProgress',phase,ids:ids.slice(i,i+500)})
   if(!Number.isInteger(data.count))throw Error('Missing puzzle count')
   count=data.count
  }
  const remaining=pendingIds(phase).filter(id=>!pending.has(id))
  if(remaining.length)localStorage.setItem(key,JSON.stringify(remaining))
  else localStorage.removeItem(key)
  if(phase===phaseMenu.value)$('puzzleProgress').textContent=phaseName()+' · '+count+' unique puzzles solved without hints or retries'
 }catch{
  if(phase===phaseMenu.value)$('puzzleProgress').textContent='Progress unavailable. Local results will sync when Tempo reconnects.'
 }
}
async function importProgress(){
 for(const phase of ['opening','middlegame','endgame']){
  if(phase!==phaseMenu.value&&localStorage.getItem(progressKey(phase)))await syncProgress(phase)
 }
}
async function newPuzzle(){
 if(busy||drag)return
 lockPuzzle(true)
 $('puzzleDifficultyLabel').hidden=sourceMenu.value==='offline'
 for(const menu of [phaseMenu,sourceMenu,difficultyMenu])localStorage.setItem('tempo.'+menu.id,menu.value)
 $('keepPuzzle').hidden=true
 puzzle=null;state=null;finished=false
 board.replaceChildren();$('arrows').replaceChildren()
 $('puzzleNotice').textContent=$('puzzleInfo').textContent=$('puzzlePath').textContent=''
 $('rating').textContent=$('mySide').textContent=''
 $('opponent').textContent=phaseName()
 puzzleStatus('Loading '+phaseName().toLowerCase()+' puzzle…','')
 await syncProgress(phaseMenu.value)
 try{
  puzzle=await puzzleRequest({op:'puzzle',phase:phaseMenu.value,difficulty:difficultyMenu.value,source:sourceMenu.value})
  $('keepPuzzle').hidden=puzzle.source!=='online'
  $('keepPuzzle').disabled=!!puzzle.saved
  $('keepPuzzle').textContent=puzzle.saved?'✓ Saved in Study':'Save puzzle to Study'
  mistakes=0;helped=false
  $('puzzleInfo').textContent='Lichess #'+puzzle.id+' · '+(puzzle.source==='online'?'Live':'Offline pack')
  $('puzzleNotice').textContent=puzzle.notice||(puzzle.source==='online'&&!puzzle.saved?'Only kept while this page is open.':'')
  resetPuzzle()
 }catch{
  puzzle=null
  puzzleStatus('Could not load puzzle','Choose Offline or try Next puzzle again.')
 }finally{lockPuzzle(false)}
}
$('keepPuzzle').onclick=async()=>{
 const here=puzzle
 if(!here||here.source!=='online'||busy)return
 $('keepPuzzle').disabled=true
 try{
  const data=await puzzleRequest({op:'study',task:'savePuzzle',id:here.id})
  if(!data.saved)throw Error(data.error||'Save failed')
  here.saved=true
  if(here===puzzle){
   $('keepPuzzle').textContent='✓ Saved in Study'
   $('puzzleNotice').textContent='Open Saved puzzles in Study to replay.'
  }
 }catch(e){
  if(here===puzzle){$('keepPuzzle').disabled=false;$('puzzleNotice').textContent=e.message}
 }
}
async function advancePuzzle(frame,skip=false){
 ply++;hints=0
 place(frame,[...state.labels,frame.label])
 if(!skip)await animateMove(frame.last,.8)
}
async function markSolved(){
 finished=true;state.result=true
 const tags=puzzle.themes.map(x=>x.replace(/([A-Z])/g,' $1').toLowerCase()).filter(t=>t!==puzzle.phase)
 puzzleStatus(helped||mistakes?'Completed with practice':'Solved!',tags.join(' · ')+' — '+state.why)
 if(!helped&&!mistakes&&(puzzle.source!=='online'||puzzle.saved))await syncProgress(phaseMenu.value,puzzle.id)
}
async function puzzleMove(move,dropped){
 if(busy||finished||!puzzle)return
 lockPuzzle(true)
 selected='';manual=[];state.hint=null
 try{
  let expected=puzzle.states[ply+1]
  if(move!==expected.last){
   renderPuzzle()
   const {mate}=await puzzleRequest({op:'puzzleAlternative',id:puzzle.id,index:ply,move})
   if(!mate){
    mistakes++
    puzzleStatus('Try again','That move is outside the solution. Look for checks, captures and threats.')
    return
   }
   expected=mate
  }
  await advancePuzzle(expected,dropped)
  if(ply===puzzle.states.length-1||!expected.legal.length)return await markSolved()
  puzzleStatus('Correct','Click Play reply when you’re ready.')
 }catch{
  puzzleStatus('Could not check that move','Retry or load a new puzzle.')
 }finally{lockPuzzle(false)}
}
$('puzzleReply').onclick=async()=>{
 if(busy||drag||finished||!puzzle||ply%2!==1)return
 lockPuzzle(true)
 try{
  await advancePuzzle(puzzle.states[ply+1])
  if(ply===puzzle.states.length-1)return await markSolved()
  puzzleStatus('Your move','They played '+state.label+'. Find the follow-up.')
 }finally{lockPuzzle(false)}
}
$('puzzleHint').onclick=()=>{
 if(busy||drag||finished)return
 helped=true
 const next=puzzle.states[ply+1]
 if(++hints===1){
  selected=next.last.slice(0,2)
  puzzleStatus('Hint','Look at the '+pieces[state.board[selected].toLowerCase()]+' on '+selected+'. Press Hint again for the arrow.')
 }else{
  state.hint=next.last
  puzzleStatus('Hint',next.label+' · '+next.why)
 }
 renderPuzzle()
}
$('puzzleWatch').onclick=async()=>{
 if(busy||drag||!puzzle)return
 helped=true
 const original=state,start=ply
 lockPuzzle(true)
 try{
  ply=0
  place(puzzle.states[0],[])
  for(const [i,frame] of puzzle.states.slice(1).entries()){
   state.hint=frame.last
   drawArrows()
   puzzleStatus((i%2?'Reply':'Solution')+' · '+frame.label,frame.why)
   await sleep(720)
   await advancePuzzle(frame)
   await sleep(760)
  }
 }finally{
  ply=start;state=original;renderPuzzle()
  puzzleStatus(finished?'Solution reviewed':'Back to your position',finished?'Retry the puzzle or choose Next puzzle.':'Play the continuation yourself.')
  lockPuzzle(false)
 }
}
$('puzzleRetry').onclick=()=>{if(!busy&&!drag&&puzzle){helped=true;resetPuzzle()}}
$('puzzleNext').onclick=newPuzzle
for(const menu of [phaseMenu,sourceMenu,difficultyMenu]){
 const saved=localStorage.getItem('tempo.'+menu.id)
 if(saved&&Array.from(menu.options).some(option=>option.value===saved))menu.value=saved
 menu.onchange=newPuzzle
}
newPuzzle()
importProgress()
