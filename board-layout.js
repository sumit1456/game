// One saved slider position for Play, Study, Puzzles, Roadmap and Analysis.
function tempoBoardLayout(reset=false){
 const main=document.querySelector('main'), style=getComputedStyle(main)
 const width=Math.round(main.clientWidth-parseFloat(style.paddingLeft)-parseFloat(style.paddingRight))
 const desktop=innerWidth>1050,mobile=innerWidth<=770
 const gap=desktop?Math.max(12,Math.min(30,innerWidth*.0145)):14
 const left=desktop?Math.round(Math.max(222,Math.min(355,width*.2))):0
 const max=mobile?width:Math.floor(width-left-(desktop?gap*2:gap)-(desktop?300:264))
 const min=Math.min(max,mobile?Math.floor(width*.7):Math.max(340,Math.round(max*.59)))
 const optimal=mobile?max:Math.min(width*(desktop ? .49 : .58),innerHeight-216)
 let saved=null
 try{saved=localStorage.getItem('tempo.boardSize')}catch{}
 const value=reset||saved===null||!Number.isFinite(Number(saved))?
  Math.round(100*(Math.max(min,Math.min(max,optimal))-min)/Math.max(1,max-min)):
  Math.min(100,Math.max(0,Number(saved)))
 const pixels=Math.round(min+value/100*(max-min))
 main.style.setProperty('--sideSize',pixels+'px')
 main.style.setProperty('--boardGap',gap+'px')
 main.style.setProperty('--boardRail',left+'px')
 main.dataset.replay=width>=pixels*2+406?'wide':width>=pixels*2+76?'pair':'stack'
 return {min,max,value,pixels}
}
