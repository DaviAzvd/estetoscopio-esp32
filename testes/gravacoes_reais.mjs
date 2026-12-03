// Teste determinístico: cada gravação é entregue ao app amostra por amostra (mesma função
// onPacket usada pelo aparelho), sem depender do relógio; lê-se a frequência mostrada ao final.
import { chromium } from 'playwright';
import fs from 'fs';
const refs=JSON.parse(fs.readFileSync('dados/refs.json'));
const b=await chromium.launch({channel:'chrome'}); const pg=await b.newPage(); await pg.goto('http://localhost:8765/index.html');
const all={};
// [tipo, taxa, bits úteis, fração do fundo de escala ocupada pelo pico do sinal]
for(const [kind,FS,BITS_,AMP] of [['pulmao',860,15,0.5],['coracao',860,15,0.5],['pulmao',3300,11,0.5],['coracao',3300,11,0.5],['pulmao',860,15,0.05],['coracao',860,15,0.05],['pulmao',3300,11,0.05],['coracao',3300,11,0.05],['pulmao',860,15,0.01],['coracao',860,15,0.01],['pulmao',3300,11,0.01],['coracao',3300,11,0.01],['pulmao',4000,16,0.5],['coracao',4000,16,0.5]]){
  const keys=Object.keys(refs).filter(k=>k.startsWith(kind)&&refs[k].ref); const out=[];
  for(const k of keys){
    const secs=kind==='pulmao'?19.5:Math.min(14,refs[k].dur-0.3);
    const app=await pg.evaluate(async([k,FS,m,secs,BITS_,AMP])=>{ applyConfig(FS,BITS_,false); setMode(m);
      const w=parseWav(await (await fetch('real/'+k+'__'+FS+'.wav')).arrayBuffer()); const n=Math.min(w.data.length,Math.round(secs*FS)); const g=AMP*MID/Math.max(...w.data.map(Math.abs));
      playT=1; // marca "há sinal" para o app mostrar a leitura
      for(let i=0,seq=0;i+43<=n;i+=43){ const dv=new DataView(new ArrayBuffer(88)); dv.setUint16(0,seq++&0xffff,true); for(let j=0;j<43;j++) dv.setUint16(2+2*j,Math.round(MID+w.data[i+j]*g),true); onPacket(dv); }
      playT=null; return rateNow; },[k,FS,kind==='pulmao'?0:1,secs,BITS_,AMP]);
    out.push({k,ref:refs[k].ref,app,pos:refs[k].pos}); }
  const e=out.map(o=>o.app?Math.abs(o.app-o.ref)/o.ref*100:999).sort((a,b)=>a-b);
  console.log(`${kind} @${FS}, ${BITS_} bits, pico em ${AMP*100}% da escala: n=${out.length} sem leitura=${out.filter(o=>!o.app).length} <=5%: ${e.filter(v=>v<=5).length} <=10%: ${e.filter(v=>v<=10).length} <=20%: ${e.filter(v=>v<=20).length} mediana=${e[e.length>>1].toFixed(1)}%`);
  all[kind+'_'+FS+(AMP<0.03?'_muito_fraco':AMP<0.5?'_fraco':'')]=out;
}
const L=all.pulmao_860, pos={}; for(const o of L){ (pos[o.pos]=pos[o.pos]||[]).push(Math.abs(o.app-o.ref)/o.ref*100); }
for(const p of Object.keys(pos).sort()){ const e=pos[p].sort((a,b)=>a-b); console.log(' ',p,'n='+e.length,'<=10%:',e.filter(v=>v<=10).length,'mediana',e[e.length>>1].toFixed(1)+'%','máx',e[e.length-1].toFixed(1)+'%'); }
fs.writeFileSync('resultados.json',JSON.stringify(all,null,1)); await b.close();
