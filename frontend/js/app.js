/* app.js - shared core, loaded on every page.
   Data flow:  page script -> api(path) -> FastAPI backend (Kaggle CSV + live APIs)
                                        -> if unreachable: js/sample.js (data/kaggle/launches.json if present, else data/sample/*)
   No page contains a hard-coded number: every value is filled from api(). */
const CFG={MODE:'auto',API:'/api'};   // 'auto' = backend if reachable else sample | 'sample' = never call backend | 'api' = backend only
const $=(s,r=document)=>r.querySelector(s),$$=(s,r=document)=>[...r.querySelectorAll(s)];
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const num=n=>Number(n).toLocaleString(),pct=(x,d=1)=>(x*100).toFixed(d)+'%';
const dash=v=>v==null||v===''?'—':esc(v);
const qs=o=>new URLSearchParams(Object.entries(o).filter(([,v])=>v!==''&&v!=null)).toString();
const debounce=(f,ms=250)=>{let t;return(...a)=>{clearTimeout(t);t=setTimeout(()=>f(...a),ms)}};
const COL={cy:'#22D3EE',vi:'#8B5CF6',ok:'#22C55E',er:'#EF4444',wa:'#F59E0B',mu:'#94A3B8'};
const PAGES={};
const NAV=[['index.html','Home','home','home','Home'],['explorer.html','Global Explorer','explorer','travel_explore','Explore'],['compare.html','Compare','compare','compare_arrows','Compare'],['predict.html','Predict','predict','speed','Predict'],['spacex.html','SpaceX','spacex','flight_takeoff','SpaceX'],['launches.html','Next Launches','launches','schedule','Launches'],['today.html','Space Today','today','satellite_alt','Today'],['performance.html','Performance','performance','analytics','Model'],['about.html','About','about','dns','About']];

/* ---------- data access ---------- */
let BACKEND=null;
async function probe(){
  if(BACKEND!==null)return BACKEND;
  if(CFG.MODE==='sample')return BACKEND=false;
  try{const r=await fetch(CFG.API+'/health',{cache:'no-store'});BACKEND=r.ok&&(r.headers.get('content-type')||'').includes('json')}catch{BACKEND=false}
  return BACKEND;
}
/* api(path, body?) -> {data, meta}. Never throws. POST when body given. */
async function api(path,body){
  if(await probe()){
    try{
      const r=await fetch(CFG.API+path,body?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)}:{});
      if(!r.ok)throw new Error('HTTP '+r.status);
      return await r.json();
    }catch(e){if(CFG.MODE==='api'){toast('Could not load '+path.split('?')[0],'er');return{data:null,meta:{source:'error',note:e.message}}}}
  }
  try{
    if(typeof SAMPLE==='undefined')throw new Error('sample.js not loaded');
    const r=await SAMPLE.get(path,body);
    return r;
  }catch(e){toast('Could not load '+path.split('?')[0],'er');return{data:null,meta:{source:'error',note:e.message}}}
}
const dataMode=()=>BACKEND?'backend':(typeof SAMPLE!=='undefined'&&SAMPLE.source()==='kaggle'?'kaggle':'sample');
let _sum;const summary=()=>_sum||(_sum=api('/stats/summary'));

/* ---------- small UI kit (Stitch "Orbital Telemetry" components) ---------- */
const PILL='inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full bg-surface-container border font-mono text-mono-sm shrink-0';
const ageTxt=s=>{const t=Math.round(s||0);if(t<60)return t+' s ago';const m=Math.round(t/60);return m<90?m+' min ago':Math.round(m/60)+' h ago'};
function badge(m){
  const s=m&&m.source;
  const [bd,dot,t,pulse]=s==='live'?['border-success/40 text-success','bg-success','Live',1]:s==='cache'?['border-warning/40 text-warning','bg-warning','Cached '+ageTxt(m.age_seconds)]:s==='snapshot'?['border-outline text-on-surface-variant','bg-on-surface-variant','Snapshot']:['border-error/40 text-error','bg-error','Unavailable'];
  return `<span role="status" class="${PILL} ${bd}"><span class="w-2 h-2 rounded-full ${dot} ${pulse?'animate-pulse':''}" aria-hidden="true"></span>${t}</span>`;
}
const setBadge=(id,m,extra='')=>{const e=$(`[data-b="${id}"]`);if(e)e.innerHTML=extra+badge(m)};
const skel=(h=120)=>`<div class="animate-pulse rounded-md bg-surface-container" style="height:${h}px"></div>`;
const unavailable=(msg="Couldn't load this data.")=>`<div class="flex flex-col items-center justify-center py-8 gap-3 text-center"><p class="font-body text-body-md text-warning">${msg}</p><button type="button" onclick="location.reload()" class="px-4 py-2 rounded-md bg-surface-container border border-warning/40 text-warning font-label text-label-md">Retry</button></div>`;
const emptyState=(msg='No launches match these filters',btn='')=>`<div class="flex flex-col items-center justify-center py-8 gap-3 text-center"><p class="font-body text-body-md text-on-surface-variant">${msg}</p>${btn}</div>`;
const eyebrow=t=>`<span class="font-mono text-mono-sm text-primary uppercase">${t}</span>`;
const grad=t=>`<span class="bg-gradient-to-r from-primary to-secondary bg-clip-text text-transparent">${t}</span>`;
const head=(eye,a,b,desc,right='')=>`<section class="flex flex-col md:flex-row md:items-end justify-between gap-gutter-md bg-deep-space/80 rounded-lg p-gutter-sm">
  <div>${eyebrow(eye)}<h1 class="font-display text-display-md-mobile md:text-display-md text-on-surface mt-1">${a} ${grad(b)}</h1><p class="font-body text-body-md text-on-surface-variant mt-1 max-w-prose">${desc}</p></div>
  <div class="flex flex-wrap items-center gap-gutter-sm shrink-0"><span data-slot="through" class="inline-flex items-center px-gutter-sm py-gutter-xs rounded-full bg-surface-container border border-primary/40 text-primary font-mono text-mono-sm">Loading…</span>${right}</div></section>`;
/* panel(): glass card with eyebrow/title header and a data-b slot that receives the source badge */
const panel=({eye='',title,id='',cls='',hud=false,right='',body=''})=>`<article class="glass-card ${hud?'hud-brackets ':''}rounded-lg p-gutter-md md:p-gutter-lg flex flex-col gap-gutter-md ${cls}">
  <header class="flex flex-wrap items-start justify-between gap-gutter-sm"><div>${eye?eyebrow(eye)+'<br>':''}<h2 class="font-headline text-headline-sm text-on-surface">${title}</h2></div><div class="flex items-center gap-2 flex-wrap">${right}${id?`<span data-b="${id}"></span>`:''}</div></header>${body}</article>`;
const tile=(k,v,c='text-on-surface')=>`<div class="bg-surface-container/70 border border-outline-variant p-2 rounded-DEFAULT min-w-0"><div class="font-mono text-mono-sm text-on-surface-variant uppercase">${k}</div><div class="font-mono text-mono-md ${c} mt-0.5 tabular-nums truncate">${v}</div></div>`;
const statusPill=s=>{const c=/^(go|success|active)$/i.test(s)?'border-success/40 text-success':/fail/i.test(s)?'border-error/40 text-error':'border-warning/40 text-warning';return `<span class="inline-flex items-center px-2.5 py-0.5 rounded-full bg-surface-container border ${c} font-mono text-mono-sm shrink-0">${dash(s)}</span>`};
const BARC=['bg-primary','bg-secondary','bg-warning','bg-success'];
/* hbars([{label,value,sub}]) - Stitch progress-bar list (rockets, countries, feature importance) */
const hbars=(a,{fmt=num,color}={})=>{const mx=Math.max(...a.map(x=>x.value),1e-9);return `<div class="flex flex-col gap-gutter-sm">${a.map((x,i)=>`<div class="flex flex-col gap-1"><div class="flex justify-between gap-3 font-mono text-mono-sm"><span class="truncate">${esc(x.label)}</span><span class="text-primary tabular-nums shrink-0">${fmt(x.value)}${x.sub?` <span class="text-on-surface-variant">${esc(x.sub)}</span>`:''}</span></div><div class="h-2 rounded-full bg-surface-container"><div class="h-2 rounded-full ${color||BARC[i%4]}" style="width:${Math.max(2,x.value/mx*100).toFixed(1)}%"></div></div></div>`).join('')}</div>`};
/* table(cols:[[header,fn(row),'r'?]], rows) - fn returns HTML, so wrap any API text in esc() */
const table=(cols,rows)=>`<div class="overflow-x-auto border border-outline-variant rounded-md"><table class="w-full text-left border-collapse"><thead class="bg-surface-container text-on-surface-variant font-mono text-mono-sm uppercase border-b border-outline-variant"><tr>${cols.map(c=>`<th class="py-3 px-4 whitespace-nowrap ${c[2]==='r'?'text-right':''}">${c[0]}</th>`).join('')}</tr></thead><tbody class="divide-y divide-outline-variant/60 font-mono text-mono-sm">${rows.map(r=>`<tr class="hover:bg-surface-container/40">${cols.map(c=>`<td class="py-3 px-4 whitespace-nowrap ${c[2]==='r'?'text-right tabular-nums':''}">${c[1](r)}</td>`).join('')}</tr>`).join('')||`<tr><td colspan="99" class="py-6 px-4 text-center text-on-surface-variant">No data</td></tr>`}</tbody></table></div>`;
const opts=(a,all)=>(all?`<option value="">${all}</option>`:'')+a.map(x=>`<option>${esc(x)}</option>`).join('');
const FIELD='bg-surface-container border border-outline rounded-DEFAULT px-gutter-sm py-2 font-mono text-mono-md text-on-surface focus:border-primary focus:ring-primary w-full';
const LABEL='font-mono text-mono-sm text-on-surface-variant uppercase';
const BTN_P='btn-mission-primary inline-flex items-center justify-center gap-gutter-sm min-h-[48px] px-gutter-xl py-gutter-sm rounded-md bg-primary text-on-primary font-label text-label-lg hover:bg-on-primary-container focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary active:scale-[0.98] transition duration-state-change';
const BTN_S='inline-flex items-center justify-center gap-gutter-sm min-h-[48px] px-gutter-xl py-gutter-sm rounded-md bg-surface-container/80 backdrop-blur-md border border-primary/40 text-on-surface font-label text-label-lg hover:border-primary hover:text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary active:scale-[0.98] transition duration-state-change';
const icon=n=>`<span class="material-symbols-outlined" aria-hidden="true">${n}</span>`;
const when=iso=>new Date(iso).toLocaleString([],{dateStyle:'medium',timeStyle:'short'});
const utc=iso=>new Date(iso).toISOString().slice(0,16).replace('T',' ')+' UTC';
const toast=(msg,t='')=>{let r=$('#toasts');if(!r){r=document.createElement('div');r.id='toasts';r.className='fixed bottom-24 md:bottom-6 right-4 z-[100] flex flex-col gap-2';document.body.append(r)}const e=document.createElement('div');e.className=`glass-card rounded-md px-4 py-2 font-mono text-mono-sm ${t==='er'?'text-error border-error/50':'text-on-surface'}`;e.textContent=msg;r.append(e);setTimeout(()=>e.remove(),4000)};

/* odometer digits (Stitch KPI style). accent colours the last digit */
const digits=(str,accent='text-primary')=>{const d=[...str],last=d.map((c,i)=>/\d/.test(c)?i:-1).filter(i=>i>=0).pop();return d.map((c,i)=>/\d/.test(c)?`<span class="odometer-slot px-1.5 md:px-2 py-0.5 md:py-1 rounded-sm ${i===last?accent:''}">${c}</span>`:`<span class="text-on-surface-variant">${c}</span>`).join('')};
function counter(el,to,{d=0,suf='',accent}={}){const t0=performance.now(),fmt=v=>v.toLocaleString(undefined,{minimumFractionDigits:d,maximumFractionDigits:d});(function f(t){const p=Math.min((t-t0)/1200,1),e=1-(1-p)**3;el.innerHTML=digits(fmt(to*e),accent)+(suf?`<span class="text-title-lg ml-1">${suf}</span>`:'');if(p<1)requestAnimationFrame(f)})(t0)}

/* One timer drives every countdown:  [data-t=ISO] -> "02d : 14h : 36m : 43s" (past = "T+")   [data-cd=ISO] containing [data-u=d|h|m|s] */
const p2=n=>String(n).padStart(2,'0');
function tick(){
  const now=Date.now(),parts=iso=>{let s=Math.floor((new Date(iso)-now)/1000);const pre=s<0?'T+':'';s=Math.abs(s);return{pre,d:Math.floor(s/86400),h:Math.floor(s%86400/3600),m:Math.floor(s%3600/60),s:s%60}};
  $$('[data-t]').forEach(e=>{const t=parts(e.dataset.t);e.textContent=`${t.pre}${p2(t.d)}d : ${p2(t.h)}h : ${p2(t.m)}m : ${p2(t.s)}s`});
  $$('[data-cd]').forEach(b=>{const t=parts(b.dataset.cd);for(const k of['d','h','m','s']){const e=$(`[data-u=${k}]`,b);if(e)e.textContent=p2(t[k])}});
}
setInterval(tick,1000);

function download(name,text){const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([text],{type:'text/csv'}));a.download=name;a.click();URL.revokeObjectURL(a.href)}
const csvCell=v=>/[",\n]/.test(v)?`"${String(v).replace(/"/g,'""')}"`:v;

/* Plotly in the Orbital Telemetry theme */
function plot(id,data,lay={}){
  const g={gridcolor:'#1E293B',zerolinecolor:'#334155',linecolor:'#334155',tickfont:{family:'JetBrains Mono',size:11,color:COL.mu}};
  const el=typeof id==='string'?document.getElementById(id):id;
  return Plotly.react(el,data,{paper_bgcolor:'rgba(0,0,0,0)',plot_bgcolor:'rgba(0,0,0,0)',font:{family:'Space Grotesk',color:COL.mu,size:12},margin:{l:44,r:12,t:10,b:36},legend:{orientation:'h',y:1.16,font:{family:'JetBrains Mono',size:11}},hoverlabel:{bgcolor:'#0B1020',bordercolor:'#22D3EE',font:{family:'JetBrains Mono',color:'#F1F5F9'}},...lay,xaxis:{...g,...lay.xaxis},yaxis:{...g,...lay.yaxis}},{responsive:true,displayModeBar:false});
}
const chartBox=(id,h=260)=>`<div id="${id}" class="bg-deep-space/70 border border-outline-variant rounded-md p-gutter-sm" style="height:${h}px"></div>`;

/* ---------- page shell: starfield, navbar (xl) / menu + bottom nav (mobile), footer ---------- */
function layout(page){
  const link=([f,l,k])=>k===page?`<a href="${f}" aria-current="page" class="relative px-gutter-sm py-gutter-xs rounded-DEFAULT font-label text-label-md text-primary whitespace-nowrap">${l}<span class="absolute left-2 right-2 -bottom-1 h-0.5 rounded-full bg-primary shadow-[0_0_8px_#22D3EE]"></span></a>`:`<a href="${f}" class="px-gutter-sm py-gutter-xs rounded-DEFAULT font-label text-label-md text-on-surface-variant hover:text-on-surface hover:bg-surface-container/60 whitespace-nowrap transition duration-state-change">${l}</a>`;
  const menu=NAV.map(([f,l,k,ic])=>`<a href="${f}" class="flex items-center gap-gutter-sm min-h-[44px] px-gutter-sm rounded-md ${k===page?'bg-primary-container text-primary':'text-on-surface hover:bg-surface-container'}">${icon(ic)}<span class="font-label text-label-md">${l}</span></a>`).join('');
  const bn=[0,1,3,5].map(i=>NAV[i]).map(([f,l,k,ic,s])=>`<a href="${f}" ${k===page?'aria-current="page"':''} class="flex flex-col items-center justify-center min-h-[48px] ${k===page?'text-primary':'text-on-surface-variant hover:text-on-surface'}">${icon(ic)}<span class="font-label text-label-sm mt-0.5">${s}</span></a>`).join('')+`<button type="button" id="more" class="flex flex-col items-center justify-center min-h-[48px] text-on-surface-variant hover:text-on-surface">${icon('apps')}<span class="font-label text-label-sm mt-0.5">More</span></button>`;
  document.body.className='bg-deep-space text-on-surface font-body antialiased selection:bg-primary selection:text-on-primary';
  document.body.innerHTML=`<div class="fixed inset-0 pointer-events-none z-0 overflow-hidden opacity-30 md:opacity-40" aria-hidden="true"><div class="absolute inset-0 nebula-backdrop"></div><div class="absolute inset-0 starfield-layer-1"></div><div class="absolute inset-0 starfield-layer-2"></div><div class="absolute inset-0 starfield-layer-3"></div></div>
  <div class="relative z-10 min-h-screen flex flex-col pb-20 md:pb-0">
   <header id="top-navbar" class="sticky top-0 z-50 w-full bg-deep-space/95 backdrop-blur-xl border-b border-outline-variant/80 py-gutter-sm md:py-gutter-md transition-all duration-state-change">
    <div class="max-w-[1360px] mx-auto px-gutter-md md:px-page-margin flex items-center justify-between gap-gutter-md">
     <a href="index.html" class="flex items-center gap-gutter-sm shrink-0 min-h-[44px] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary rounded-md"><div class="w-9 h-9 rounded-md bg-primary-container border border-primary/50 flex items-center justify-center shadow-[0_0_14px_rgba(34,211,238,0.28)] text-primary text-title-lg">${icon('rocket_launch')}</div><div class="flex flex-col"><span class="font-display text-title-md text-on-surface tracking-tight leading-none whitespace-nowrap">Rocket Launch <span class="text-primary">Analytics</span></span><span class="font-mono text-mono-sm text-on-surface-variant leading-none mt-1">MISSION CONTROL</span></div></a>
     <nav aria-label="Primary Navigation" class="hidden xl:flex items-center gap-gutter-xs">${NAV.map(link).join('')}</nav>
     <div class="flex items-center gap-gutter-sm shrink-0"><span data-slot="through" class="hidden 2xl:inline-flex px-gutter-sm py-gutter-xs rounded-full bg-surface-container border border-outline-variant font-mono text-mono-sm text-on-surface-variant whitespace-nowrap">Loading…</span><div id="mode" class="flex items-center gap-1.5 px-2 py-1 rounded-full bg-surface-container border border-outline-variant shrink-0"><span class="inline-block w-2 h-2 rounded-full bg-on-surface-variant"></span><span class="font-mono text-mono-sm text-on-surface-variant">…</span></div>
      <button type="button" id="mn" aria-label="Open navigation menu" class="xl:hidden inline-flex items-center justify-center w-[44px] h-[44px] rounded-md bg-surface-container border border-outline-variant text-on-surface hover:border-primary hover:text-primary transition duration-state-change">${icon('menu')}</button></div>
    </div>
    <nav id="mm" class="hidden xl:hidden max-w-[1360px] mx-auto px-gutter-md md:px-page-margin pt-gutter-sm grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 gap-1">${menu}</nav>
   </header>
   <main id="main" class="flex-1 w-full ${page==='home'?'':'max-w-[1360px] mx-auto px-gutter-md md:px-page-margin py-gutter-lg md:py-gutter-xl flex flex-col gap-gutter-lg md:gap-gutter-xl'}"></main>
   <footer class="border-t border-outline-variant bg-surface/80 backdrop-blur-md"><div class="max-w-[1360px] mx-auto px-gutter-md md:px-page-margin py-gutter-lg flex items-center gap-gutter-md"><span class="material-symbols-outlined text-primary text-title-lg" aria-hidden="true">rocket_launch</span><div><div class="font-title text-title-md text-on-surface">Rocket Launch Data Analysis &amp; Success Prediction</div><div class="font-body text-body-sm text-on-surface-variant">Space Technology Project • Historical Archive &amp; Live Orbital Telemetry</div></div></div></footer>
  </div>
  <nav aria-label="Mobile Bottom Navigation" class="md:hidden fixed bottom-0 inset-x-0 z-50 bg-deep-space/95 backdrop-blur-lg border-t border-outline-variant px-gutter-xs py-1"><div class="grid grid-cols-5 items-center">${bn}</div></nav>`;
  const mm=$('#mm'),tog=()=>mm.classList.toggle('hidden');
  $('#mn').onclick=tog;$('#more').onclick=()=>{scrollTo({top:0,behavior:'smooth'});mm.classList.remove('hidden')};
  addEventListener('scroll',()=>$('#top-navbar').classList.toggle('nav-scrolled',scrollY>24),{passive:true});
  /* data-through pill + data-source chip, filled from the real summary */
  summary().then(async s=>{
    await probe();const m=dataMode(),d=s.data;
    const label={backend:['Live','text-success','bg-success animate-pulse','border-success/40'],kaggle:['Kaggle','text-primary','bg-primary','border-primary/40'],sample:['Sample','text-warning','bg-warning','border-warning/40']}[m];
    $('#mode').className=`flex items-center gap-1.5 px-2 py-1 rounded-full bg-surface-container border ${label[3]} shrink-0`;
    $('#mode').title={backend:'Connected to the FastAPI backend (Kaggle data + live APIs)',kaggle:'Backend offline: using data/kaggle/launches.json',sample:'Backend offline: using the built-in sample data (synthetic)'}[m];
    $('#mode').innerHTML=`<span role="status" class="inline-block w-2 h-2 rounded-full ${label[2]}"></span><span class="font-mono text-mono-sm ${label[1]}">${label[0].toUpperCase()}</span>`;
    const txt=!d?'Data unavailable':m==='backend'?`Data through ${d.year_max} • Versioned archive`:`${m==='kaggle'?'Kaggle file':'Sample data'} ${d.year_min}–${d.year_max} • Backend offline`;
    $$('[data-slot=through]').forEach(e=>e.textContent=txt);
  });
}
addEventListener('DOMContentLoaded',()=>{
  const p=document.body.dataset.page;layout(p);
  const run=()=>PAGES[p]&&PAGES[p]($('#main')).catch(e=>{console.error(e);toast('Page error: '+e.message,'er')});
  run();
});
