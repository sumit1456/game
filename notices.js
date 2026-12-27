// Non-blocking feedback shared by Play, Study and Analyze.
const notify=(()=>{
 const stack=document.createElement('div')
 stack.id='tempoNotices'
 document.body.append(stack)
 const active=new Map()
 return function notify(title,detail='',kind='success',key=title){
  const previous=active.get(key)
  if(previous)previous()
  const card=document.createElement('div')
  card.className='tempoNotice '+kind
  const icon=document.createElement('span'),text=document.createElement('div'),heading=document.createElement('strong'),button=document.createElement('button')
  icon.setAttribute('aria-hidden','true')
  icon.textContent={success:'✓',info:'i',error:'!',pending:'…'}[kind]
  text.setAttribute('role',kind==='error'?'alert':'status')
  text.setAttribute('aria-atomic','true')
  button.type='button'
  button.setAttribute('aria-label','Dismiss notification')
  button.textContent='×'
  card.append(icon,text,button)
  stack.append(card)
  heading.textContent=title
  text.append(heading)
  if(detail){
   const line=document.createElement('div')
   line.textContent=detail
   text.append(line)
  }
  let timer
  function close(){
   clearTimeout(timer)
   card.remove()
   active.delete(key)
  }
  function expire(){
   clearTimeout(timer)
   if(kind!=='pending'&&kind!=='error')timer=setTimeout(close,5500)
  }
  button.onclick=close
  card.onmouseenter=card.onfocusin=()=>clearTimeout(timer)
  card.onmouseleave=card.onfocusout=expire
  active.set(key,close)
  expire()
  return close
 }
})()
