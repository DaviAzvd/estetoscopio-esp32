import { chromium } from 'playwright';
const b=await chromium.launch({channel:'chrome'});
const run=async(m,val)=>{ const pg=await b.newPage(); await pg.goto('http://localhost:8765/index.html');
  await pg.evaluate(([m,val])=>{ if(!m) setMode(0); const n=FS*30, x=new Float32Array(n);
    for(let i=0;i<n;i++){ const t=i/FS; if(m){ const T=60/val, ph=t%T; x[i]=Math.exp(-(((ph-0.06)/0.03)**2))*Math.sin(2*Math.PI*50*t)+0.7*Math.exp(-(((ph-0.06-Math.min(0.32,0.4*T))/0.022)**2))*Math.sin(2*Math.PI*70*t)+0.03*(Math.random()-0.5); }
      else { const T=60/val, ph=(t%T)/T, e=ph<0.38?Math.sin(ph/0.38*Math.PI):ph<0.7?0.5*Math.sin((ph-0.38)/0.32*Math.PI):0; x[i]=e*(Math.random()*2-1)+0.02*(Math.random()-0.5); } }
    play(x,1,'file','t'); },[m,val]);
  await pg.waitForTimeout(m?16000:24000); const r=await pg.evaluate(()=>rate.textContent); await pg.close(); return `${m?'bpm':'rpm'} real ${val} -> app ${r}`; };
console.log((await Promise.all([run(1,50),run(1,95),run(1,130),run(0,10),run(0,24),run(0,32)])).join('\n')); await b.close();
