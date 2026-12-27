// The report is computed locally. Only practice progress lives in this browser.
function renderRoadmap(report, games, review) {
 const root=$('roadmap'), plan=report.roadmap
 root.replaceChildren()
 root.hidden=false
 const top=put(root,'article','')
 put(top,'small',report.engine+' · '+sourceName()+' · Latest '+plan.window+' games')
 put(top,'h2',plan.modules.length?'Your next 120 minutes':'No active priorities')
 const stats=put(top,'div','','phaseGrid')
 for(const [side,s] of Object.entries(plan.sides)){
  const card=put(stats,'div','','phaseCard')
  put(card,'strong',side+' · '+s.games+' games')
  put(card,'p',s.transitions?'Ahead after opening in '+s.ahead+' of '+s.transitions:'No opening transitions yet')
  put(card,'small','Reached +2 in '+s.leads+' games · '+s.slips+' lost leads')
 }
 const guide=put(stats,'div','','phaseCard')
 put(guide,'strong','How this adapts')
 put(guide,'p','A topic needs two affected games or one serious recent error. Five games without a flag pause it.')
 put(guide,'small','Ranked by the sum of the largest estimated win-chance drop per affected game. Practice time follows that ranking.')
 const info=put(top,'details','')
 put(info,'summary','Evidence and previous games')
 put(info,'p','Ahead means at least +1 on your first turn outside the opening. A lost lead is a drop from +2 or more to below +0.60 in one move, from your side. Several drops can happen in one game. These estimates depend on search depth.')
 put(info,'p','The latest ten games determine priorities. The five newest must contain a flag. A drop from at least five affected games to two or fewer also pauses a topic unless a serious error recurs. A topic can pause simply because a situation did not arise. Online games use played date, with newest import first for ties. Local and mixed sources use save order and can include unfinished games.')
 put(info,'p','A serious error loses at least 20 percentage points of estimated win chance, misses mate or allows mate. One move can illustrate several topics. Forks and pins describe possible replies and may not win material.')
 for(const h of plan.repeated){
  const row=put(info,'div','','row')
  put(row,'strong',h.opening+' · '+h.side+' missed '+h.best)
  for(const m of h.examples)exampleLink(row,m,(games[m.game].opponent||'Game '+(m.game+1))+' · '+(1+Math.floor(m.i/2))+'. '+m.played)
 }
 if(plan.resting.length)put(info,'p','Outside this plan · '+plan.resting.map(x=>x.title).join(' · '))
 if(!plan.modules.length){
  put(top,'p','Keep playing. Open this page again after your next games to reassess.')
  return
 }
 function explainPosition(topic,m,puzzle){
  const [before,after]=m.scores.map(fmt)
  const response=m.reply?' After '+m.played+', '+m.reply+' was available.':''
  let motif={
   convert:'You had a winning advantage. Which move keeps their counterplay under control?',
   force:'Start with the checks and captures. Which one forces a useful reply?',
   defend:'What is the opponent threatening? Test your move against checks, captures and double attacks.',
   resist:'You are already worse. Which move gives you the best chance to hold on?',
   mate:'A forced mate was available. Which check or threat limits the king’s escape squares?',
   pawn:'Trace the diagonals of the pawns that could advance. Is a push justified here?',
   tactic:'Look for a vulnerable target and count the defenders after every exchange.',
   opening:'Before developing, look for a change in control of the centre.'
  }[topic]
  const prompts={
   Mate:'Which reply could lead to mate? Count escape squares and test every check.',
   Fork:'Which two pieces could one enemy move attack? Test each candidate against that fork.',
   Pin:'Trace the opponent’s sliding pieces. Which defender could be pinned after your move?',
   'Material gain':'Calculate their strongest capture and your recapture. What is left undefended?'
  }
  const danger=['Mate','Material gain','Fork','Pin'].find(tag=>m.allowed?.includes(tag))
  if(danger)motif=prompts[danger]
  else if(m.context==='In check')motif='You are in check. Compare blocking, capturing the attacker and moving the king.'
  else if(m.missed?.includes('Fork'))motif='Which two targets could you attack at once? Check whether the attacker can be captured.'
  else if(topic==='opening')motif='In this '+m.opening+' position, compare your original '+m.played+' with another candidate. What can your opponent do after each?'
  if(m.opening)motif=m.opening+' · '+(m.i%2?'Black':'White')+' on move '+(1+Math.floor(m.i/2))+'. '+motif
  const feedback='Your '+m.played+' changed the evaluation from '+before+' to '+after+' from your side.'+response+
   ' '+puzzle.steps[0].label+' · '+puzzle.steps[0].why+' '+(puzzle.notes||[]).join(' ')
  return {motif,feedback,review:'In the game, '+m.played+' changed your evaluation from '+before+' to '+after+'.'+response}
 }
 const layout=put(root,'div','','lesson'), nav=put(layout,'div','','topics'), content=put(layout,'article','')
 const buttons=[]
 // The in-progress game has id zero. Scope its progress to this PGN snapshot.
 const ids=games.map(g=>{
  if(g.gameId||!g.pgn)return g.gameId
  let hash=0
  for(const c of g.pgn)hash=(Math.imul(hash,31)+c.charCodeAt(0))|0
  return 'live'+hash
 })
 const keyFor=m=>'tempo.line.'+ids[m.game]+'.'+m.i+'.'+m.best+'.'+(m.i%2)
 const completed=new Set()
 function solved(m){
  const key=keyFor(m)
  if(completed.has(key))return true
  if(!ids[m.game])return false
  try{return ['yes','assisted'].includes(localStorage.getItem(key))}
  catch{return false}
 }
 function record(m,assisted){
  const key=keyFor(m)
  completed.add(key)
  if(!ids[m.game])return
  try{
   if(localStorage.getItem(key)!=='yes')localStorage.setItem(key,assisted?'assisted':'yes')
  }catch{/* Keep advancing even when browser storage is unavailable. */}
 }
 function unfinished(start){
  for(let offset=0;offset<plan.modules.length;offset++){
   const i=(start+offset)%plan.modules.length
   if(plan.modules[i].examples.some(m=>!solved(m)))return i
  }
  return -1
 }
 function refresh(){
  plan.modules.forEach((mod,n)=>{
   buttons[n].replaceChildren()
   const done=mod.examples.every(solved)
   buttons[n].dataset.complete=String(done)
   put(buttons[n],'span',(done?'✓ ':'')+mod.title)
   put(buttons[n],'small',mod.minutes+' min · '+mod.examples.filter(solved).length+' / '+mod.examples.length+' complete')
  })
 }
 let version=0
 function complete(){
  version++
  buttons.forEach(b=>{b.classList.remove('active');b.setAttribute('aria-pressed',false)})
  content.replaceChildren()
  put(content,'h2','Roadmap complete!')
  put(content,'p','You finished every current position. Choose a topic to replay it or refresh your plan after playing more games.')
  put(content,'button','Review first topic').onclick=()=>lesson(0)
 }
 function lesson(n){
  version++
  const mod=plan.modules[n]
  buttons.forEach((b,i)=>{b.classList.toggle('active',n===i);b.setAttribute('aria-pressed',n===i)})
  content.replaceChildren()
  put(content,'small',mod.count+' flags in '+mod.games+' of '+plan.window+' games'+(plan.previous?' · Earlier sample '+mod.previous+' of '+plan.previous:''))
  put(content,'h2',mod.title)
  const summary=put(content,'div','')
  if(mod.evidence){
   put(summary,'strong',mod.evidence)
   put(summary,'p','Largest estimated drop in win chance · '+mod.peak+' percentage points')
  }
  put(summary,'p',mod.theory)
  const courses={'Ruy López':'ruy','Caro-Kann':'caro','King’s Gambit Accepted':'gambit',
   'King’s Indian Defense':'indian','Italian Game':'italian','London System':'london','Scotch Game':'scotch','Open Sicilian':'sicilian'}
  const courseKey={defend:'defense',force:'forced',resist:'block',pawn:'push',tactic:'candidates',mate:'smother',
   opening:courses[plan.openings?.[0]?.opening]}[mod.key]
  if(courseKey){
   const link=put(summary,'a','Study the technique →')
   link.href='/study?lesson='+courseKey
  }
  const task=put(content,'div','','phaseCard')
  put(task,'strong','Calculate before moving')
  put(task,'p',mod.exercise)
  const picker=put(content,'select','')
  picker.setAttribute('aria-label','Practice position')
  const options=[]
  for(const [i,m] of mod.examples.entries()){
   const g=games[m.game]
   const label=(i+1)+' · '+(g.opponent||'Game '+(m.game+1))+' · '+(m.phase==='Opening'?m.opening:m.phase)+' · Move '+(1+Math.floor(m.i/2))
   const option=new Option((solved(m)?'✓ ':'')+label,i)
   options.push({option,label})
   picker.add(option)
  }
  const area=put(content,'div','','practice')
  const check=put(content,'div','','phaseCard')
  put(check,'strong','In your next games')
  put(check,'p',mod.goal)
  const more=put(content,'details','')
  put(more,'summary','Review the original mistakes')
  for(const m of mod.examples){
   const row=put(more,'div','','trendRow')
   put(row,'span',m.played+' vs '+m.best+' · '+m.scores.map(fmt).join(' → ')+(m.reply?' · Best reply to '+m.played+' was '+m.reply:''))
   exampleLink(row,m)
  }
  async function load(){
   const ticket=++version, idx=Number(picker.value), m=mod.examples[idx]
   area.textContent='Preparing the position…'
   try{
    const puzzle=await api('reviewCoach',{id:review,position:[m.game,m.i]})
    if(ticket!==version)return
    function navigation(next,nextLesson){
     const remaining=mod.examples.findIndex((x,i)=>i>idx&&!solved(x))
     const other=remaining>=0?remaining:mod.examples.findIndex((x,i)=>i!==idx&&!solved(x))
     next.hidden=other<0
     next.onclick=()=>{picker.value=String(other);load()}
     const target=plan.modules.findIndex((x,i)=>i>n&&x.examples.some(y=>!solved(y)))
     const earlier=plan.modules.findIndex((x,i)=>i<n&&x.examples.some(y=>!solved(y)))
     const dest=target>=0?target:earlier
     const done=unfinished(0)<0
     nextLesson.hidden=!done&&dest<0&&plan.modules.length===1
     nextLesson.textContent=done?'Finish roadmap':dest<0?'Review another lesson':'Next lesson →'
     nextLesson.onclick=()=>{
      if(done)complete()
      else lesson(dest>=0?dest:(n+1)%plan.modules.length)
      content.scrollIntoView({block:'start'})
     }
    }
    manualTrainingBoard({area,puzzle,review,load,navigation,
     active:()=>ticket===version&&area.isConnected&&!root.hidden,
     diagnosis:explainPosition(mod.key,m,puzzle),
     progress:()=>mod.examples.every(solved)?'✓ Lesson complete':solved(m)?'✓ Position complete':'',
     onSolved:assisted=>{
      record(m,assisted)
      options[idx].option.textContent='✓ '+options[idx].label
      refresh()
     }
    })
   }catch(error){if(ticket===version)area.textContent=error.message}
  }
  picker.onchange=load
  picker.value=String(Math.max(0,mod.examples.findIndex(m=>!solved(m))))
  load()
 }
 plan.modules.forEach((mod,n)=>{
  const b=put(nav,'button','')
  buttons.push(b)
  b.onclick=()=>{lesson(n);content.scrollIntoView({block:'nearest'})}
 })
 refresh()
 const start=unfinished(0)
 if(start<0)complete()
 else lesson(start)
 // Offer theory only for openings supported by this sample.
 if(plan.openings?.length && plan.modules.some(m=>m.key==='opening')){
  const chapter=put(root,'article','')
  put(chapter,'h2','Opening practice from your games')
  put(chapter,'p','These related variations are for extra practice. Your exact game positions are in the opening lesson above.')
  const stage=put(chapter,'div','')
  let request=0
  const variations=[]
  for(const course of plan.openings){
   const row=put(chapter,'div','','row')
   put(row,'strong',course.title+' · '+course.side+' · '+course.count+' errors in '+course.games+' games')
   course.variations.forEach((name,variation)=>{
    const key='tempo.opening.'+course.opening+'.'+course.side+'.'+name
    const button=put(row,'button',name)
    const index=variations.push(start)-1
    let finished=false
    try{finished=localStorage.getItem(key)==='yes'}catch{}
    if(finished)button.textContent='✓ '+name
    async function start(){
     const ticket=++request
     const active=()=>ticket===request&&stage.isConnected&&!root.hidden
     stage.textContent='Preparing '+name+'…'
     try{
      const puzzle=await api('reviewCoach',{id:review,opening:course.opening,variation,side:course.side})
      if(!active())return
      stage.replaceChildren()
      put(stage,'h3',course.title+' · '+name+' · '+course.side)
      put(stage,'p',puzzle.openingMoves.join(' '))
      const area=put(stage,'div','','practice')
      manualTrainingBoard({area,puzzle,review,load:start,active,
       diagnosis:{motif:puzzle.focus,feedback:course.exercise},
       progress:()=>finished?'✓ Lesson complete':'',
       onSolved(){
        finished=true
        button.textContent='✓ '+name
        try{localStorage.setItem(key,'yes')}catch{}
       },
       navigation(next,advance){
        next.hidden=true
        advance.textContent=index+1<variations.length?'Next lesson →':'Back to roadmap'
        advance.onclick=()=>{
         if(index+1<variations.length)return variations[index+1]()
         request++
         stage.replaceChildren()
         layout.scrollIntoView({block:'start'})
        }
       }
      })
     }catch(error){if(active())stage.textContent=error.message}
    }
    button.onclick=start
   })
  }
 }

}

// Keep the selected reply mode across drills on this page.
let trainingAutoReply=true
function manualTrainingBoard({area,puzzle,review,load,navigation,active,diagnosis,operation="reviewCoach",onSolved=()=>{},progress=()=>''}){
 area.replaceChildren()
 const stage=put(area,'div','','trainingBoard'), tools=put(area,'div','','instructions')
 const meter=put(stage,'div','','trainingMeter'), fill=put(meter,'div','','trainingFill')
 meter.setAttribute('role','img')
 if(puzzle.black)meter.classList.add('reversed')
 const board=put(stage,'div','','chessboard')
 board.setAttribute('aria-label','Manual practice board')
 const heading=put(tools,'strong',''), evaluation=put(tools,'small','')
 const verdict=put(tools,'strong','','trainingGrade'), note=put(tools,'p','')
 const promotion=put(tools,'div','','row')
 verdict.setAttribute('role','status')
 note.setAttribute('role','status')
 const undo=put(tools,'button','Undo move')
 const history=[]
 const controls=put(tools,'div','','row')
 const hint=put(controls,'button','Hint'), retry=put(controls,'button','Retry'), show=put(controls,'button','Show line')
 const next=put(tools,'button','Next position →')
 next.classList.add('nextPosition')
 const nextLesson=put(tools,'button','Next lesson →')
 const status=put(tools,'strong','','completion')
 status.setAttribute('role','status')
 const toggle=put(tools,'label','','finishGame')
 const automatic=put(toggle,'input','')
 automatic.type='checkbox'
 automatic.checked=trainingAutoReply
 put(toggle,'span','Automatic Stockfish replies')
 nextLesson.classList.add('advanceLesson')
 let playing=automatic.checked
 let pos=puzzle,decision=puzzle,from='',busy=false,assisted=false,preview=0
 const side=puzzle.black?'Black':'White'
 const scoreText=value=>Math.abs(value)===100000?(value>0?'White mates':'Black mates'):fmt(value)
 function draw(view=pos){
  paint(board,view.board,view.move?view:null,false,puzzle.black)
  for(const cell of board.children){
   const sq=cell.dataset.sq
   cell.tabIndex=0
   cell.setAttribute('role','button')
   cell.setAttribute('aria-label',sq+' '+view.board[sq])
   if(sq===from)cell.classList.add('sel')
   if(view.check&&view.board[sq]===(view.blackTurn?'k':'K'))cell.classList.add('check')
   if(from&&view.legal.some(x=>x.startsWith(from+sq))){
    cell.classList.add('legal')
    if(view.board[sq]!=='.')cell.classList.add('capture')
   }
  }
 }
 function display(){
  draw()
  const score=pos.score
  fill.style.height=(100/(1+Math.exp(-.00368208*score)))+'%'
  evaluation.textContent='White evaluation · '+scoreText(score)
  meter.setAttribute('aria-label',evaluation.textContent)
  const turn=pos.blackTurn??puzzle.black
  heading.textContent=pos.result||(playing&&pos.replyDue?'Stockfish to move':(turn?'Black':'White')+' to move')
  status.textContent=progress()
  status.hidden=!status.textContent
  automatic.disabled=busy
  undo.disabled=busy||!history.length
  hint.disabled=busy||!!pos.result||!pos.steps.length
  show.disabled=busy||!decision.steps.length
  navigation(next,nextLesson)
 }
 async function play(move){
  if(busy||pos.result||!active())return
  const engine=move==='reply'
  promotion.replaceChildren()
  from='';busy=true
  display()
  note.textContent=engine?'Stockfish is moving…':'Evaluating your move…'
  let respond=false
  try{
   const result=await api(operation,{id:review,branch:pos.branch,move,manual:!playing})
   if(!active())return
   history.push(pos)
   if(history.length>24)history.shift()
   if(!engine){
    decision=pos
    const best=decision.steps[0]?.label||result.best
    verdict.textContent=result.label+' · '+(result.grade==='Best'?'Best move':result.grade+' · Best was '+best)
    verdict.dataset.best=String(result.grade==='Best')
    const change=scoreText(pos.score)+' → '+scoreText(result.score)
    if(pos===puzzle&&result.grade==='Best'){
     onSolved(assisted)
    }
    note.textContent=change+(result.result||playing?'':'. Play either side in turn.')
   }else{
    if(!result.result)decision=result
    note.textContent='Stockfish played '+result.label+(result.result?'.':'. Your move.')
   }
   pos=result
   respond=playing&&pos.replyDue&&!pos.result
  }catch(error){playing=automatic.checked=false;note.textContent=error.message}
  finally{if(active()){busy=false;display()}}
  if(respond&&active())await play('reply')
 }
 function select(e){
  if(busy||pos.result||(playing&&pos.replyDue))return
  const sq=e.target.closest('[data-sq]')?.dataset.sq
  if(!sq)return
  promotion.replaceChildren()
  const choices=pos.legal.filter(x=>from&&x.startsWith(from+sq))
  if(choices.length===1)return play(choices[0])
  if(choices.length){
   for(const x of choices)put(promotion,'button',({q:'Queen',r:'Rook',n:'Knight',b:'Bishop'})[x[4]]).onclick=()=>play(x)
   return
  }
  from=from!==sq&&pos.legal.some(x=>x.startsWith(sq))?sq:''
  draw()
 }
 let drag=null,ignoreClick=false
 board.onpointerdown=e=>{
  ignoreClick=false
  if(busy||pos.result||(playing&&pos.replyDue)||e.button!==0||drag)return
  const sq=e.target.closest('[data-sq]')?.dataset.sq
  if(!sq||!pos.legal.some(move=>move.startsWith(sq)))return
  drag={sq,x:e.clientX,y:e.clientY,id:e.pointerId}
 }
 board.onpointermove=e=>{
  if(!drag||drag.id!==e.pointerId||busy||!active())return
  if(!drag.piece){
   if(Math.hypot(e.clientX-drag.x,e.clientY-drag.y)<5)return
   board.setPointerCapture(e.pointerId)
   from=drag.sq
   draw()
   drag.piece=board.querySelector('.sel b')
   drag.piece.style.zIndex='3'
  }
  drag.piece.style.transform='translate('+(e.clientX-drag.x)+'px,'+(e.clientY-drag.y)+'px)'
  board.querySelector('.drop')?.classList.remove('drop')
  const target=document.elementFromPoint(e.clientX,e.clientY)?.closest('.legal')
  if(target&&board.contains(target))target.classList.add('drop')
 }
 board.onpointerup=e=>{
  if(!drag||drag.id!==e.pointerId)return
  const moved=!!drag.piece
  drag=null
  if(!moved||busy||!active())return
  ignoreClick=true
  const target=document.elementFromPoint(e.clientX,e.clientY)?.closest('[data-sq]')
  if(target&&board.contains(target)&&target.classList.contains('legal')){
   draw()
   select({target})
  }else{from='';draw()}
 }
 board.onpointercancel=board.onlostpointercapture=e=>{
  if(e.type==='lostpointercapture'&&e.target!==board)return
  if(drag){drag=null;from='';draw()}
 }
 board.onpointerleave=()=>{if(drag&&!drag.piece)drag=null}
 board.onclick=e=>{if(!ignoreClick||e.detail===0)select(e);ignoreClick=false}
 board.onkeydown=e=>{if(['Enter',' '].includes(e.key)){e.preventDefault();select(e)}}
 retry.onclick=load
 undo.onclick=()=>{
  if(busy||!history.length)return
  pos=history.pop()
  if(pos.replyDue)playing=automatic.checked=trainingAutoReply=false
  decision=pos
  from=''
  promotion.replaceChildren()
  verdict.textContent=''
  note.textContent='Try a different move.'
  display()
 }
 automatic.onchange=()=>{
  if(busy)return
  playing=trainingAutoReply=automatic.checked
  from=''
  promotion.replaceChildren()
  display()
  if(playing&&pos.replyDue&&!pos.result)return play('reply')
  note.textContent=playing?'You play '+side+'. Stockfish will reply automatically.':'Play both sides in turn.'
 }
 hint.onclick=()=>{
  if(busy||!pos.steps.length)return
  assisted=true
  const first=pos.steps[0]
  note.textContent=(pos===puzzle&&diagnosis.hint?diagnosis.hint+' ':'')+'Calculate with the piece on '+first.move.slice(0,2)+'. '+(first.label.match(/[+#]/)?'Look for check.':'Consider what it can attack or defend.')
 }
 function resume(){
  preview++;busy=false
  show.textContent='Show line'
  meter.style.visibility=''
  display()
  note.textContent=decision===puzzle?diagnosis.feedback:'Back at your position.'
 }
 show.onclick=async()=>{
  if(busy)return resume()
  assisted=true;busy=true;from=''
  promotion.replaceChildren()
  const token=++preview
  automatic.disabled=hint.disabled=undo.disabled=true
  show.textContent='Back to game'
  meter.style.visibility='hidden'
  heading.textContent='Stockfish line'
  evaluation.textContent='Preview · Your game is paused'
  draw(decision)
  for(const step of decision.steps){
   await wait(1000)
   if(!active()||token!==preview)return
   draw(step)
   note.textContent=step.label+' · '+step.why
  }
  await wait(1400)
  if(active()&&token===preview)resume()
 }
 note.textContent=diagnosis.motif+' Play a move to see its grade.'
 display()
}
