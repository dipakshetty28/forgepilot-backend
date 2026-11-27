'use strict';
const el=id=>document.getElementById(id);
const encode=s=>String(s??'').replace(/[&<>"']/g,m=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[m]));
let configuration={mode:'demo',authenticated:false,engine:'loading'};
let chosen=null, jobs=[], projects=[], selectedProjectId=null;
let key=sessionStorage.getItem('forgepilot_api_key')||'';
function notify(message){const t=el('toast');t.textContent=message;t.classList.add('visible');clearTimeout(notify.timeout);notify.timeout=setTimeout(()=>t.classList.remove('visible'),4000);}
async function api(path,method='GET',data=null){
  const headers={'Accept':'application/json'};
  if(key)headers['X-App-Key']=key;
  if(data!==null)headers['Content-Type']='application/json';
  const res=await fetch(path,{method,headers,body:data===null?undefined:JSON.stringify(data),cache:'no-store'});
  const json=await res.json().catch(()=>({detail:'Invalid server response'}));
  if(!res.ok)throw new Error(typeof json.detail==='string'?json.detail:'HTTP '+res.status);
  return json;
}
const prettyTime=v=>{if(!v)return'';const d=new Date(v);return Number.isNaN(d.getTime())?v:d.toLocaleString();};
function pill(status){return `<span class="pill ${encode(status)}">${encode(String(status).replaceAll('_',' '))}</span>`;}
async function refresh(){
  try{const result=await api('/api/jobs');jobs=result.jobs||[];
    el('stat-total').textContent=jobs.length;
    el('stat-pending').textContent=jobs.filter(j=>j.status==='awaiting_approval').length;
    el('stat-completed').textContent=jobs.filter(j=>['completed','published'].includes(j.status)).length;
    if(!jobs.length){el('run-list').innerHTML='<div class="empty">No tasks yet. Start with a small change and review the proposal here.</div>';return;}
    el('run-list').innerHTML=jobs.map(j=>`<button class="run-row" data-job="${encode(j.id)}"><div><span class="run-title">${encode(j.task.title)}</span><span class="run-meta">${encode(j.task.repo)} · ${encode(prettyTime(j.created_at))} · ID ${encode(j.id.slice(0,10))}</span></div>${pill(j.status)}</button>`).join('');
    document.querySelectorAll('[data-job]').forEach(b=>b.addEventListener('click',()=>openJob(b.dataset.job)));
  }catch(e){el('run-list').textContent=e.message;notify(e.message);}
}
function list(items){return `<ul>${(items||[]).map(t=>`<li>${encode(t)}</li>`).join('')}</ul>`;}
function detailMarkup(job){
  const s=job.state||{},review=s.audit||{},checks=s.checks||{},plan=s.plan||{};
  const planContent=plan.objective?`<div class="detail-grid"><div class="detail-card"><h4>Implementation plan</h4><p>${encode(plan.objective)}</p>${list(plan.steps)}</div><div class="detail-card"><h4>Validation &amp; risks</h4><b>Validation</b>${list(plan.validation)}<b>Risks</b>${list(plan.risks)}</div></div>`:'<p>Structured plan not available.</p>';
  const reviewHtml=review.file_count!==undefined?`<p class="result-message">Code review: <b>${review.passed?'Passed':'Needs attention'}</b> · ${review.file_count} proposed file(s) ${review.errors?.length?'· '+encode(review.errors.join(' | ')):''}</p>`:'';
  const diffHtml=review.diff?`<h3 class="detail-subheading">Proposed changes</h3><pre class="diff" id="diff-text">${encode(review.diff)}</pre>`:'';
  const testHtml=checks.reason?`<h3 class="detail-subheading">Checks</h3><p class="result-message"><b>${checks.executed?'Tests executed':'Tests not run — syntax checks only'}</b> · ${encode(checks.reason)}</p>${checks.output?`<pre class="diff">${encode(checks.output)}</pre>`:''}`:'';
  const approveHtml=job.status==='awaiting_approval'?`<div class="decision-area"><button class="btn primary" id="approve-btn">Approve these changes</button><button class="btn danger" id="reject-btn">Reject changes</button></div>`:'';
  const prHtml=s.pr_url?`<p class="result-message">Draft pull request: <a href="${encode(s.pr_url)}" target="_blank" rel="noopener noreferrer">${encode(s.pr_url)}</a></p>`:'';
  const errHtml=s.error?`<p class="result-message">Error: ${encode(s.error)}</p>`:'';
  const notice=job.status==='awaiting_approval'?'<p class="result-message">Execution is paused at a human approval checkpoint. No code has been executed or published.</p>':'';
  const timeline=`<h3 class="detail-subheading">Activity log</h3><div class="timeline">${(job.events||[]).map(e=>{const message=!checks.executed && e.message==='Tests passed; PR publication not requested'?'Proposal approved. Tests were not run; no pull request was requested.':e.message;return `<div class="timeline-item"><strong>${encode(e.type)}</strong>${encode(message)}</div>`}).join('')}</div>`;
  const changes=s.changes?.edits||[];
  const changesHtml=changes.length?`<h3 class="detail-subheading">Files included</h3><div class="timeline">${changes.map(c=>`<div class="timeline-item"><strong>${encode(c.path)}</strong>${encode(c.reason)}</div>`).join('')}</div>`:'';
  return `${pill(job.status)}${notice}<h3 class="detail-subheading">The plan</h3>${planContent}${changesHtml}${reviewHtml}${diffHtml}${approveHtml}${testHtml}${prHtml}${errHtml}${timeline}`;
}
async function openJob(id){
 try{chosen=await api(`/api/jobs/${encodeURIComponent(id)}`);el('run-detail').classList.remove('hidden');el('detail-title').textContent=chosen.task.title;el('detail-id').textContent=chosen.task.repo+' · '+chosen.id;el('detail-body').innerHTML=detailMarkup(chosen);
  const a=el('approve-btn'),r=el('reject-btn');if(a)a.addEventListener('click',()=>approve(true));if(r)r.addEventListener('click',()=>approve(false));
  el('run-detail').scrollIntoView({behavior:'smooth',block:'start'});
 }catch(e){notify(e.message);}
}
async function approve(approved){
 if(!chosen)return;
 if(approved&&!confirm('Approve these exact changes? The next step may run checks and, if you requested it, create a draft pull request on GitHub.'))return;
 try{const id=chosen.id;const response=await api(`/api/jobs/${id}/approval`,'POST',{approved});chosen=response;await refresh();await openJob(id);notify(`Decision recorded: ${response.status}`);}catch(e){notify(e.message);}
}
async function createTask(e){
 e.preventDefault();const submit=el('run-btn');submit.disabled=true;el('submit-message').textContent='Working on a proposal. This can take a little while…';
 try{const title=el('title').value.trim(),instruction=el('instruction').value.trim(),repo=el('repo').value.trim(),project_id=el('project-selector').value,paths=el('paths').value.split(',').map(x=>x.trim()).filter(Boolean);
  const response=await api('/api/jobs','POST',{title,instruction,repo,project_id,paths,publish_pr:el('publish_pr').checked});
  el('submit-message').textContent=response.status==='awaiting_approval'?'Proposal ready. Take a look at the diff before approving.':'Run returned status: '+response.status;
  await refresh();await openJob(response.id);notify('Proposal ready for review.');
 }catch(err){el('submit-message').textContent=err.message;notify(err.message);}finally{submit.disabled=false;}
}

function pickProject(id, resetFields=true){
 const p=projects.find(x=>x.id===id);if(!p)return;
 selectedProjectId=p.id;el('project-selector').value=p.id;el('repo').value=p.repo;
 el('selected-project-meta').textContent=`${p.name} · base ${p.base_branch} · ${p.repo}`;
 if(resetFields){el('paths').value=p.repo==='demo/calculator'?'calculator.py':'';el('files-list').classList.add('hidden');}
 document.querySelectorAll('[data-project]').forEach(b=>b.classList.toggle('selected',b.dataset.project===p.id));
}
async function loadProjects(){
 try{
   const result=await api('/api/projects');projects=result.projects||[];
   const desired=configuration.mode==='demo'?'demo/calculator':(configuration.default_repo||'').toLowerCase();const first=projects.find(p=>p.repo.toLowerCase()===desired)||projects[0];
   el('project-grid').innerHTML=projects.map(p=>`<button type="button" data-project="${encode(p.id)}" class="project-card"><strong>${encode(p.name)}</strong><span class="repo-slug">${encode(p.repo)}</span><span class="repo-branch">BASE · ${encode(p.base_branch)}</span><span class="repo-description">${encode(p.description||'Connected GitHub repository')}</span></button>`).join('')||'<p>No projects registered.</p>';
   el('project-selector').innerHTML=projects.map(p=>`<option value="${encode(p.id)}">${encode(p.name)} · ${encode(p.repo)} · ${encode(p.base_branch)}</option>`).join('');
   document.querySelectorAll('[data-project]').forEach(b=>b.addEventListener('click',()=>{pickProject(b.dataset.project);el('create').scrollIntoView({behavior:'smooth'});}));
   pickProject(projects.some(p=>p.id===selectedProjectId)?selectedProjectId:(first?.id||''),false);
   if(!selectedProjectId&&first)pickProject(first.id);
 }catch(e){el('project-grid').textContent=e.message;notify(e.message)}
}
async function addProject(e){
 e.preventDefault();const btn=el('add-project-btn');btn.disabled=true;el('project-status').textContent='Checking repository...';
 try{
   const name=el('project-name').value.trim(),repo=el('project-repo').value.trim(),base_branch=el('project-branch').value.trim(),description=el('project-description').value.trim();
   let project;
   if(el('create-github-repo').checked){
      const [owner,repository_name]=repo.split('/');
      const isPrivate=!el('make-repo-public').checked;
      if(!confirm(`CREATE a ${isPrivate?'PRIVATE':'PUBLIC'} GitHub repository ${repo}? This action writes to GitHub and may not be automatically reversible.`)){return}
      project=await api('/api/projects/new-repository','POST',{name,owner,repository_name,base_branch,description,private:isPrivate});
   }else{
      project=await api('/api/projects','POST',{name,repo,base_branch,description});
   }
   await loadProjects();pickProject(project.id);el('add-project').open=false;el('project-form').reset();notify('Project registered: '+project.name);
 }catch(ex){el('project-status').textContent=ex.message;notify(ex.message)}finally{btn.disabled=false}
}
async function browseFiles(){
 const project_id=el('project-selector').value;const box=el('files-list');
 if(configuration.mode!=='live'){notify('MCP file browsing requires RUN_MODE=live');return}
 el('files-status').textContent='Reading GitHub MCP tree...';
 try{const r=await api('/api/github/files?project_id='+encodeURIComponent(project_id));
  box.classList.remove('hidden');box.innerHTML=(r.files||[]).map(p=>`<button type="button" title="Add path to selection" data-path="${encode(p)}">${encode(p)}</button>`).join('');
  box.querySelectorAll('[data-path]').forEach(btn=>btn.addEventListener('click',()=>{let paths=el('paths').value.split(',').map(p=>p.trim()).filter(Boolean);if(!paths.includes(btn.dataset.path))paths.push(btn.dataset.path);el('paths').value=paths.join(', ');notify('Selected file: '+btn.dataset.path)}));
  el('files-status').textContent=`${r.files.length} files found on ${r.base_branch}. Click to include in task.`;
 }catch(e){el('files-status').textContent=e.message;notify(e.message)}
}
function promptKey(){const d=el('key-dialog');el('access-key-input').value=key;d.showModal();el('access-key-input').focus();}
function saveKey(e){e.preventDefault();key=el('access-key-input').value.trim();if(key)sessionStorage.setItem('forgepilot_api_key',key);else sessionStorage.removeItem('forgepilot_api_key');el('key-dialog').close();notify(key?'Access key saved for this tab':'Access key cleared');loadProjects();refresh();}
function clearKey(){el('access-key-input').value='';key='';sessionStorage.removeItem('forgepilot_api_key');el('key-dialog').close();notify('Access key cleared');loadProjects();refresh();}
function exportChosen(){if(!chosen){notify('Open a run first.');return;}const blob=new Blob([JSON.stringify(chosen,null,2)],{type:'application/json'}),url=URL.createObjectURL(blob),link=document.createElement('a');link.href=url;link.download=`forgepilot-${chosen.id.slice(0,10)}.json`;link.click();setTimeout(()=>URL.revokeObjectURL(url),400);}
function setupNav(){const toggle=el('toggle-menu');toggle.addEventListener('click',()=>{const open=el('sidebar').classList.toggle('open');toggle.setAttribute('aria-expanded',String(open));});document.querySelectorAll('.nav-item').forEach(a=>a.addEventListener('click',()=>{document.querySelectorAll('.nav-item').forEach(x=>x.classList.toggle('selected',x===a));el('sidebar').classList.remove('open');toggle.setAttribute('aria-expanded','false');}));}
async function init(){
 setupNav();el('task-form').addEventListener('submit',createTask);el('project-form').addEventListener('submit',addProject);el('project-selector').addEventListener('change',e=>pickProject(e.target.value));el('browse-files-btn').addEventListener('click',browseFiles);el('create-github-repo').addEventListener('change',e=>{el('new-repo-public-row').style.display=e.target.checked?'flex':'none';el('project-add-help').textContent=e.target.checked?'This is a real GitHub write. Private by default; GitHub MCP must support repository creation and your token must have permission.':'Linking an existing repo checks read-only GitHub MCP access.'});el('settings-btn').addEventListener('click',promptKey);el('key-form').addEventListener('submit',saveKey);el('cancel-key').addEventListener('click',()=>el('key-dialog').close());el('clear-key').addEventListener('click',clearKey);el('refresh-btn').addEventListener('click',refresh);el('export-btn').addEventListener('click',exportChosen);
 try{configuration=await api('/api/config');el('mode-chip').textContent=configuration.mode==='live'?'Live · GitHub MCP':'Demo mode';
  if(configuration.mode==='live'){el('mode-notice').innerHTML='<strong>Connected to GitHub.</strong><span>You can propose changes to an allowed repository. Publishing a draft PR is always a separate choice.</span>';el('paths').value='';el('title').value='Improve a Nexterview endpoint safely';el('instruction').value='Review the selected Nexterview source file and make one targeted improvement while preserving the current API contract. Provide clear validation steps.';}
  if(configuration.engine!=='langgraph+sqlite'){el('mode-notice').innerHTML+='<span>Running in offline workflow mode. Install the complete dependencies to enable LangGraph checkpoints.</span>';}
  if(configuration.authenticated&&!key)notify('Enter your workspace access key to continue.');
 }catch(e){notify('Runtime configuration failed: '+e.message)}
 await loadProjects();await refresh();
}
window.addEventListener('DOMContentLoaded',init);
