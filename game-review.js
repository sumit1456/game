// Guided view of the current analysis. The detailed replay owns the scan and its cache.
function createGameReview(){
 const root=$('guidedReview'), stage=$('grStage'), coach=$('grCoach'), stats=$('grStats')
 const retryArea=$('grRetry'), picker=$('grMoves'), board=$('grBoard')
 let report=null, active=false, current=-1, version=0, reversed=false, complete=false
 const solved=new Set()
 function button(parent,text,action,style=''){
  const b=put(parent,'button',text,style)
  b.onclick=action
  return b
 }
 function mode(on){
  active=on
  $('review').classList.toggle('guided',on)
  for(const [key,pressed] of [['deepMode',!on],['guidedMode',on]]){
   $(key).classList.toggle('active',pressed)
   $(key).setAttribute('aria-pressed',pressed)
  }
  root.hidden=!on||!report
 }
 function reset(){
  version++
  report=null;current=-1;complete=false
  solved.clear()
  mode(false)
  $('modeStatus').textContent=''
  $('guidedMode').disabled=false
 }
 function ready(openGuided=false){
  complete=true
  if(active||openGuided)return open()
 }
 function deep(){
  version++
  mode(false)
  $('modeStatus').textContent=''
  if(current>=0&&index!==current)select(current,false)
 }
 async function open(){
  const fromDeep=!active
  pause();pauseLine()
  mode(true)
  if(!complete){
   $('modeStatus').textContent='Game Review will open when the scan finishes.'
   return
  }
  if(report){show(fromDeep&&index>=0?index:current);return}
  const ticket=++version
  $('modeStatus').textContent='Checking key moves with Stockfish…'
  try{
   const result=await api('gameReview',{id})
   if(ticket!==version||!active)return
   report=result
   reversed=flip
   mode(true)
   $('modeStatus').textContent=''
   picker.replaceChildren(...report.moves.map(m=>new Option(num(m.i)+' '+m.played+' · '+m.category,m.i)))
   drawStats()
   show(index>0?index:report.keys[0])
  }catch(error){
   if(ticket!==version)return
   mode(false)
   report=null
   $('modeStatus').textContent=error.message
  }
 }
 function drawStats(){
  stats.replaceChildren()
  put(stats,'h3','Game overview')
  const chart=$('chart').cloneNode(true)
  chart.id='grGraph'
  chart.setAttribute('aria-label','Advantage by move. White above, Black below.')
  chart.onclick=e=>{
   const r=chart.getBoundingClientRect()
   show(Math.round((e.clientX-r.left)*total/r.width)-1)
  }
  stats.append(chart)
  const table=put(stats,'table','')
  const head=put(put(table,'thead',''),'tr','')
  for(const text of ['Moves','White','Black'])put(head,'th',text)
  const body=put(table,'tbody','')
  function pair(label,value){
   const row=put(body,'tr','')
   put(row,'td',label)
   for(const side of report.sides){
    const v=value(side)
    put(row,'td',String(v),v===0?'minor':'')
   }
  }
  for(const grade of report.grades)pair(grade,s=>s.counts[grade]||0)
  for(const phase of ['Opening','Middlegame','Endgame'])pair(phase,s=>percent(s.phases[phase]))
  pair('Tempo rating',s=>s.rating??'—')
  const details=put(stats,'details','')
  put(details,'summary','How Tempo scores this game')
  put(details,'p','Phase scores show average accuracy. A dash means no moves or too few decisions. The Tempo rating is a local 0–3000 performance scale, not an Elo prediction. It uses 3000 × (accuracy / 100)³, rounded to 50, with at least eight non-book, non-forced decisions per side.')
  put(details,'p','Brilliant marks a top move offering material with compensation. Great and Tricky flag narrow choices for the player or opponent. They require a 15-point gap in estimated winning chances between the top two candidates. Miss marks a missed mate or lost clear advantage. Each move gets one label.')
  put(details,'p',report.engine+' · Results can change with search depth.')
 }
 function moment(direction){
  return direction>0?report.keys.find(i=>i>current):report.keys.slice().reverse().find(i=>i<current)
 }
 function link(parent,key,text){
  if(key)put(parent,'a',text).href='/study?lesson='+encodeURIComponent(key)
 }
 function drawPosition(position,last,arrowMove,animate=false){
  paint(board,position,last,animate,reversed)
  $('grArrow').innerHTML=arrowMove?arrow(arrowMove,'#168766',reversed):''
 }
 function show(i){
  if(!report||!active)return
  version++
  const previous=current
  current=Math.max(0,Math.min(i,total-1))
  const m=report.moves[current], move=game.moves[current]
  stage.hidden=coach.hidden=false
  retryArea.hidden=true
  retryArea.replaceChildren()
  picker.value=String(current)
  $('grBack').disabled=current===0
  $('grNext').disabled=current===total-1
  $('grPosition').textContent=num(current)+' '+move.label+' · '+players[current%2]
  drawPosition(move.board,move,null,previous>=0&&previous+1===current)
  $('grGraph').lastElementChild.setAttribute('d','M'+((current+1)*400/total)+' 0v82')
  coach.replaceChildren()
  put(coach,'h3','Game summary · '+report.result)
  put(coach,'p',report.summary)
  const keys=put(coach,'div','','row grMoments')
  for(const j of report.keys){
   const chip=button(keys,(solved.has(j)?'✓ ':'')+num(j)+' '+game.moves[j].label,()=>show(j),j===current?'active':'')
   chip.title=report.moves[j].category
   if(j===current)keys.scrollTop=chip.offsetTop-keys.offsetTop
  }
  const nav=put(coach,'div','','row grNav')
  button(nav,'Previous key',()=>show(moment(-1))).disabled=moment(-1)==null
  button(nav,'Next key →',()=>show(moment(1)),'primary').disabled=moment(1)==null
  const heading=put(coach,'div','','row')
  put(heading,'h2',num(current)+' '+m.played)
  put(heading,'span',m.category,'grGrade '+(m.error?tone(m.grade):'good'))
  put(coach,'small',m.phase+' · White evaluation '+fmt(m.before)+' → '+fmt(m.after)+' · '+m.accuracy.toFixed(1)+'% accuracy')
  put(coach,'p',m.coach,'grText')
  const actions=put(coach,'div','','row')
  if(!m.forced)button(actions,solved.has(current)?'✓ Retry again':'Retry move',retry,'primary')
  button(actions,m.error?'Show best move':'Show idea',()=>line(false))
  if(m.reply)button(actions,m.allowed.includes('Mate')?'Show mate':m.allowed.includes('Fork')?'Show fork':m.theme==='Material loss'?'Show loss':'Show reply',()=>line(true))
  button(actions,'Deep analysis ↗',deep)
  const explanation=put(coach,'div','')
  async function line(response){
   const ticket=++version,ply=current
   explanation.textContent='Loading the continuation…'
   try{
    const d=cache.get(ply)||await api('detail',{id,index:ply,previewOnly:true})
    if(ticket!==version)return
    cache.set(ply,d)
    const moves=response?d.response.slice(1):d.best
    explanation.replaceChildren()
    if(!moves.length){explanation.textContent='The game ends here.';return}
    put(explanation,'strong',response?'Reply to '+move.label:'Stockfish continuation')
    const controls=put(explanation,'div','','grMoves')
    const why=put(explanation,'p','')
    function preview(n){
     const p=moves[n],next=moves[n+1]
     drawPosition(p?.board||(response?move.board:d.board),p,next?.move)
     $('grPosition').textContent=n<0?(response?'After ':'Before ')+move.label:'Variation · '+p.label
     why.textContent=p?.why||'Follow the arrow or select a move below.'
     Array.from(controls.children).forEach((b,j)=>b.classList.toggle('active',n===j-1))
    }
    button(controls,'Start',()=>preview(-1))
    moves.forEach((p,j)=>button(controls,num(ply+j+Number(response))+' '+p.label,()=>preview(j)))
    button(explanation,'Return to game',()=>show(ply))
    preview(-1)
   }catch(e){if(ticket===version)explanation.textContent=e.message}
  }
  link(coach,m.lesson,'Study this technique →')
  const info=report.opening
  const opening=put(coach,'details','')
  opening.open=info.plies===current+1
  put(opening,'summary',info.title+(info.plies?' · Recognized through '+num(info.plies-1)+' '+game.moves[info.plies-1].label:''))
  put(opening,'p',info.plan)
  if(info.record){
   const r=info.record
   put(opening,'p','Your saved games · '+r.wins+' wins, '+r.draws+' draws, '+r.losses+' losses')
  }
  link(opening,info.lesson,'Practice this opening →')
  put(coach,'a','Open training roadmap →').href='/roadmap?source='+encodeURIComponent($('gameSource').value)
 }
 async function retry(){
  const ticket=++version, ply=current
  const valid=()=>active&&ticket===version&&!$('review').hidden
  stage.hidden=coach.hidden=true
  retryArea.hidden=false
  retryArea.textContent='Preparing your retry…'
  try{
   const puzzle=await api('gameReview',{id,retry:ply})
   if(!valid())return
   manualTrainingBoard({area:retryArea,puzzle,review:id,operation:'gameReview',active:valid,load:retry,
    diagnosis:{motif:'Try '+num(ply)+' again from '+(puzzle.black?'Black':'White')+'’s side.',feedback:report.moves[ply].coach},
    progress:()=>solved.has(ply)?'✓ Best move found':'',
    onSolved:()=>solved.add(ply),
    navigation(next,back){
     next.textContent='Next key →'
     next.hidden=moment(1)==null
     next.onclick=()=>show(moment(1))
     back.textContent='Return to review'
     back.onclick=()=>show(ply)
    }})
  }catch(e){
   if(!valid())return
   retryArea.textContent=e.message
   button(retryArea,'Return to review',()=>show(ply))
  }
 }
 $('guidedMode').onclick=open
 $('deepMode').onclick=deep
 $('grNext').onclick=()=>show(current+1)
 $('grBack').onclick=()=>show(current-1)
 $('grFlip').onclick=()=>{reversed=!reversed;show(current)}
 picker.onchange=()=>show(Number(picker.value))
 document.addEventListener('keydown',e=>{
  if(!active||!report||$('review').hidden||stage.hidden||e.altKey||e.metaKey||e.ctrlKey||
     e.target.closest('input,textarea,select,[contenteditable]'))return
  if(e.key==='ArrowLeft'||e.key==='ArrowRight'){
   e.preventDefault()
   show(current+(e.key==='ArrowLeft'?-1:1))
  }
 })
 return {reset,ready}
}
