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
  async function digest(bytes){
    const hash=await crypto.subtle.digest('SHA-256',bytes)
    return Array.from(new Uint8Array(hash),n=>n.toString(16).padStart(2,'0')).join('')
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
      local&&!state.pdf?'Choose a base PDF before approval.':
      remaining?remaining+' of '+state.changes.length+' changes left':state.before.length?'Ready for review':'Add your résumé text to begin.'
    get('source').hidden=!local||!get('editor').hidden
    get('fingerprint').textContent=state.notice||(state.pdf?
      state.pdf.name+' · SHA-256 '+state.pdf.hash.slice(0,12):'Select the original PDF to approve this version. Only its fingerprint is saved.')
    get('approve').hidden=local&&!!state.approved
    get('record').hidden=!local||!state.approved
    get('approve').disabled=(local&&!state.pdf)||!!remaining||!state.before.length||state.approved||!result().trim()
    get('export').hidden=!state.approved
    get('archive').hidden=!local||!state.approved
    get('commands').textContent='python scripts/muse.py review --file review.json\npython scripts/muse.py history --job '+state.id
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
    const id=role.selectedOptions[0].dataset.id
    const key=id+'-'+base.value
    if(!versions.has(key)){
      const data=local?[]:bullets[base.value]
      const before=data.map(x=>x[0]),after=data.map(x=>x[1])
      if(!local){
        before.unshift('Engineering student seeking an internship.')
        after.unshift('Engineering student interested in '+examples[role.selectedIndex][2]+'.')
      }
      versions.set(key,{id,variant:base.value==='Software'?'swe':'robotics',before,after,picks:{}})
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
    role.replaceChildren(...rows.map(([title,variant,id],index)=>{
      const option=new Option(title,title)
      option.dataset.id=id||String(index)
      option.dataset.variant=variant
      return option
    }))
    versions.clear()
    role.onchange()
  }
  function editing(active){
    get('editor').hidden=!active
    get('source').hidden=active||!local
    get('archive').hidden=active||!local||!state.approved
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
  get('pdf').onchange=async e=>{
    const file=e.target.files[0], version=state
    if(!file)return
    e.target.value=''
    const previous=version.pdf
    version.pdf=null
    version.approved=false
    version.notice='Checking PDF…'
    e.target.disabled=true
    progress()
    try{
      if(file.size>25000000||await file.slice(0,5).text()!=='%PDF-')throw Error()
      const hash=await digest(await file.arrayBuffer())
      if(previous?.hash!==hash)version.picks={}
      version.pdf={name:file.name,hash}
      version.notice=''
    }catch{
      version.picks={}
      version.notice='Choose a readable PDF under 25 MB. Use HTTPS or the offline page.'
    }finally{
      e.target.disabled=false
      if(state===version)render()
    }
  }
  get('approve').onclick=()=>{state.approved=new Date().toISOString();progress()}
  get('record').onclick=async()=>{
    const {id,variant,pdf,approved}=state, text=result()
    const payload=[id,variant,pdf.hash,approved,text]
    const checksum=await digest(new TextEncoder().encode(JSON.stringify(payload)))
    if(state.id!==id||state.variant!==variant||state.approved!==approved)return
    download('relay-'+id+'-'+checksum.slice(0,8)+'.json',JSON.stringify({
      job_id:id,variant,pdf_sha256:pdf.hash,approved_at:approved,text,checksum
    },null,2))
  }
  get('export').onclick=()=>download(role.value.replace(/[^a-z0-9-]+/gi,'-').slice(0,100)+'-'+base.value+'.txt',result())
  get('jobs').onchange=async e=>{
    const file=e.target.files[0]
    if(!file)return
    try{
      if(file.size>25000000)throw Error()
      const jobs=JSON.parse(await file.text())
      const rows=jobs.filter(j=>j.status==='lead_only'&&typeof j.company==='string'&&typeof j.title==='string'&&typeof j.id==='string'&&/^[a-f0-9]{24}$/.test(j.id))
        .map(j=>[j.company+' · '+j.title+' · '+j.id,j.lane==='swe'?'Software':'Robotics',j.id])
      if(!rows.length||new Set(rows.map(row=>row[2])).size!==rows.length)throw Error()
      if([...versions.values()].some(v=>v.approved||Object.keys(v.picks).length||v.edited)&&!confirm('Replace this review? Download approved text first.'))return
      local=true
      populate(rows)
      get('mode').textContent=rows.length+(rows.length===1?' local role':' local roles')
    }catch{get('mode').textContent='Choose jobs.json with active leads.'}
    finally{e.target.value=''}
  }
  populate(examples)
})()
