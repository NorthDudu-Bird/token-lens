'use strict';
const $=id=>document.getElementById(id), set=(id,x)=>$(id).textContent=x;
const fmt=x=>x.toLocaleString('en-US');
const tidy=n=>Number(n.toFixed(2)).toString();
function short(x){
  for(const [scale,label] of [[1e9,'B'],[1e6,'M'],[1e3,'K']]){
    if(x>=scale)return tidy(x/scale)+label;
  }
  return tidy(x);
}
const pct=x=>x==null?'—':x.toFixed(2)+'%';
const clock=s=>new Date(s*1000).toLocaleTimeString('zh-CN',{hour12:false});
const stamp=iso=>new Date(iso).toLocaleString('zh-CN',{hour12:false});
const key=document.querySelector('meta[name="token-lens"]').content;
async function request(path,body){
  const cfg={headers:{'X-Token-Lens':key}};
  if(body!==undefined){
    cfg.method='POST';cfg.headers['Content-Type']='application/json';cfg.body=JSON.stringify(body);
  }
  const r=await fetch('/api/'+path,cfg);
  const data=await r.json();
  if(!r.ok)throw new Error(data.error||'本机服务没有响应。');
  return data;
}
function download(content,name,type){
  const a=document.createElement('a');
  a.href=URL.createObjectURL(new Blob([content],{type}));
  a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(a.href),3000);
}
function status(text,fail=false){
  $('state').classList.toggle('fail',fail);set('state',text);
}
let toastTimer;
function toast(message){
  clearTimeout(toastTimer);set('toast',message);$('toast').hidden=false;
  toastTimer=setTimeout(()=>$('toast').hidden=true,3000);
}
function confirmAction(title,body,verb){
  const box=$('confirm');
  if(box.open)return Promise.resolve(false);
  set('confirmTitle',title);set('confirmText',body);set('yes',verb);
  box.returnValue='no';box.showModal();$('no').focus();
  return new Promise(resolve=>{
    box.onclose=()=>resolve(box.returnValue==='yes');
    $('yes').onclick=()=>box.close('yes');$('no').onclick=()=>box.close('no');
  });
}
function vals([i,c,o,r,k]){return [i,c,o,r,k,i+o,i-c,i?100*c/i:null]}
let data=null,nDays=7,all=[],timer=null,renderedRows='',busy=false;
function plot(id,values,labels,tips,isPct=false){
  const box=$(id), w=box.clientWidth,h=box.clientHeight-35,x0=52,W=w-x0-15;
  if(W<1)return;
  const bar=id==='trend',m=values.length,step=W/(bar?m:m-1);
  const peak=Math.max(1,...values.filter(x=>x!=null)), mag=10**Math.floor(Math.log10(peak/4));
  const interval=[1,1.25,1.5,2,2.5,3,4,5,6,8,10].map(x=>x*mag).find(x=>x>=peak/4)||peak/4;
  const max=isPct?100:4*interval, y=v=>10+h*(1-v/max), x=i=>x0+step*(i+(bar?0.5:0));
  let svg='';
  for(let i=0;i<=4;i++){
    const v=max*i/4;
    svg+='<path d="M'+x0+' '+y(v)+'h'+W+'" stroke="#e2e9f2" stroke-dasharray="3 3"/><text x="'+(x0-9)+'" y="'+(y(v)+4)+'" text-anchor="end">'+(isPct?v+'%':short(v))+'</text>';
  }
  if(!bar){
    const pts=values.map((v,i)=>x(i)+','+y(v)).join(' ');
    svg+='<defs><linearGradient id="fade" x2="0" y2="1"><stop stop-color="#12a58d" stop-opacity=".24"/><stop offset="1" stop-color="#12a58d" stop-opacity="0"/></linearGradient></defs><polygon points="'+x0+','+y(0)+' '+pts+' '+x(m-1)+','+y(0)+'" fill="url(#fade)"/><polyline points="'+pts+'" fill="none" stroke="#06957f" stroke-width="2.2" stroke-linejoin="round"/><circle cx="'+x(m-1)+'" cy="'+y(values.at(-1))+'" r="4" fill="#058975"/>';
  }
  const gap=bar?Math.ceil(m/Math.max(2,Math.floor(W/48))):60;
  values.forEach((v,i)=>{
    const bw=Math.min(50,step*.66),bh=v>0?Math.max(2,y(0)-y(v)):0;
    if(bar)svg+='<rect x="'+(x(i)-bw/2)+'" y="'+(y(0)-bh)+'" width="'+bw+'" height="'+bh+'" rx="'+Math.min(5,bw/4,bh/3)+'" fill="'+(i===m-1?'#3158d9':'#a2b7fa')+'"/>';
    if((m-1-i)%gap===0)svg+='<text x="'+x(i)+'" y="'+(h+30)+'" text-anchor="'+(i===m-1&&step<34?'end':'middle')+'">'+labels[i]+'</text>';
    svg+='<rect class="hit" data-i="'+i+'" x="'+(x(i)-step/2)+'" y="0" width="'+step+'" height="'+(h+14)+'" fill="transparent"/>';
  });
  box.innerHTML='<svg>'+svg+'</svg>';
  box.onpointermove=e=>{
    const t=$('tip'),i=e.target.dataset.i;t.hidden=i==null;
    if(!t.hidden){t.textContent=tips[i];t.style.left=Math.min(innerWidth-t.offsetWidth-8,e.clientX+12)+'px';t.style.top=Math.max(5,e.clientY-t.offsetHeight-10)+'px'}
  };
  box.onpointerleave=()=>$('tip').hidden=true;
}
function drawPlots(){
  if(!data||$('usage').hidden)return;
  const {today,days,rates,latest,now}=data;
  const dates=Array.from({length:nDays},(_,i)=>new Date(Date.parse(today)-(nDays-1-i)*86400000).toISOString().slice(0,10));
  const arr=dates.map(d=>vals(days[d]||[0,0,0,0,0])),metric=+$('metric').value,vs=arr.map(a=>a[metric]),name=$('metric').selectedOptions[0].textContent;
  plot('trend',vs,dates.map(d=>d.slice(5).replace('-','/')),dates.map((d,i)=>d+'\n'+name+'  '+(metric===7?pct(vs[i]):fmt(vs[i]))),metric===7);
  const sum=k=>arr.reduce((s,a)=>s+a[k],0);
  set('sum',nDays+' 天'+(metric===7?'加权命中率 '+pct(sum(0)?100*sum(1)/sum(0):null):'合计 '+fmt(sum(metric))+' tokens'));
  const stamps=rates.map((v,i)=>clock(now-(rates.length-1-i)*5));
  plot('line',rates,stamps.map(s=>s.slice(0,5)),rates.map((v,i)=>stamps[i]+'  '+v.toFixed(2)+' tok/s'));
  set('last','峰值 '+Math.max(...rates).toFixed(2)+' tok/s  ·  最近记录 '+(latest?stamp(latest*1000):'暂无'));
}
function speed(){
  if(!data)return;
  const item=data.estimates[$('speedModel').value];
  set('estSpeed',item?item.speed.toFixed(2)+' tok/s':'—');
  set('estFirst',item?item.ttft.toFixed(2)+' 秒':'—');
  set('sampleCount',item?'近 7 天 · '+item.n+' 个单请求回合 · 输出 ≥ 100 tokens':'近 7 天暂无符合条件的单请求回合');
}
function draw(){
  const {today,days,files,latest_model,latest_effort,estimates,active}=data;
  const cur=vals(days[today]||[0,0,0,0,0]);
  set('summary',today+'  ·  '+files+' 份本机日志  ·  近 60 秒 '+active+' 个活跃会话');
  set('latestModel',latest_model?'最近记录  ·  '+latest_model+(latest_effort?'  /  '+latest_effort:''):'暂无模型记录');
  set('date',today.slice(5).replace('-','/'));set('total',short(cur[5]));set('raw',fmt(cur[5])+' tokens');
  set('out',short(cur[2]));set('reason','含推理 '+fmt(cur[3]));set('cache',pct(cur[7]));
  set('saved','命中 '+short(cur[1])+' / '+short(cur[0]));set('speed',data.rates.at(-1).toFixed(2));
  const select=$('speedModel'), names=Object.keys(estimates).sort();
  if(select.dataset.names!==names.join('|')){
    const previous=select.value;
    select.dataset.names=names.join('|');select.replaceChildren(...names.map(m=>new Option(m,m)));
    select.hidden=!names.length;
    if(names.includes(previous))select.value=previous;
    else if(names.includes(latest_model))select.value=latest_model;
  }
  drawPlots();speed();
  const key=JSON.stringify(days);
  if(key!==renderedRows){
    renderedRows=key;
    all=Object.keys(days).sort().reverse().map(d=>{const a=vals(days[d]);return [d,a[5],a[0],a[1],a[6],pct(a[7]),a[2],a[3],a[4]]});
    $('rows').innerHTML=all.length?all.map(row=>'<tr>'+row.map(v=>'<td>'+fmt(v)+'</td>').join('')+'</tr>').join(''):'<tr><td colspan="9">暂无可用的用量记录</td></tr>';
  }
  $('export').disabled=!all.length;
  set('info','统计说明  ·  跳过 '+fmt(data.duplicates)+' 条重复记录，排除 '+data.inherited+' 次继承的累计量');
  set('warn',data.skipped||data.bad?'有 '+data.skipped+' 个文件、'+data.bad+' 条记录未能读取，统计可能不完整。':'');
}
$('metric').onchange=drawPlots;window.addEventListener('resize',drawPlots);
$('speedModel').onchange=speed;
document.querySelectorAll('[data-n]').forEach(b=>b.onclick=()=>{
  nDays=+b.dataset.n;document.querySelectorAll('[data-n]').forEach(a=>a.classList.toggle('active',a===b));drawPlots();
});
$('export').onclick=()=>{
  if(!data)return;
  const csv=[[...document.querySelectorAll('#daily th')].map(t=>t.textContent),...all].map(r=>r.join(',')).join('\r\n');
  download('\ufeff'+csv,'Codex-'+data.today+'.csv','text/csv;charset=utf-8');
};
async function tick(){
  if(busy||$('usage').hidden)return;
  busy=true;
  try{
    data=await request('usage');
    if(!$('usage').hidden){draw();status('本机同步 '+clock(data.now))}
  }catch(e){if(!$('usage').hidden)status('同步失败，请重新打开',true)}
  finally{busy=false;clearTimeout(timer);if(!$('usage').hidden)timer=setTimeout(tick,5000)}
}
function route(){
  const fp=location.hash==='#fingerprint';
  $('usage').hidden=fp;$('fingerprint').hidden=!fp;$('tip').hidden=true;
  $('usage-link').classList.toggle('selected',!fp);$('fingerprint-link').classList.toggle('selected',fp);
  document.title='Token Lens · '+(fp?'模型指纹':'Codex 用量');
  set('footerNote',fp?'评分使用本机参考库 · 自动取样需访问 Codex':'每 5 秒自动更新 · 关闭页面约 5 分钟后退出');
  clearTimeout(timer);
  if(fp){status('加载本机参考库');enterFingerprint()}
  else{leaveFingerprint();if(data)draw();tick()}
  window.scrollTo(0,0);
}
window.addEventListener('hashchange',route);
window.addEventListener('DOMContentLoaded',route);
