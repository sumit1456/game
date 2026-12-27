// Study shares the board renderer, without sending moves to the live game.
let collection, currentStudy, reviewing=false, cancelReview=false
const studyText=(id,text)=>$(id).textContent=text
const archiveName=()=>$('masterName').value
const studyLimit=()=>{
 const max=Number($('masterName').selectedOptions[0].dataset.count)
 return Math.min(max,Number($('masterLimit').value)||($('masterLimit').value==='all'?max:Number($('masterCount').value)))
}
const studyLabel=(item)=>item.date.replaceAll('.??','')+' · '+item.players[1-item.side]+' · '+item.result
async function studyPost(data){
 const res=await fetch('/play',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({op:'study',page:practicePage,...data})})
 const value=await res.json()
 if(value.error||!res.ok)throw Error(value.error||'Could not load this position.')
 return value
}
async function studyRun(fn){
 if(busy)return
 busy=true
 $('collection').inert=$('studyGuide').inert=true
 studyText('studyStatus','')
 try{await fn()}catch(e){studyText('studyStatus',e.message);notify('Study action failed',e.message,'error','study')}
 finally{
  busy=false
  $('collection').inert=$('studyGuide').inert=false
  if(state)renderStudy()
 }
}
function renderStudy(){
 if(!state)return
 const played=state.attempt?.[0]
 if(played)paintPosition({...state,board:played.board,check:false,legal:[]},played.move)
 else paintPosition(state,state.moves.at(-1)||'')
}
let directory={},savedCounts={},preview=null
const playerName=()=>preview?.name===archiveName()?preview.label:directory[archiveName()]||archiveName()
function updatePlayers(data,selected){
 directory=data.directory
 savedCounts=data.counts
 const options=Object.entries(savedCounts).map(([key,n])=>{
  const option=new Option((directory[key]||key)+' · '+n,key)
  option.dataset.count=n
  return option
 })
 if(preview){
  const option=new Option('Preview · '+preview.label,preview.name)
  option.dataset.count=preview.count
  options.push(option)
 }
 $('masterName').replaceChildren(...options)
 if(options.some(o=>o.value===selected))$('masterName').value=selected
 searchPlayers()
}
function searchPlayers(){
 const raw=$('findName').value.trim()
 const normalize=x=>x.normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase()
 const words=normalize(raw).split(/\s+/)
 const options=[]
 if(raw.startsWith('@')){
  if(/^@[\w-]{2,30}$/.test(raw))options.push(new Option('Lichess · '+raw,raw.toLowerCase()))
 }else if(raw){
  for(const [id,label] of Object.entries(directory)){
   const text=normalize(label+' '+id+({Fischer:' Bobby',Anand:' Vishy',Nakamura:' Hikaru'}[id]||''))
   if(words.every(w=>text.includes(w)))options.push(new Option(label+(savedCounts[id]?' · in library':''),id))
  }
 }
 $('matches').replaceChildren(...options)
 $('matches').hidden=$('fetchControls').hidden=!options.length
 studyText('searchNote',!raw?'Search '+Object.keys(directory).length+' archived players or type @username for a public Lichess account.':
  !options.length?'No match. Try a surname or an exact @username.':
  raw.startsWith('@')?'Account games only. The player’s identity is unverified.':options.length+' matching player(s) · PGN Mentor')
 $('matches').onchange()
}
$('matches').onchange=()=>{$('openPlayer').hidden=!savedCounts[$('matches').value]}
$('findName').oninput=searchPlayers
$('openPlayer').onclick=()=>studyRun(async()=>{
 $('masterName').value=$('matches').value
 $('findPlayer').open=false
 await loadCollection()
})
$('fetchPlayer').onclick=()=>studyRun(async()=>{
 const player=$('matches').value,count=Number($('fetchCount').value)
 if(!Number.isInteger(count)||count<1||count>50)return studyText('searchNote','Choose 1 to 50 games.')
 studyText('searchNote','Downloading and checking moves…')
 try{
  let data=await studyPost({task:'fetchPlayer',player,count})
  while(data.pending){
   await sleep(500)
   data=await studyPost({task:'fetchPlayer',token:data.pending})
  }
  preview=data
  updatePlayers({directory,counts:savedCounts},data.name)
  $('masterLimit').value='all'
  await loadCollection()
  $('findPlayer').open=false
  notify('Preview ready',data.count+' games loaded. Use Save to keep them.','info','study')
 }catch(e){studyText('searchNote',e.message);notify('Could not fetch games',e.message,'error','study')}
})
function savePreview(all){
 return studyRun(async()=>{
  const button=$(all?'saveBatch':'saveOne'),label=button.textContent
  button.textContent='Saving…'
  let data
  try{
   data=await studyPost({task:'savePlayer',name:archiveName(),index:all?undefined:currentStudy.index})
   if(!Number.isInteger(data.added))throw Error('Save was not confirmed. Check your library.')
  }catch(e){
   studyText('saveNote',e.message)
   notify('Save not confirmed',e.message,'error','study')
   return
  }finally{button.textContent=label}
  updatePlayers(data,archiveName())
  const title=data.added?(data.added===1?'Game saved successfully':data.added+' games saved successfully'):'Already in your library'
  const skipped=(all?preview.count:1)-data.added
  const note=(skipped?skipped+' already saved. ':'')+'Open '+preview.label+' under My players.'
  studyText('saveNote',title+'. '+note)
  notify(title,note,data.added?'success':'info','study')
 })
}
$('saveOne').onclick=()=>savePreview(false)
$('saveBatch').onclick=()=>savePreview(true)

const catalogs=new Map(),loadingModels=new Set()
function displayModels(){
 const name=$('provider').value,ids=catalogs.get(name)||[],picker=$('modelPicker')
 const saved=localStorage.getItem('tempo.model.'+name)
 picker.replaceChildren(new Option('Choose a chat model',''),...ids.map(id=>new Option(id,id)))
 if(ids.includes(saved))picker.value=saved
 picker.disabled=!ids.length
 $('refreshModels').disabled=loadingModels.has(name)
 const hint=!ids.length?'No models listed. Check the provider and refresh.':
  saved&&!picker.value?'Previous model unavailable. Select another model.':ids.length+' models listed. Choose one that supports chat.'
 studyText('modelStatus',loadingModels.has(name)?'Fetching models…':hint)
}
$('refreshModels').onclick=async()=>{
 const provider=$('provider').value
 if(!provider||loadingModels.has(provider))return
 loadingModels.add(provider)
 displayModels()
 let error=''
 try{
  let d=await studyPost({task:'models',provider})
  while(d.pending){
   await sleep(400)
   d=await studyPost({task:'models',provider,token:d.pending})
  }
  catalogs.set(provider,d.models)
 }catch(e){error=e.message}
 finally{
  loadingModels.delete(provider)
  if(provider===$('provider').value){
   displayModels()
   if(error)studyText('modelStatus',error)
  }
 }
}
$('modelPicker').onchange=()=>{
 localStorage.setItem('tempo.model.'+$('provider').value,$('modelPicker').value)
 studyText('aiText','')
 displayModels()
}
function setupProvider(){
 const name=$('provider').value,opt=collection.providers[name]
 $('providerFields').hidden=!opt
 studyText('aiText','')
 localStorage.setItem('tempo.provider',name)
 if(!opt)return
 displayModels()
 if($('aiTools').open&&!catalogs.has(name))$('refreshModels').onclick()
}
$('aiTools').ontoggle=()=>{if($('aiTools').open&&collection)setupProvider()}
async function loadCollection(personal=false){
 const name=archiveName()
 const max=Number($('masterName').selectedOptions[0].dataset.count)
 $('masterCount').max=max
 $('masterCount').hidden=$('masterLimit').value!=='custom'
 $('masterCount').value=Math.max(1,Math.min(max,Math.floor(Number($('masterCount').value))))
 const limit=$('masterLimit').value==='all'?max:studyLimit()
 collection=await studyPost({task:'list',name,limit})
 const {games,profile,lessons}=collection
 const temporary=preview?.name===name
 $('previewActions').hidden=!temporary
 studyText('saveNote',temporary?games.length+' fetched. Unsaved games disappear on reload.':'')
 if(!temporary)localStorage.setItem('tempo.player',name)
 $('playStyle').hidden=!collection.style
 $('masterGame').replaceChildren(...games.slice(0,limit).map((d,i)=>new Option(studyLabel(d),i)))
 $('classic').hidden=!games.some(d=>d.featured)
 studyText('classic',name==='Tal'?'★ Tal vs Botvinnik · 1960':'★ Carlsen vs Nepomniachtchi · 2021')
 studyText('sample',limit+' of '+games.length+' selected games · Latest '+games[0].date.replaceAll('.??',''))
 studyText('stats',profile.total+' moves in this sample · '+Object.entries(profile.rates).map(([k,v])=>k+' '+v+'%').join(' · ')+'. Most frequent start '+profile.pair[0]+' ('+profile.pair[1]+' games).')
 studyText('styleIdea',collection.style?collection.style+' · inspired style':'Observed moves in this sample')
 studyText('playStyle','Use '+name+' style in Play')
 $('mistakes').replaceChildren(...lessons.map((x,i)=>new Option('Game '+(x.game+1)+' · '+(1+Math.floor(x.i/2))+' · '+x.phase+' · '+x.theme,i)))
 $('mistakes').hidden=$('retryMistake').hidden=!lessons.length
 studyText('reviewProgress',lessons.length?lessons.length+' positions from your latest review, largest losses first.':'Analyze your saved games for practice positions.')
 if($('provider').options.length===1){
  for(const key of Object.keys(collection.providers))$('provider').add(new Option(key,key))
  $('provider').value=localStorage.getItem('tempo.provider')||''
  setupProvider()
 }
 await showStudy(0,undefined,personal&&lessons.length>0)
}
async function showStudy(index,ply,personal=false,guess=null,reveal=false){
 const request={name:archiveName(),index,ply,personal,limit:studyLimit()}
 const s=await studyPost({...request,task:reveal?'answer':'position',guess})
 currentStudy={...request,ply:s.i}
 state=s
 manual=[];selected=''
 const dark=s.side==='b',d=collection.games[index]
 const turn=s.i%2?'Black':'White'
 const who=waitingForOpponent()?s.players[s.i%2]:personal?'your move':playerName()+'’s move'
 studyText('opponent',s.players[Number(!dark)])
 studyText('rating',dark?'White':'Black')
 studyText('mySide',(dark?'Black':'White')+' · '+s.players[Number(dark)])
 $('myIcon').classList.toggle('white',!dark)
 $('oppIcon').classList.toggle('white',dark)
 studyText('studyStage',s.phase+' · '+(1+Math.floor(s.i/2))+(s.i%2?'…':'.')+' '+turn)
 studyText('studyTurn',waitingForOpponent()?who+' to move':personal?'Find a better move':'Guess '+who)
 studyText('studyInfo',personal?s.grade+' · '+s.theme+' · '+s.opening:
           [d.event,d.date,d.eco||s.opening,d.source].join(' · '))
 studyText('recentLine',s.recent.join('  ')||'Starting position')
 studyText('studyFocus',s.focus)
 $('stageJump').replaceChildren()
 for(const [label,j] of Object.entries(s.jumps||{})){
  const b=document.createElement('button')
  b.textContent=label;b.disabled=j===null||j===s.i
  b.onclick=()=>studyRun(()=>showStudy(index,j))
  $('stageJump').append(b)
 }
 $('studyNav').hidden=personal
 $('saveOne').disabled=personal
 $('prevPly').disabled=!s.i
 $('nextPly').disabled=s.i+1>=s.length
 $('nextDecision').disabled=s.i+(waitingForOpponent()?1:2)>=s.length
 $('similar').hidden=!s.match
 if(s.match)studyText('similar','Compare with '+playerName()+' · '+s.match.why)
 if(!personal)$('masterGame').value=index
 $('studyAnswer').hidden=!reveal
 $('revealStudy').hidden=reveal
 $('explainAI').disabled=personal
 studyText('aiText',personal?'Personal positions stay on this device.':'')
 renderStudy()
 if(!reveal)return
 studyText('studyFeedback',s.feedback||'Possible idea')
 studyText('setupLine','Played by '+s.players[s.i%2]+' · '+s.sequence)
 studyText('studyIdea',(personal?'Your move. ':'In the game. ')+s.actual[0].why+' '+s.idea+' Stockfish suggests '+s.best[0].label+'. '+s.best[0].why)
 $('watchLines').replaceChildren()
 for(const [label,steps] of [[personal?'You played':'Game',s.actual],['Stockfish',s.best],['Game move vs engine',s.defense],['Your attempt',s.attempt]]){
  if(!steps)continue
  const p=document.createElement('p'),b=document.createElement('button')
  b.textContent='▶ '+label+' '+(steps===s.actual?s.played:steps===s.best?s.score:'')
  b.onclick=()=>studyRun(()=>studyReplay(steps))
  p.append(b,steps.map(x=>x.label).join('  '))
  $('watchLines').append(p)
 }
 if(guess){
  state.result='Attempt reviewed'
  studyText('studyTurn','Your move · '+s.attempt[0].label)
  studyText('studyFocus','Use the replay buttons to watch a line or retry this position.')
 }
}
async function studyReplay(steps){
 manual=[];selected=''
 const title=$('studyTurn').textContent
 let frame=state
 try{
  for(const x of steps){
   state.hint=x.move
   paintPosition(frame,frame.moves.at(-1)||'')
   studyText('studyTurn',x.label)
   studyText('studyFocus',x.why)
   await sleep(450)
   state.hint=null
   frame={...frame,board:x.board,check:false,moves:[...frame.moves,x.move]}
   paintPosition(frame,x.move)
   await animateMove(x.move,.8)
   await sleep(550)
  }
 }finally{
  state.hint=null
  studyText('studyTurn',title)
  studyText('studyFocus',state.focus)
  renderStudy()
 }
}
function studyGuess(move){
 if(state?.academy)return academyGuess(move)
 const {index,ply,personal}=currentStudy
 return studyRun(()=>showStudy(index,ply,personal,move,true))
}
for(const id of ['masterName','masterCount','masterLimit'])$(id).onchange=()=>studyRun(()=>loadCollection())
$('masterGame').onchange=()=>studyRun(()=>showStudy(Number($('masterGame').value)))
$('classic').onclick=()=>studyRun(async()=>{
 const index=collection.games.findIndex(d=>d.featured)
 if(!$('masterGame').querySelector('[value="'+index+'"]'))$('masterGame').add(new Option('★ '+studyLabel(collection.games[index]),index))
 await showStudy(index,archiveName()==='Tal'?41:80)
})
$('prevPly').onclick=()=>studyRun(()=>showStudy(currentStudy.index,state.i-1))
$('nextPly').onclick=()=>studyRun(()=>showStudy(currentStudy.index,state.i+1))
$('nextDecision').onclick=()=>studyRun(()=>showStudy(currentStudy.index,state.i+(waitingForOpponent()?1:2)))
$('revealStudy').onclick=()=>studyGuess(null)
$('hideAnswer').onclick=()=>studyRun(()=>showStudy(currentStudy.index,state.i,state.personal))
$('similar').onclick=()=>studyRun(()=>showStudy(state.match.index,state.match.ply))
$('retryMistake').onclick=$('mistakes').onchange=()=>studyRun(()=>showStudy(Number($('mistakes').value),undefined,true))
$('playStyle').onclick=()=>studyRun(async()=>{
 const live=await (await fetch('/state')).json()
 await studyPost({op:'style',fen:live.fen,value:archiveName()})
 notify('Opponent style saved',playerName(),'success','study')
 studyText('playStyle','✓ Selected · Return to Play')
})
$('reviewMine').onclick=async()=>{
 if(reviewing){cancelReview=true;return}
 reviewing=true;cancelReview=false
 studyText('reviewMine','Cancel review')
 try{
  let args={limit:$('reviewSize').value==='all'?'all':Number($('reviewSize').value)}
  while(!cancelReview){
   const d=await studyPost({op:'patterns',...args})
   if(cancelReview)break
   studyText('reviewProgress','Reviewed '+d.done+' of '+d.total+' moves')
   if(d.report){
    while(busy)await sleep(50)
    await studyRun(()=>loadCollection(true))
    notify('Review complete',collection.lessons.length+' practice positions found.','success','review')
    if(!collection.lessons.length)studyText('reviewProgress','No mistakes found in this sample.')
    return
   }
   args={id:d.id,done:d.done}
  }
  studyText('reviewProgress','Review stopped.')
 }catch(e){studyText('reviewProgress',e.message);notify('Review stopped',e.message,'error','review')}
 finally{reviewing=false;studyText('reviewMine','Find my mistakes')}
}
$('provider').onchange=setupProvider
$('explainAI').onclick=async()=>{
 const here=currentStudy,provider=$('provider').value
 if(!here||here.personal||!provider)return
 const model=$('modelPicker').value
 if(!model)return studyText('aiText','Choose an available chat model.')
 studyText('aiText','Requesting explanation…')
 $('explainAI').disabled=true
 try{
  let d=await studyPost({...here,task:'explain',provider,model})
  while(d.pending&&currentStudy===here){
   await sleep(500)
   d=await studyPost({task:'poll',token:d.pending})
  }
  if(currentStudy===here&&provider===$('provider').value&&model===$('modelPicker').value)studyText('aiText',(d.cached?'Saved · ':'')+d.answer)
 }catch(e){if(here===currentStudy)studyText('aiText',e.message)}
 finally{$('explainAI').disabled=!!state?.personal}
}
async function gameStudy(personal=false){
 if(reviewing)return
 await studyRun(async()=>{
  if(!collection)updatePlayers(await studyPost({task:'players'}),localStorage.getItem('tempo.player'))
  await loadCollection(personal)
  studyModeView(false)
 })
}

// Academy positions use the regular board. The display stays on the learner's
// side while the learner reconstructs both colors' moves.
let syllabus=[],course=null,exam=null,drillCatalog=null
const skillKey=key=>'tempo.academy.'+key
const studied=key=>localStorage.getItem(skillKey(key))==='yes'
const colorName=turn=>turn==='w'?'White':'Black'
const lessonByKey=key=>syllabus.find(x=>x.key===key)
// Search the curriculum locally. Only the chosen Lichess theme and difficulty leave Tempo.
const sessionPuzzles=new Map()
const aliases={
 push:'pawn push advance space french defense',break:'pawn sacrifice pawn push passed pawn breakthrough',
 chain:'pawn break undermining pawn structure',forced:'forced forcing moves calculation',candidates:'fork double attack',
 defense:'defensive moves fork',zwischenzug:'intermediate move intermezzo',knight:'piece sacrifice knight',
 deflect:'piece sacrifice deflection',smother:'piece sacrifice smothered mate',gambit:'pawn sacrifice opening gambit',
 passer:'passed pawn push',race:'pawn push promotion',file:'rook open file activity',arabian:'arabian mate',
 rank:'back rank mate',king:'capture defender',net:'mate mating net',escape:'king safety luft back rank',
 calculate:'calculation forcing moves',pawn:'pawn pushes pawn breaks pawn sacrifice pawn structure',
 sacrifice:'piece sacrifice pawn sacrifice positional sacrifice compensation low down material activity initiative',advancedPawn:'pawn pushes passed pawns',
 pawnEndgame:'pawn races opposition breakthrough',intermezzo:'zwischenzug',capturingDefender:'remove defender',
 exposedKing:'king safety',kingsideAttack:'king safety pawn storm',hold:'defense',win:'winning tactics',
 fork:'double attack',quietMove:'positional move',smotheredMate:'smothered checkmate'
}
function topicWords(text){
 const stem={low:'down',sac:'sacrifice',sacs:'sacrifice',sacrificing:'sacrifice',pushing:'push',pushes:'push',
  sacrifise:'sacrifice',peice:'piece',pawns:'pawn',paws:'pawn',advanced:'advance',defence:'defense',
  checkmate:'mate',mating:'mate',calculate:'calculation',calculations:'calculation',one:'1',two:'2',three:'3',four:'4'}
 return text.normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase().split(/[^a-z0-9]+/)
  .filter(w=>w&&!/^(a|s|the|to|for|with|of|in|how|i|and|find|study|learn|puzzles?|lessons?|practice|chess)$/.test(w))
  .map(w=>stem[w]||(w.length>3?w.replace(/s$/,''):w))
}
function studyMatches(query,data){
 const words=[...new Set(topicWords(query))]
 const groups=new Map()
 function add(group,key,title,other,source){
  const main=topicWords(title),tags=topicWords((aliases[key]||'')+' '+other)
  const hit=(list,w)=>list.some(x=>x===w||(w.length>=3&&x.startsWith(w)))
  const scores=words.map(w=>hit(main,w)?4:hit(tags,w)?2:0)
  if(!words.length||scores.some(n=>!n))return
  if(!groups.has(group))groups.set(group,[])
  groups.get(group).push({key,title,source,score:scores.reduce((a,b)=>a+b,0)})
 }
 for(const l of data.lessons){
  add(l.credit?'From master games':'Lessons',l.key,l.title,
   (l.keywords||'')+' '+l.group+' '+l.theory+' '+l.goal,'lesson')
 }
 for(const [key,title] of Object.entries(data.topics||{}))add('Stockfish exercises',key,title,'','stockfish')
 for(const [key,title] of Object.entries(data.themes||{})){
  const opening=key==='opening'?data.lessons.filter(l=>l.group==='Openings').map(l=>l.title).join(' '):''
  add('Related Lichess themes',key,title,opening,'lichess')
 }
 for(const p of data.puzzles||[]){
  const names=p.themes.map(t=>data.themes[t]||t).join(' ')
  add('Saved puzzles',p.id,'#'+p.id+' · '+p.rating+' · '+names,p.themes.map(t=>aliases[t]||'').join(' '),'saved')
 }
 for(const rows of groups.values())rows.sort((a,b)=>b.score-a.score)
 return groups
}
function clearTopics(){
 $('studyQuery').value=''
 $('topicResults').hidden=true
 studyText('topicHint','Find lessons, game positions and puzzles.')
}
async function launchTopic(item){
 if(reviewing||busy)return
 return studyRun(async()=>{
  if(item.source==='lesson')await loadLesson(item.key)
  else{
   $('drillSource').value=item.source
   selectDrillSource()
   $('drillTheme').value=item.key
   drillInfo()
   await generateDrill()
  }
  clearTopics()
 })
}
function searchStudy(){
 const query=$('studyQuery').value.trim()
 if(!query)return clearTopics()
 if(!drillCatalog)return
 const panel=$('topicResults'),groups=studyMatches(query,drillCatalog)
 panel.replaceChildren()
 panel.hidden=false
 panel.scrollTop=0
 let total=0
 for(const [section,rows] of groups){
  total+=rows.length
  const h=document.createElement('strong')
  h.textContent=section+' · '+rows.length
  panel.append(h)
  for(const item of rows){
   const b=studyButton(panel,item.title,()=>launchTopic(item))
   const description=item.source==='lichess'?drillCatalog.guides?.[item.key]:lessonByKey(item.key)?.credit
   if(description){
    const note=document.createElement('small')
    note.textContent=description
    b.append(note)
   }
  }
 }
 studyText('topicHint',total?total+' results · Select one to start.':'No match. Try a shorter topic, like fork, sacrifice or endgame.')
}
$('studyQuery').oninput=()=>drillCatalog?searchStudy():studyRun(async()=>{await readCatalog();searchStudy()})
$('studyQuery').onkeydown=e=>{
 if(e.key==='Escape')clearTopics()
 if(e.key==='Enter'&&!$('topicResults').hidden)$('topicResults').querySelector('button')?.click()
}
$('saveStudyPuzzle').onclick=()=>studyRun(async()=>{
 const result=await studyPost({task:'savePuzzle',id:course.source})
 if(!result.saved)throw Error('Puzzle was not saved.')
 drillCatalog.puzzles=result.puzzles
 course.saved=true
 $('saveStudyPuzzle').disabled=true
 studyText('saveStudyPuzzle','✓ Saved in Study')
 studyText('drillStatus','Saved for offline replay.')
 notify('Puzzle saved','Open Saved puzzles under Calculation training.','success','study')
})

function studyModeView(learn){
 document.body.classList.toggle('learning',learn)
 const drill=!!(learn&&course?.drill)
 $('curriculum').hidden=!learn||drill
 $('lessonGuide').hidden=!learn
 $('calculationPanel').hidden=!drill
 $('calculationTab').classList.toggle('active',drill)
 $('archiveControls').hidden=$('archiveGuide').hidden=learn
 $('academyTab').classList.toggle('active',learn&&!drill)
 $('gamesTab').classList.toggle('active',!learn)
 $('studyGuide').scrollTop=0
 $('collection').scrollTop=0
 if(!learn){course=null;exam=null}
}
function studyButton(parent,text,run){
 const b=document.createElement('button')
 b.textContent=text
 b.onclick=run
 parent.append(b)
 return b
}
function drawCatalog(){
 const count=syllabus.filter(x=>studied(x.key)).length
 studyText('academyCount',count+' / '+syllabus.length+' lessons complete')
 $('academyProgress').max=syllabus.length
 $('academyProgress').value=count
 const last=localStorage.getItem('tempo.calculationResult')
 studyText('testRecord',last?'Last test · '+last+' / 5':'Test yourself without hints.')
 const nav=$('syllabus')
 nav.replaceChildren()
 for(const group of new Set(syllabus.map(x=>x.group))){
  const items=syllabus.filter(x=>x.group===group)
  const section=document.createElement('details'),title=document.createElement('summary')
  title.textContent=group+' · '+items.filter(x=>studied(x.key)).length+'/'+items.length
  section.open=!exam&&group===course.lesson.group
  section.append(title)
  for(const item of items){
   const b=studyButton(section,(studied(item.key)?'✓ ':'')+item.title,()=>openLesson(item.key))
   b.classList.toggle('active',!exam&&item===course.lesson)
  }
  nav.append(section)
 }
}
async function readCatalog(){
 const data=await studyPost({task:'curriculum'})
 syllabus=data.lessons
 drillCatalog=data
 if(data.providers&&!$('lessonProvider').options.length){
  for(const key of Object.keys(data.providers))$('lessonProvider').add(new Option(key,key))
  const preferred=localStorage.getItem('tempo.provider')
  if(preferred&&data.providers[preferred])$('lessonProvider').value=preferred
  $('lessonProvider').onchange()
 }
 const panel=$('suggestions')
 panel.replaceChildren()
 const note=document.createElement('p')
 note.textContent=data.recommendations.length?'Repeated in your last saved review.':'Review your games to find patterns across at least two games.'
 panel.append(note)
 for(const rec of data.recommendations){
  const target=lessonByKey(rec.key)||syllabus.find(x=>x.group===rec.key&&!studied(x.key))||syllabus.find(x=>x.group===rec.key)
  if(target){
   const b=studyButton(panel,target.title,()=>openLesson(target.key))
   const why=document.createElement('small')
   why.textContent=rec.reason+' in '+rec.games+' games'
   b.append(why)
  }
 }
 $('recommendations').open=false
}
const lessonAuto=()=>!exam&&$('lessonReply').checked
function showFrame(frame,locked=false){
 state={...frame,academy:true,vsEngine:course.free&&lessonAuto(),side:course.frames[0].turn,moves:[frame.last],legal:locked?[]:frame.legal}
 selected='';manual=[]
 studyText('mySide',colorName(state.side))
 studyText('opponent',state.vsEngine?'Stockfish':state.side==='w'?'Black':'White')
 studyText('rating',state.vsEngine?(state.side==='w'?'Black':'White'):'Study')
 $('myIcon').classList.toggle('white',state.side==='w')
 $('oppIcon').classList.toggle('white',state.side==='b')
 renderStudy()
}
function showTurn(){
 const {frames,at}=course,f=frames[at]
 showFrame(f)
 studyText('academyTurn',colorName(f.turn)+' to move · '+(at+1)+' / '+(frames.length-1))
 studyText('academyPath',frames.slice(1,at+1).map(x=>x.label).join('  ')||'Calculate '+(frames.length-1)+' half-moves')
 studyText('academyFeedback',f.legal.length===1?'Only one legal move. Find it.':
  at%2?'Predict the defense. There are '+f.legal.length+' legal replies.':
  at?'Continue the line for '+colorName(f.turn)+'.':lessonAuto()?'Lesson replies follow the recorded line. Stockfish replies to other moves.':'Predict both sides. Play any legal move or enter the entire line below.')
 $('variationUndo').hidden=!!exam||!at
 $('forecast').hidden=at!==0
}
function resetLesson(){
 const {lesson,frames,source,setup}=course
 Object.assign(course,{at:0,free:false,done:false,helped:false,game:null})
 studyText('academyGroup',exam?'Calculation test · '+(exam.index+1)+' / 5':lesson.group)
 studyText('academyTitle',exam?'Find the continuation':lesson.title)
 studyText('academyTheory',exam?'One attempt per position. The score measures exact matches to the model line. Other defenses may also work.':lesson.theory)
 studyText('academyGoal',exam?'Calculate '+(frames.length-1)+' half-moves before moving.':lesson.goal)
 $('setupDetails').hidden=!setup.length
 $('setupDetails').open=false
 studyText('setupMoves',setup.join(' '))
 $('candidateCard').hidden=$('lessonAI').hidden=true
 $('lessonAI').open=false
 studyText('lessonAnswer','')
 $('saveStudyPuzzle').hidden=!course.downloadable
 $('saveStudyPuzzle').disabled=!!course.saved
 studyText('saveStudyPuzzle',course.saved?'✓ Saved in Study':'Save puzzle')
 $('academyCredit').replaceChildren()
 if(source){
  const link=document.createElement('a')
  link.href='https://lichess.org/training/'+source
  link.target='_blank';link.rel='noreferrer'
  link.textContent=(course.credit?course.credit+' · ':'')+'Lichess puzzle '+source+' · CC0'
  $('academyCredit').append(link)
 }else studyText('academyCredit',course.credit||(lesson.group==='Endgames'?'Local Stockfish variation':'Tempo study position'))
 $('academyNext').hidden=$('lineReview').hidden=true
 $('lessonReplyLabel').hidden=!!exam
 $('variationBack').hidden=true
 $('academyHint').hidden=$('academyReveal').hidden=$('academyRetry').hidden=!!exam
 $('mentalLine').value=''
 showTurn()
}
async function loadLesson(key,test=null){
 if(!syllabus.length)await readCatalog()
 const lesson=lessonByKey(key)||syllabus.find(x=>!studied(x.key))||syllabus[0]
 const data=await studyPost({task:'lesson',key:lesson.key})
 course={...data,lesson}
 exam=test
 currentStudy=null
 studyModeView(true)
 if(!test)localStorage.setItem('tempo.lastLesson',lesson.key)
 resetLesson()
 drawCatalog()
}
function openLesson(key,test=null){
 if(reviewing)return
 return studyRun(()=>loadLesson(key,test))
}
function reviewStep(index){
 const {frames}=course
 course.review=index
 $('variationUndo').hidden=!!exam||!index
 const f=frames[index]
 showFrame(f,!!exam||!!(course.result&&index===frames.length-1))

 $('lineBack').disabled=index===0
 $('lineForward').disabled=index===frames.length-1
 $('balance').hidden=f.balance==null
 if(f.balance!=null){
  const side=colorName(frames[0].turn)
  const material=f.balance===0?'level':(f.balance>0?'up ':'down ')+Math.abs(f.balance)
  const evaluation=index===frames.length-1&&course.finalEval?' · Stockfish '+course.finalEval+' for '+side:''
  studyText('balance',side+' material · '+material+evaluation)
 }
 studyText('lineWhy',index?f.label+' · '+f.why:'Starting position')
 studyText('academyPath',frames.slice(1,index+1).map(x=>x.label).join('  ')||'Starting position')
 const turn=colorName(f.turn)+' to move'
 studyText('academyTurn',index===frames.length-1&&course.result?course.result:turn+
  (lessonAuto()&&f.turn!==frames[0].turn?' · Uncheck automatic replies to explore this turn.':''))
}
function endLine(success,message=''){
 const {lesson,frames,result}=course
 course.done=true
 if(course.drill)recordDrill(success&&!course.helped)
 else if(success)localStorage.setItem(skillKey(lesson.key),'yes')
 if(course.choices){
  $('candidateCard').hidden=false
  studyText('candidateLines',course.choices.map(x=>x.score+'  ·  '+x.line).join('\n'))
 }
 $('lessonAI').hidden=!!exam||!drillCatalog?.providers
 if(exam&&success)exam.score++
 const last=exam&&exam.index===exam.keys.length-1
 if(last)localStorage.setItem('tempo.calculationResult',String(exam.score))
 $('academyNext').hidden=false
 studyText('academyNext',course.drill?'Next position →':exam?(last?'Return to lessons':'Next test position →'):'Next lesson →')
 $('academyHint').hidden=$('academyReveal').hidden=$('forecast').hidden=true
 $('lineReview').hidden=false
 $('lineReview').open=true
 studyText('lineText',frames.slice(1).map(x=>x.label).join(' '))
 studyText('academyTitle',lesson.title)
 studyText('academyGoal',lesson.takeaway)
 const grade=success?(course.helped?'✓ Complete with hints':course.drill?'✓ Line complete':'✓ Lesson complete'):message
 studyText('academyFeedback',grade+(exam?' · Score '+exam.score+' / '+(exam.index+1):''))
 reviewStep(frames.length-1)
 drawCatalog()
}
function mismatch(index,move){
 const text='Your line differs at half-move '+index+' ('+move+').'
 if(course.drill)recordDrill(false)
 if(exam)return endLine(false,text)
 studyText('academyFeedback',text+' Try a different candidate. This exercise follows one model line.')
 selected=''
 renderStudy()
}
function lessonOffset(){return course.done?course.review:course.at}
function advanceLesson(){
 if(lessonAuto()&&course.at%2&&course.at<course.frames.length-1)course.at++
 if(course.at===course.frames.length-1){
  endLine(true)
  if(lessonAuto()&&!course.result&&state.turn!==state.side)return playBranch({offset:course.at})
 }else showTurn()
}
function academyGuess(move){
 if(!course||busy||!state.legal.includes(move))return
 if(course.free)return playBranch({game:course.game,move})
 if(course.done){
  if(lessonAuto()&&state.turn!==state.side){
   selected=''
   studyText('academyFeedback','Uncheck automatic replies to play this turn yourself.')
   return renderStudy()
  }
  if(!exam)return playBranch({offset:course.review,move})
  return
 }
 const next=course.frames[course.at+1]
 if(move!==next.last){
  if(course.drill)recordDrill(false)
  if(exam)return mismatch(course.at+1,move)
  return playBranch({offset:course.at,move})
 }
 course.at++
 return advanceLesson()
}
function checkForecast(){
 if(!course||course.done||course.at||busy)return
 const normalize=s=>s.replace(/[+#?!]/g,'').replaceAll('0','O').replace('=','')
 const tokens=$('mentalLine').value.replace(/\d+\.(?:\.\.)?/g,' ').trim().split(/[\s,]+/).filter(Boolean)
 if(tokens.length!==course.frames.length-1)return studyText('academyFeedback','Enter '+(course.frames.length-1)+' moves, including the opponent’s replies.')
 for(const [i,raw] of tokens.entries()){
  const f=course.frames[i+1]
  if(![normalize(f.label),f.last].includes(normalize(raw)))return mismatch(i+1,raw)
 }
 endLine(true)
}
function playBranch(request){
 return studyRun(async()=>{
  const auto=lessonAuto()
  const data=await studyPost({task:'playLesson',token:course.token,auto,...request})
  if(!course.free){
   course.returnText=$('academyFeedback').textContent
   course.returnGoal=$('academyGoal').textContent
  }
  course.free=true
  course.game=data.game
  course.line=data.line
  $('lineReview').hidden=$('forecast').hidden=true
  $('academyHint').hidden=$('academyReveal').hidden=true
  $('variationBack').hidden=false
  $('variationUndo').hidden=!data.line.length
  $('academyNext').hidden=false
  studyText('academyNext',course.drill?'Next position →':'Next lesson →')
  studyText('academyGoal',auto?'You play '+colorName(course.frames[0].turn)+'. Stockfish plays the opposite side.':'Play both sides in turn. Undo a move to try another reply.')
  if(data.replied){
   showFrame(data.played,true)
   studyText('academyTurn','Stockfish to move')
   await sleep(260)
  }
  showFrame(data.final,!!data.result)
  studyText('academyTurn',data.result||colorName(data.final.turn)+' to move')
  const feedback=data.result||(data.replied?'Stockfish played '+data.final.label+'. Your move.':auto?'Your move.':'Automatic replies off.')
  studyText('academyFeedback',(course.done?course.returnText+' ':'')+feedback)
  studyText('academyPath','Variation · '+(data.line.join(' ')||'Starting position'))
 })
}
$('lessonReply').onchange=()=>{
 if(!course||busy||exam)return
 selected='';manual=[]
 if(course.free){
  if(!state.legal.length)return
  return playBranch({game:course.game,resume:true})
 }
 if(course.done){
  if(lessonAuto()&&state.legal.length&&state.turn!==state.side)return playBranch({offset:course.review})
  return reviewStep(course.review)
 }
 return advanceLesson()
}
$('variationUndo').onclick=()=>{
 if(!course||busy||exam)return
 // Undo one half-move, including an engine reply, without immediately replaying it.
 $('lessonReply').checked=false
 if(course.free)return playBranch({game:course.game,undo:true})
 if(course.done)return reviewStep(Math.max(0,course.review-1))
 course.at=Math.max(0,course.at-1)
 showTurn()
}
$('variationBack').onclick=()=>{
 course.free=false
 course.game=null
 $('variationBack').hidden=true
 $('academyNext').hidden=!course.done
 $('academyHint').hidden=$('academyReveal').hidden=course.done
 $('lineReview').hidden=!course.done
 studyText('academyGoal',course.returnGoal)
 if(course.done){
  reviewStep(course.review)
  studyText('academyFeedback',course.returnText)
 }else return advanceLesson()
}
$('lineBack').onclick=()=>reviewStep(course.review-1)
$('lineForward').onclick=()=>reviewStep(course.review+1)
$('academyHint').onclick=()=>{
 course.helped=true
 const move=course.frames[course.at+1].last
 state.hint=move
 drawArrows()
 studyText('academyFeedback','Look at '+move.slice(0,2)+'. Predict the reply before playing.')
}
$('academyRetry').onclick=resetLesson
$('academyReveal').onclick=()=>endLine(false,'Line revealed. Retry without the answer to complete this lesson.')
$('checkLine').onclick=checkForecast
$('mentalLine').onkeydown=e=>{if(e.key==='Enter')checkForecast()}
$('academyNext').onclick=()=>{
 if(course.drill){
  const menu=$('drillTheme')
  if(['session','saved'].includes($('drillSource').value)&&menu.options.length)
   menu.selectedIndex=(menu.selectedIndex+1)%menu.options.length
  return newDrill()
 }
 if(exam){
  const index=exam.index+1
  return index<exam.keys.length?openLesson(exam.keys[index],{...exam,index}):openLesson(localStorage.getItem('tempo.lastLesson'))
 }
 const index=syllabus.indexOf(course.lesson)
 const order=syllabus.slice(index+1).concat(syllabus.slice(0,index))
 openLesson((order.find(x=>!studied(x.key))||order[0]).key)
}
$('assessment').onclick=()=>{
 const pool=syllabus.filter(x=>['Calculation','Find sacrifices'].includes(x.group))
 const keys=[]
 while(keys.length<5)keys.push(pool.splice(Math.floor(Math.random()*pool.length),1)[0].key)
 openLesson(keys[0],{keys,index:0,score:0})
}
$('updateSkills').onclick=()=>studyRun(async()=>{
 let args={limit:10,source:'all'}
 while(true){
  const data=await studyPost({op:'patterns',...args})
  studyText('skillStatus','Reviewed '+data.done+' / '+data.total+' moves')
  if(data.report)break
  args={id:data.id,done:data.done}
 }
 await readCatalog()
 $('recommendations').open=true
 studyText('skillStatus','Review complete. Recommendations updated.')
})
$('gamesTab').onclick=()=>gameStudy()
$('academyTab').onclick=()=>{
 if(reviewing)return studyText('reviewProgress','Cancel the review or wait for it to finish.')
 syllabus=[]
 openLesson(localStorage.getItem('tempo.lastLesson'))
}
// A drill is scored once. Retrying or revealing never inflates a first attempt.
function drillKey(){
 return 'tempo.calc.'+$('drillSource').value+'.'+$('drillTheme').value
}
const pageScores=new Map()
const temporaryScore=key=>/^tempo[.]calc[.](session|lichess)[.]/.test(key)
function drillStats(key){
 if(temporaryScore(key))return pageScores.get(key)||{attempts:0,correct:0,streak:0,level:3}
 try{return JSON.parse(localStorage.getItem(key))||{attempts:0,correct:0,streak:0,level:3}}
 catch{return {attempts:0,correct:0,streak:0,level:3}}
}
function drillInfo(){
 const s=drillStats(drillKey()),live=$('drillSource').value==='lichess'
 studyText('drillRecord',s.correct+' / '+s.attempts+' correct · '+s.streak+' in a row')
 studyText('drillProgress',$('drillSource').value!=='stockfish'?'The puzzle sets the line length.':'Adaptive length · '+s.level+' half-moves. Three clean solves increase it by two. A miss shortens it by two.')
 studyText('drillNotice',live?'Only theme and difficulty go to Lichess. Save puzzles before leaving Study.':
  $('drillSource').value==='session'?'Unsaved puzzles clear when you leave or reload Study.':
  $('drillSource').value==='saved'?'These puzzles are available offline.':'Stockfish checks these positions locally. Early checkmates can shorten a line.')
}
function recordDrill(ok){
 if(course.recorded)return
 course.recorded=true
 const stats=drillStats(course.statKey)
 stats.attempts++
 stats.correct+=Number(ok)
 stats.streak=ok?stats.streak+1:0
 if(course.adaptive){
  if(!ok)stats.level=Math.max(3,stats.level-2)
  else if(stats.streak%3===0)stats.level=Math.min(9,stats.level+2)
 }
 if(temporaryScore(course.statKey))pageScores.set(course.statKey,stats)
 else localStorage.setItem(course.statKey,JSON.stringify(stats))
 drillInfo()
}
function selectDrillSource(){
 const source=$('drillSource').value
 const entries=source==='session'?[...sessionPuzzles]:
  source==='saved'?(drillCatalog.puzzles||[]).map(p=>[p.id,'#'+p.id+' · '+p.rating+' · '+p.themes.map(t=>drillCatalog.themes[t]||t).join(', ')]):
  Object.entries(source==='lichess'?drillCatalog.themes:drillCatalog.topics)
 $('drillTheme').replaceChildren(...entries.map(([k,v])=>new Option(v,k)))
 $('drillDifficultyLabel').hidden=source!=='lichess'
 $('drillDepthLabel').hidden=source!=='stockfish'
 $('newCalculation').disabled=!entries.length
 studyText('drillStatus',entries.length?'':source==='saved'?'Save a live puzzle to replay it here.':'Load a live puzzle first.')
 drillInfo()
}
async function generateDrill(){
 const source=$('drillSource').value,theme=$('drillTheme').value,statKey=drillKey()
 if(!theme)throw Error('Choose an available puzzle or exercise.')
 const adaptive=source==='stockfish'&&$('drillDepth').value==='auto'
 const depth=Number($('drillDepth').value)||drillStats(statKey).level
 const difficulty=$('drillDifficulty').value
 studyText('drillStatus',source==='lichess'?'Requesting a Lichess puzzle…':'Checking a position with Stockfish…')
 try{
  let data=await studyPost({task:'calculation',source,theme,depth,difficulty})
  while(data.pending){
   await sleep(250)
   data=await studyPost({task:'calculation',source,token:data.pending})
  }
  if(source==='lichess')sessionPuzzles.set(data.source,'#'+data.source+' · '+data.lesson.title)
  course={...data,drill:true,statKey,adaptive}
  exam=null
  currentStudy=null
  studyModeView(true)
  resetLesson()
  drillInfo()
  studyText('drillStatus',data.credit)
 }catch(e){studyText('drillStatus',e.message);throw e}
}
function newDrill(){return studyRun(generateDrill)}
$('drillSource').onchange=selectDrillSource
$('drillTheme').onchange=drillInfo
$('newCalculation').onclick=newDrill
$('calculationTab').onclick=()=>{
 if(reviewing)return studyText('reviewProgress','Wait for your review to finish first.')
 if(course?.drill)return
 return studyRun(async()=>{
  if(!drillCatalog)await readCatalog()
  if(!$('drillTheme').options.length)selectDrillSource()
  await generateDrill()
 })
}
$('lessonProvider').onchange=()=>{
 const provider=$('lessonProvider').value
 $('lessonModel').value=localStorage.getItem('tempo.model.'+provider)||drillCatalog.providers[provider]?.model||''
 $('lessonModels').replaceChildren()
 studyText('lessonAnswer','')
}
async function lessonRequest(models){
 const here=course,provider=$('lessonProvider').value,model=$('lessonModel').value.trim()
 const button=$(models?'lessonRefresh':'lessonExplain')
 button.disabled=true
 studyText('lessonAnswer',models?'Loading models…':'Preparing your explanation…')
 try{
  let result=await studyPost(models?{task:'models',provider}:{task:'academyAI',provider,model,token:here.token})
  while(result.pending&&here===course){
   await sleep(450)
   result=await studyPost({task:models?'models':'poll',provider,token:result.pending})
  }
  if(here!==course||provider!==$('lessonProvider').value)return
  if(models){
   $('lessonModels').replaceChildren(...result.models.map(id=>new Option(id,id)))
   if(!result.models.includes(model))$('lessonModel').value=result.models[0]||''
   studyText('lessonAnswer',result.models.length+' models available.')
  }else{
   localStorage.setItem('tempo.model.'+provider,model)
   studyText('lessonAnswer',(result.cached?'Saved · ':'')+result.answer)
  }
 }catch(e){if(here===course)studyText('lessonAnswer',e.message)}
 finally{button.disabled=false}
}
$('lessonRefresh').onclick=()=>lessonRequest(true)
$('lessonExplain').onclick=()=>lessonRequest(false)
if(location.hash==='#saved')studyRun(async()=>{
 await readCatalog()
 if(drillCatalog.puzzles.length){
  $('drillSource').value='saved'
  selectDrillSource()
  await generateDrill()
 }else{
  await loadLesson()
  studyText('topicHint','No saved puzzles yet. Save one from Lichess to replay here.')
 }
})
else if(location.hash==='#mine'||location.hash==='#games')gameStudy(location.hash==='#mine')
else openLesson(new URLSearchParams(location.search).get('lesson')||localStorage.getItem('tempo.lastLesson'))
