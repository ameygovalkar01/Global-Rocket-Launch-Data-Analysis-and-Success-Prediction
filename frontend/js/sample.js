/* sample.js - built-in fake backend for development. Computes every Kaggle-style endpoint from data/sample/launches.json
   and serves external-API endpoints from data/sample/external.json. Delete this file (and set CFG.SAMPLE=false) once FastAPI is running. */
const SAMPLE=(()=>{
  let R,X,ready,SRC='sample';
  const getJSON=u=>fetch(u).then(r=>r.ok?r.json():Promise.reject(new Error(u)));
  /* Launch history: data/kaggle/launches.json (converted Kaggle CSV, see tools/) wins over the synthetic sample */
  const loadRows=()=>getJSON('data/kaggle/launches.json').then(d=>(SRC='kaggle',d),()=>getJSON('data/sample/launches.json').then(d=>(SRC='sample',d)));
  const load=()=>ready||(ready=Promise.all([loadRows(),getJSON('data/sample/external.json')]).then(([a,b])=>{R=a.rows.map(([d,o,r,s,c,f])=>({d,y:+d.slice(0,4),o,r,s,c,f}));X=b}));
  const M=(source='snapshot',age=0)=>({source,fetched_at:new Date().toISOString(),age_seconds:age,note:SRC==='kaggle'?'Kaggle file':'Sample data'});
  const rate=a=>a.length?1-a.reduce((n,x)=>n+x.f,0)/a.length:0;
  const by=(a,k)=>a.reduce((m,x)=>((m[x[k]]=m[x[k]]||[]).push(x),m),{});
  const top=(a,k)=>Object.entries(by(a,k)).sort((p,q)=>q[1].length-p[1].length).map(e=>e[0]);
  const rng=a=>{const y=a.map(x=>x.y);return[Math.min(...y),Math.max(...y)]};
  const years=(a,lo,hi)=>{[lo,hi]=lo==null?rng(a):[lo,hi];return Array.from({length:Math.max(0,hi-lo+1)},(_,i)=>lo+i)};
  const filt=q=>R.filter(x=>(!q.y0||x.y>=+q.y0)&&(!q.y1||x.y<=+q.y1)&&(!q.country||x.c===q.country)&&(!q.org||x.o===q.org)&&(!q.outcome||(q.outcome==='failure')===!!x.f)&&(!q.q||(x.o+x.r+x.s).toLowerCase().includes(q.q.toLowerCase())));
  const orgRow=(n,a)=>{const [lo,hi]=rng(a);return{name:n,country:a[0].c,launches:a.length,rate:rate(a),first:lo,last:hi,top_rocket:top(a,'r')[0]}};
  const sm=(a,k=8)=>(a.filter(x=>!x.f).length+.9*k)/(a.length+k);
  function predict(b){
    const g=rate(R),O=R.filter(x=>x.o===b.org),K=R.filter(x=>x.r===b.rocket),S=R.filter(x=>x.s===b.site),E=R.filter(x=>x.y<+b.year&&x.y>=b.year-8);
    const e=[sm(O),sm(K),sm(S),sm(E.length?E:R)],p=.4*e[0]+.3*e[1]+.15*e[2]+.15*e[3],n=Math.min(O.length,K.length||O.length);
    return{p_success:p,verdict:p>=.93?'Likely success':p>=.85?'Probable success':'Elevated risk',confidence:n>=30?'High':n>=10?'Medium':'Low',
      records:{org:{name:b.org,launches:O.length,rate:rate(O)},rocket:{name:b.rocket,launches:K.length,rate:rate(K)},site:{name:b.site,launches:S.length,rate:rate(S)}},
      factors:['Organisation','Rocket','Launch site','Era (technology level)'].map((name,i)=>({name,impact:(e[i]-g)*100}))};
  }
  const resolve=o=>Array.isArray(o)?o.map(resolve):o&&typeof o==='object'?Object.fromEntries(Object.entries(o).map(([k,v])=>[k,resolve(v)]).concat(
    o.in_hours!=null?[['net',new Date(Date.now()+o.in_hours*36e5).toISOString()]]:o.ago_hours!=null?[['net',new Date(Date.now()-o.ago_hours*36e5).toISOString()]]:[])):o;
  const H={
    '/stats/summary':()=>({launches:R.length,organisations:new Set(R.map(x=>x.o)).size,countries:new Set(R.map(x=>x.c)).size,success_rate:rate(R),year_min:rng(R)[0],year_max:rng(R)[1]}),
    '/history/launches':q=>{const a=filt(q).sort((p,r)=>r.d.localeCompare(p.d)),p=+q.page||1,s=+q.size||15;return{total:a.length,page:p,size:s,rows:a.slice((p-1)*s,p*s).map(x=>({date:x.d,org:x.o,rocket:x.r,site:x.s,country:x.c,outcome:x.f?'Failure':'Success'}))}},
    '/charts/launches-per-year':q=>{const a=filt(q),m=by(a,'y'),ys=a.length?years(a):[];return{years:ys,success:ys.map(y=>(m[y]||[]).filter(x=>!x.f).length),failure:ys.map(y=>(m[y]||[]).filter(x=>x.f).length)}},
    '/charts/success-trend':()=>{const ys=years(R),m=by(R,'y');return{years:ys,rate:ys.map(y=>{const a=[];for(let i=y-4;i<=y;i++)a.push(...(m[i]||[]));return rate(a)})}},
    '/charts/rockets':()=>top(R,'r').slice(0,10).map(r=>{const a=R.filter(x=>x.r===r);return{name:r,launches:a.length,rate:rate(a)}}),
    '/countries':()=>Object.entries(by(R,'c')).map(([c,a])=>({country:c,launches:a.length,rate:rate(a)})).sort((a,b)=>b.launches-a.launches),
    '/organisations':()=>Object.entries(by(R,'o')).map(([n,a])=>orgRow(n,a)).sort((a,b)=>b.launches-a.launches),
    '/compare':q=>{const ns=(q.orgs||'').split(',').filter(Boolean),sel=R.filter(x=>ns.includes(x.o)),ys=years(sel);
      return ns.map(n=>{const a=R.filter(x=>x.o===n),m=by(a,'y');return{...orgRow(n,a),years_active:new Set(a.map(x=>x.y)).size,series:{years:ys,launches:ys.map(y=>(m[y]||[]).length),rate:ys.map(y=>(m[y]||[]).length?rate(m[y]):null)}}})},
    '/predict/options':()=>{const o=top(R,'o');return{orgs:o,rockets:Object.fromEntries(o.map(n=>[n,top(R.filter(x=>x.o===n),'r')])),sites:Object.fromEntries(o.map(n=>[n,top(R.filter(x=>x.o===n),'s')]))}},
    '/predict':(q,b)=>predict(b),
    '/predict/whatif':(q,b)=>{const base=predict(b).p_success,rows=[];
      top(R,'o').filter(o=>o!==b.org).slice(0,3).forEach(o=>rows.push([`Organisation → ${o}`,{...b,org:o}]));
      top(R.filter(x=>x.o===b.org),'r').filter(r=>r!==b.rocket).slice(0,2).forEach(r=>rows.push([`Rocket → ${r}`,{...b,rocket:r}]));
      top(R.filter(x=>x.o===b.org),'s').filter(s=>s!==b.site).slice(0,2).forEach(s=>rows.push([`Launch site → ${s}`,{...b,site:s}]));
      return{base,rows:rows.map(([change,v])=>({change,p_success:predict(v).p_success}))}},
    '/launches/next':()=>{const u=resolve(X['/launches/upcoming'].data);return u.sort((a,b)=>new Date(a.net)-new Date(b.net))[0]},
    '/iss/position':()=>{const t=Date.now()/1e3;return{latitude:51.6*Math.sin(2*Math.PI*t/5560),longitude:((t/5560*360-t/86164*360)%360+540)%360-180,velocity_kmh:27580,altitude_km:420}},
  };
  async function get(path,body){
    await load();const[p,s]=path.split('?'),q=Object.fromEntries(new URLSearchParams(s||'')),m=p.match(/^\/organisations\/(.+)$/);
    if(m){const n=decodeURIComponent(m[1]),a=R.filter(x=>x.o===n);return{data:a.length?orgRow(n,a):null,meta:M()}}
    if(H[p]) return{data:H[p](q,body),meta:p==='/launches/next'?M('cache',2400):M()};
    if(X[p]) return{data:resolve(X[p].data),meta:M(X[p].meta,X[p].age)};
    throw new Error('No sample for '+p);
  }
  return{get,load,source:()=>SRC};
})();
