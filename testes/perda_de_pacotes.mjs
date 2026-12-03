import { chromium } from 'playwright';
const b=await chromium.launch({channel:'chrome'}); const pg=await b.newPage(); await pg.goto('http://localhost:8765/index.html');
await pg.evaluate(()=>{ const info=new Uint8Array(8); new DataView(info.buffer).setUint32(0,860,true); info[4]=15; parseInfo(new DataView(info.buffer)); usb=true; let seq=0, owed=0, last=performance.now(), ph=0;
  setInterval(()=>{ const now=performance.now(); owed+=(now-last)/1000*860; last=now; while(owed>=43){ owed-=43; const dv=new DataView(new ArrayBuffer(2+86)); dv.setUint16(0,seq++,true);
    for(let i=0;i<43;i++){ ph+=2*Math.PI*100/860; dv.setUint16(2+2*i,Math.round(16384+3000*Math.sin(ph)*(Math.floor(seq/22)%2?1:0.05)),true); } if(seq%10!==0) onPacket(dv); } },15); });
for(const t of [8000,10000,8000]){ await pg.waitForTimeout(t); console.log(await pg.evaluate(()=>({FS,BITS,MID,fsMeas:fsMeas&&+fsMeas.toFixed(1),meth:meth.textContent.slice(0,60),warn:warn.textContent}))); }
// pico espectral deve ficar em 100 Hz depois da correção
// INFO repetido (como no USB, 1 vez por segundo) não pode desfazer a correção
console.log('após INFO repetido:',await pg.evaluate(()=>{ const info=new Uint8Array(8); new DataView(info.buffer).setUint32(0,860,true); info[4]=15; info[5]=0; for(let i=0;i<5;i++) parseInfo(new DataView(info.buffer)); return FS; }));
console.log('pico Hz',await pg.evaluate(()=>{ const a=new Float64Array(KD); for(let c=0;c<COLS;c++) for(let k=0;k<KD;k++) a[k]+=10**(spec[c*KD+k]/10); let m=3; for(let k=3;k<KD;k++) if(a[k]>a[m]) m=k; return m*FS/NFFT; }));
await b.close();
