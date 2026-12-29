'use strict';
let setup=null,manualQuestions=[],historyList=[],currentReport=null,job=null;
let checkTimer=null, visit=0, seenJob=null;
const fromAuto=mode=>mode==='codex'?'Codex CLI':'手动';
const confidence=r=>r.top?.[0]?.probability==null?'—':pct(r.top[0].probability*100);
function feedback(message=''){
  $('fpError').hidden=!message;set('fpError',message);
  if(message)$('fpError').scrollIntoView({block:'nearest'});
}
function mode(value){
  $('auto').hidden=value!=='auto';$('manual').hidden=value!=='manual';
  document.querySelectorAll('[data-mode]').forEach(b=>b.classList.toggle('active',b.dataset.mode===value));
  feedback();
}
document.querySelectorAll('[data-mode]').forEach(b=>b.onclick=()=>mode(b.dataset.mode));
function modelChanged(){
  const name=$('autoModel').value;
  const prev=$('effort').value;
  const levels=setup.models[name]||[];
  $('effort').replaceChildren(...levels.map(v=>new Option(v,v)));
  if(levels.includes(prev))$('effort').value=prev;
  $('bankWarning').hidden=setup.known.includes(name);
  set('bankWarning','参考库中没有该名称，只能查看最相似的候选。');
}
$('autoModel').onchange=modelChanged;
function form(questions){
  manualQuestions=questions;
  $('questions').replaceChildren();
  questions.forEach((q,i)=>{
    const el=document.createElement('div');
    el.innerHTML='<div class="row"><b>样本 '+(i+1)+'</b><label>目标个数<input type="number" class="count" min="292" max="332" required></label><button class="inline">复制题目</button></div><details><summary>查看题目</summary><p></p></details><textarea maxlength="20000" spellcheck="false" placeholder="粘贴第 '+(i+1)+' 份回复" aria-label="回复 '+(i+1)+'"></textarea>';
    el.querySelector('input').value=q.expected_count;
    const prompt=el.querySelector('p');prompt.textContent=q.prompt;
    el.querySelector('button').onclick=async()=>{
      try{
        await navigator.clipboard.writeText(q.prompt);
        el.querySelector('input').value=q.expected_count;
        toast('已复制第 '+(i+1)+' 题，请单开对话发送');
      }catch{
        el.querySelector('details').open=true;
        const r=document.createRange();r.selectNodeContents(prompt);
        window.getSelection().removeAllRanges();window.getSelection().addRange(r);
        toast('已选中题目，请按 Ctrl+C 复制');
      }
    };
    el.querySelector('textarea').oninput=enableManual;
    el.querySelector('input').oninput=enableManual;
    $('questions').appendChild(el);
  });
  enableManual();
}
function manualOutputs(){
  return [...$('questions').children].map(el=>({text:el.querySelector('textarea').value.trim(),expected_count:Number(el.querySelector('input').value)}));
}
function enableManual(){
  const count=manualOutputs().filter(r=>r.text).length;
  $('score').disabled=!count;
  set('score','本机分析 · '+count+'/3');
}
$('newSet').onclick=async()=>{
  if(manualOutputs().some(r=>r.text)&&!await confirmAction('更换题目？','这将清空当前输入框，已保存的历史不受影响。','换题'))return;
  try{form(await request('challenges',{}));feedback()}catch(e){feedback(e.message)}
};
$('score').onclick=async()=>{
  feedback();
  $('score').disabled=true;
  const outputs=manualOutputs(),expected=$('manualModel').value;
  try{
    const r=await request('score',{outputs,expected});
    showReport(r);await refreshHistory();
    if(r.saved)set('score','本轮已保存');
    else enableManual();
  }catch(e){feedback(e.message);enableManual()}
};
$('manualModel').onchange=enableManual;
function describe(r){
  if(r.decision==='not_model')return '数字顺序与模型样本差异较大';
  if(!r.top.length)return '有效数字不足';
  if(r.decision==='partial')return '样本未齐';
  if(!r.expected)return '未设对照';
  if(!r.in_bank)return '库外型号';
  if(r.top[0].probability==null||r.top[0].probability<0.75)return '置信度偏低';
  return r.rank===1?'首位吻合':'建议复测';
}
function showReport(r,scroll=true){
  currentReport=r;
  $('result').hidden=false;$('emptyResult').hidden=true;$('saveReport').hidden=false;
  const title=r.top.length?r.top[0].model:describe(r);
  set('resultWhen',stamp(r.when)+' · '+fromAuto(r.mode)+(r.effort?' / '+r.effort:'')+' · '+r.used+'/3 份有效 · 库 '+r.bank.slice(0,10));
  set('resultTitle',title);
  const expected=r.expected?'预期 '+r.expected+(r.rank?'（第 '+r.rank+' 名）':''):'未设置预期模型';
  set('resultLead',expected+(r.top.length?' · '+describe(r):''));
  $('ranking').replaceChildren();
  r.top.forEach((candidate,i)=>{
    const label=document.createElement('div');label.className='row';
    const name=document.createElement('span');name.textContent=(i+1)+'.  '+candidate.model;
    const val=document.createElement('b');
    val.textContent=candidate.probability==null?'得分 '+candidate.score.toFixed(2):pct(candidate.probability*100);
    label.append(name,val);$('ranking').appendChild(label);
    if(candidate.probability!=null){
      const bar=document.createElement('div');bar.className='rail';
      const fill=document.createElement('div');fill.style.width=candidate.probability*100+'%';
      bar.appendChild(fill);$('ranking').appendChild(bar);
    }
  });
  set('diagnostics',r.counts.map((c,i)=>'题 '+(i+1)+' · '+c.found+'/'+c.target+(c.valid?'':'（至少 '+c.min+'）')).join('　'));
  let hint='仅供参考。检测只覆盖这三次取样，无法验证已有对话。';
  if(r.decision==='partial')hint='当前只显示相对得分。补齐三份有效回复后才会计算库内置信度并保存。';
  else if(r.decision==='unscorable')hint='请粘贴完整数字序列。每题至少要有目标数量的 55%，不要把提示词贴入回复框。';
  else if(r.decision==='not_model')hint='请直接让模型选数字，不要使用程序生成、排序或改写结果。';
  else if(r.in_bank===false)hint='该型号不在参考库中，首位是库内最相似的候选。';
  else if(r.rank>1||r.top[0]?.probability<0.75)hint='建议保持同样的模型与推理设置，换题复测。单轮偏差不能证明模型被替换。';
  if(r.decision==='scored'&&!r.saved)hint+=' 历史写入失败，请保存 JSON。';
  set('resultHint',hint);
  if(scroll)document.querySelector('.report').scrollIntoView({block:'nearest',behavior:'smooth'});
}
function exportJson(obj,name){download(JSON.stringify(obj,null,2),'TokenLens-'+name+'.json','application/json')}
$('saveReport').onclick=()=>exportJson(currentReport,'result');
$('historyExport').onclick=()=>exportJson(historyList,'history');
$('clear').onclick=async()=>{
  if(!await confirmAction('清空指纹检测历史？','将删除本机 Token Lens 保存的全部检测摘要。无法撤销，不影响 Codex 记录。','确认清空'))return;
  try{
    await request('clear',{confirm:true});currentReport=null;
    $('result').hidden=true;$('saveReport').hidden=true;$('emptyResult').hidden=false;
    await refreshHistory();enableManual();toast('已清空检测历史');
  }catch(e){feedback(e.message)}
};
async function refreshHistory(){
  historyList=await request('history');
  const n=historyList.length;
  set('numReports',n+' 次');$('noHistory').hidden=!!n;$('historyScroll').hidden=!n;
  $('historyExport').disabled=$('clear').disabled=!n;
  $('historyRows').replaceChildren();
  for(const r of historyList){
    const tr=document.createElement('tr');
    const td=document.createElement('td'),b=document.createElement('button');
    b.textContent=stamp(r.when);td.appendChild(b);tr.appendChild(td);
    for(const v of [fromAuto(r.mode),r.expected||'—',r.effort||'—',r.top[0].model,confidence(r),describe(r)]){
      const cell=document.createElement('td');cell.textContent=v;tr.appendChild(cell);
    }
    tr.onclick=()=>showReport(r);$('historyRows').appendChild(tr);
  }
}
function displayJob(j){
  job=j;
  const running=j.phase==='running';
  $('start').hidden=!setup.cli||running;$('start').disabled=running||!setup.cli;
  $('job').hidden=!running;$('autoModel').disabled=$('effort').disabled=running;
  if(running){
    $('progress').value=j.completed;
    set('jobName',j.completed===3?'正在比对指纹':'第 '+(j.completed+1)+' / 3 题取样中');
    set('jobDetail',j.model+' · '+j.effort+' · 已用 '+Math.max(0,Math.round(Date.now()/1000-j.start))+' 秒');
  }
}
function scheduleCheck(epoch,delay){
  clearTimeout(checkTimer);
  if(epoch===visit&&!$('fingerprint').hidden)checkTimer=setTimeout(()=>checkJob(epoch),delay);
}
async function checkJob(epoch){
  if(epoch!==visit||$('fingerprint').hidden)return;
  try{
    const j=await request('job');
    if(epoch!==visit)return;
    displayJob(j);status(j.phase==='running'?'本机取样中':'本机已连接');
    if(j.phase!=='idle'&&j.phase!=='running'&&j.job!==seenJob){
      seenJob=j.job;
      if(j.phase==='done'){showReport(j.result,false);await refreshHistory()}
      else feedback(j.error);
    }
    scheduleCheck(epoch,j.phase==='running'?1200:20000);
  }catch(e){status('服务已断开，请重新打开',true);scheduleCheck(epoch,10000)}
}
$('start').onclick=async()=>{
  if(!job||job.phase==='running')return;
  const model=$('autoModel').value,effort=$('effort').value,ticket=job.ticket;
  if(!await confirmAction('确认使用 Codex 额度？',model+' · '+effort+'\n向 Codex 发送 3 道随机数字题，每题限时 5 分钟。不会把本机对话或密钥交给 Dubias。可中途停止，已发出的请求仍可能计入额度。','确认取样'))return;
  feedback();$('start').disabled=true;$('cancel').disabled=false;
  try{
    displayJob(await request('start',{model,effort,ticket,confirm:true}));
    currentReport=null;$('result').hidden=true;$('saveReport').hidden=true;$('emptyResult').hidden=false;
    scheduleCheck(visit,800);
  }catch(e){feedback(e.message);$('start').disabled=false;scheduleCheck(visit,1200)}
};
$('cancel').onclick=async()=>{
  $('cancel').disabled=true;
  try{await request('cancel',{});set('jobName','正在停止…');scheduleCheck(visit,350)}
  catch(e){feedback(e.message);$('cancel').disabled=false}
};
function leaveFingerprint(){++visit;clearTimeout(checkTimer)}
async function enterFingerprint(){
  const epoch=++visit;
  try{
    if(!setup){
      const cfg=await request('setup');
      if(epoch!==visit)return;
      setup=cfg;
      set('bankLabel','Dubias · '+setup.known.length+' 个模型 · '+setup.built.slice(0,10));
      const names=Object.keys(setup.models);
      $('autoModel').replaceChildren(...names.map(m=>new Option(m,m)));
      const primary=names.includes('gpt-6.3-astra')?'gpt-6.3-astra':names[0];
      $('autoModel').value=primary;modelChanged();
      $('manualModel').replaceChildren(new Option('不指定',''),...[...new Set([...names,...setup.known])].map(m=>new Option(m,m)));
      $('manualModel').value=primary;
      form(setup.challenges);
      if(!setup.cli){
        mode('manual');set('costNote','未发现原生 Codex CLI，请使用手动粘贴模式。');
      }
    }
    await refreshHistory();
    if(epoch!==visit)return;
    await checkJob(epoch);
    if(epoch===visit&&job?.phase==='idle'&&!currentReport&&historyList.length)showReport(historyList[0],false);
  }catch(e){feedback(e.message);status('加载失败，请重新打开',true)}
}
