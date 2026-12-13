(() => {
  const get = id => document.getElementById(id)
  const role = get('role'), base = get('base')
  const versions = new Map()
  let local = false, state
  const examples = [
    ['Field Robotics · Controls intern', 'Robotics', 'robot control'],
    ['River Labs · Software intern', 'Software', 'data services'],
    ['Orbit · Embedded intern', 'Robotics', 'embedded systems']
  ]
  const bullets = {
    Robotics: [['I used Python to test the robot controller.', 'Tested the robot controller with Python.'],
      ['Worked on sensor logging in C++ for the rover.', 'Built C++ sensor logs for the rover.']],
    Software: [['Worked on an API for searching a catalog using Python.', 'Built a catalog search API in Python.'],
      ['I wrote tests for the service that imports CSV files.', 'Tested the CSV import service.']]
  }
  const lines = s => s.split(/\r?\n/)
  // Use unchanged lines as anchors and pair replacements within each gap.
  function aligned(a,b){
    const table=Array.from({length:a.length+1},()=>new Uint16Array(b.length+1))
    for(let i=a.length-1;i>=0;i--)
      for(let j=b.length-1;j>=0;j--)
        table[i][j]=a[i]===b[j]?1+table[i+1][j+1]:Math.max(table[i+1][j],table[i][j+1])
    const rows=[]
    let i=0,j=0
    while(i<a.length||j<b.length){
      if(i<a.length&&a[i]===b[j]){rows.push([a[i++],b[j++]]);continue}
      const removed=[],added=[]
      while(a[i]!==b[j]){
        if(j===b.length||(i<a.length&&table[i+1][j]>=table[i][j+1]))removed.push(a[i++])
        else added.push(b[j++])
      }
      for(let k=0;k<Math.max(removed.length,added.length);k++)rows.push([removed[k],added[k]])
    }
    return rows
  }
  function download(name, content) {
    const a = document.createElement('a')
    a.href = URL.createObjectURL(new Blob([content], {type:'text/plain;charset=utf-8'}))
    a.download = name
    a.click()
    setTimeout(()=>URL.revokeObjectURL(a.href),1000)
  }
  function progress(){
    const remaining = state.changes.filter(i=>state.picks[i]===undefined).length
    get('progress').textContent = state.approved?'Approved for '+role.value:
      remaining?remaining+' of '+state.changes.length+' changes left':state.before.length?'Ready for review':'Add your résumé text to begin.'
    get('approve').disabled=!!remaining||!state.before.length||state.approved||!result().trim()
    get('export').hidden=!state.approved
  }
  function result(){
    return state.rows.map((pair,i)=>pair[state.picks[i]||0]).filter(x=>x!==undefined).join('\n')
  }
  function render(){
    const panel = get('changes')
    panel.replaceChildren()
    state.changes=[]
    state.rows=aligned(state.before,state.after)
    for(let i=0;i<state.rows.length;i++){
      if(state.rows[i][0]===state.rows[i][1])continue
      state.changes.push(i)
      const pair=document.createElement('div'),votes=document.createElement('div')
      pair.className='pair'
      votes.className='votes'
      const line=document.createElement('span')
      line.textContent='Line '+(i+1)
      votes.append(line)
      function select(){
        Array.from(pair.children).forEach((cell,j)=>{
          const chosen=state.picks[i]===j
          cell.classList.toggle('chosen',chosen)
          votes.children[j+1].setAttribute('aria-pressed',chosen)
        })
      }
      state.rows[i].forEach((value,j)=>{
        const p=document.createElement('p'), b=document.createElement('button')
        p.textContent=value===undefined?'(no line)':value||'(blank line)'
        pair.append(p)
        b.textContent=j?'Accept edit':'Keep original'
        b.setAttribute('aria-label',b.textContent+' on line '+(i+1))
        b.onclick=()=>{state.approved=false;state.picks[i]=j;select();progress()}
        votes.append(b)
      })
      select()
      panel.append(pair,votes)
    }
    if(state.changes.length)panel.insertAdjacentHTML('afterbegin','<div class="heads"><span>Original</span><span>Suggested for this role</span></div>')
    else {
      const text=document.createElement('p')
      text.textContent=state.before.length?'No differences. You can approve the original.':'Choose Edit text to paste your original and proposed wording.'
      panel.append(text)
    }
    progress()
  }
  function load(){
    get('editor').hidden=true
    const key=role.selectedIndex+'-'+base.value
    if(!versions.has(key)){
      const data=local?[]:bullets[base.value]
      const before=data.map(x=>x[0]),after=data.map(x=>x[1])
      if(!local){
        before.unshift('Engineering student seeking an internship.')
        after.unshift('Engineering student interested in '+examples[role.selectedIndex][2]+'.')
      }
      versions.set(key,{before,after,picks:{}})
    }
    state=versions.get(key)
    render()
  }
  role.onchange=()=>{
    base.value=role.selectedOptions[0].dataset.variant
    load()
  }
  base.onchange=()=>{role.selectedOptions[0].dataset.variant=base.value;load()}
  function populate(rows){
    role.replaceChildren(...rows.map(([title,variant])=>{
      const option=new Option(title,title)
      option.dataset.variant=variant
      return option
    }))
    versions.clear()
    role.onchange()
  }
  function editing(active){
    get('editor').hidden=!active
    for(const id of ['role','base','edit','jobs'])get(id).disabled=active
    get('changes').hidden=active
    document.querySelector('.decision').hidden=active
  }
  get('edit').onclick=()=>{
    get('original').value=state.before.join('\n')
    get('draft').value=state.after.join('\n')
    editing(true)
    get('original').focus()
  }
  get('compare').onclick=()=>{
    if(!get('original').value.trim()){get('original').focus();return}
    if(['original','draft'].some(id=>lines(get(id).value).length>1000)){
      alert('Review at most 1,000 lines at a time.')
      return
    }
    state.before=lines(get('original').value)
    state.after=lines(get('draft').value||get('original').value)
    state.picks={};state.approved=false;state.edited=true
    editing(false)
    render()
  }
  get('cancel').onclick=()=>editing(false)
  get('rules').onclick=()=>{
    get('policy').hidden=!get('policy').hidden
    get('policy').open=true
  }
  get('download-guide').onclick=()=>download('RELAY.md',get('guide').value)
  get('approve').onclick=()=>{state.approved=true;progress()}
  get('export').onclick=()=>download(role.value.replace(/[^a-z0-9-]+/gi,'-').slice(0,100)+'-'+base.value+'.txt',result())
  get('jobs').onchange=async e=>{
    const file=e.target.files[0]
    if(!file)return
    try{
      if(file.size>25000000)throw Error()
      const jobs=JSON.parse(await file.text())
      const rows=jobs.filter(j=>j.status==='lead_only'&&typeof j.company==='string'&&typeof j.title==='string'&&typeof j.id==='string')
        .map(j=>[j.company+' · '+j.title+' · '+j.id.slice(0,8),j.lane==='swe'?'Software':'Robotics'])
      if(!rows.length)throw Error()
      if([...versions.values()].some(v=>v.approved||Object.keys(v.picks).length||v.edited)&&!confirm('Replace this review? Download approved text first.'))return
      local=true
      populate(rows)
      get('mode').textContent=rows.length+' local roles'
    }catch{get('mode').textContent='Choose jobs.json with active leads.'}
    finally{e.target.value=''}
  }
  populate(examples)
})()
