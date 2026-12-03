// Projeção da banda 387–1000 Hz: compara o que o app estima a partir do sinal de 860 amostras/s
// com o que ele mede na mesma gravação amostrada a 4000 amostras/s. Usa o código do próprio app.
import { chromium } from 'playwright';
import fs from 'fs';
const refs=JSON.parse(fs.readFileSync('dados/refs.json'));
const keys=Object.keys(refs).filter(k=>k.startsWith('pulmao'));
const b=await chromium.launch({channel:'chrome'}); const pg=await b.newPage(); await pg.goto('http://localhost:8765/index.html');
const BANDS=[[150,330],[400,550],[550,750],[750,1000]];
const run=(k,FS,bits)=>pg.evaluate(async([k,FS,bits,BANDS])=>{ applyConfig(FS,bits,false); setMode(0);
  const w=parseWav(await (await fetch('real/'+k+'__'+FS+'.wav')).arrayBuffer()); const g=0.5*MID/Math.max(...w.data.map(Math.abs)); const n=w.data.length;
  for(let i=0,seq=0;i+40<=n;i+=40){ const dv=new DataView(new ArrayBuffer(82)); dv.setUint16(0,seq++&0xffff,true); for(let j=0;j<40;j++) dv.setUint16(2+2*j,Math.round(MID+w.data[i+j]*g),true); onPacket(dv); }
  const df=FS/NFFT, cols=sc, out=BANDS.map(()=>[]);       // sc = colunas escritas (a gravação de 20 s não completa a janela de 30 s)
  for(let c=0;c<cols;c++) BANDS.forEach(([a,bb],i)=>{ let s=0,m=0; for(let kk=Math.ceil(a/df);kk<Math.min(KD,bb/df);kk++){ s+=10**(spec[c*KD+kk]/10); m++; } out[i].push(10*Math.log10(s/m)); });
  return {dt:HOP/FS,levels:out,hasExt:!!ext,KM,KD}; },[k,FS,bits,BANDS]);
const smooth=(v,dt,tau)=>{ const a=1-Math.exp(-dt/tau); let acc=v[0]; return v.map(x=>acc+=a*(x-acc)); };
const med=a=>{ const s=[...a].sort((x,y)=>x-y); return s[s.length>>1]; };
const perFile=[];
for(const k of keys){
  const lo=await run(k,860,15), hi=await run(k,4000,16);
  const mean=a=>10*Math.log10(a.reduce((s,v)=>s+10**(v/10),0)/a.length);
  const gain=mean(hi.levels[0])-mean(lo.levels[0]);                                  // calibra pela banda comum 150–330 Hz
  const act=lo.levels[0].map((v,i)=>i), thr=[...lo.levels[0]].sort((x,y)=>x-y)[Math.floor(lo.levels[0].length*0.3)];
  const errs=[1,2,3].map(bi=>{ const truth=smooth(hi.levels[bi],hi.dt,1.0); const e=[];
    lo.levels[bi].forEach((p,i)=>{ if(lo.levels[0][i]<=thr) return; const t=i*lo.dt, j=Math.min(truth.length-1,Math.round(t/hi.dt)); e.push(p+gain-truth[j]); });
    return {abs:med(e.map(Math.abs)),bias:med(e)}; });
  perFile.push({k,errs,ext:lo.hasExt});
}
await b.close();
console.log('gravações:',perFile.length,'| projeção ativa a 860:',perFile.every(f=>f.ext));
['400–550','550–750','750–1000'].forEach((nm,i)=>console.log(`${nm} Hz: erro absoluto mediano ${med(perFile.map(f=>f.errs[i].abs)).toFixed(1)} dB | viés mediano ${med(perFile.map(f=>f.errs[i].bias)).toFixed(1)} dB | pior gravação ${Math.max(...perFile.map(f=>f.errs[i].abs)).toFixed(1)} dB`));
fs.writeFileSync('projecao.json',JSON.stringify(perFile,null,1));
