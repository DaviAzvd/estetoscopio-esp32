// ADS1015: INFO de 10 bytes pelo USB (3300 amostras/s, 11 bits), contador de conversões perdidas e áudio
import { chromium } from 'playwright';
const b=await chromium.launch({channel:'chrome',args:['--autoplay-policy=no-user-gesture-required']}); const errs=[];
const pg=await b.newPage(); pg.on('pageerror',e=>errs.push(e.message)); await pg.goto('http://localhost:8765/index.html');
await pg.click('#bAud');
await pg.evaluate(()=>{ window.fr=(t,pl)=>{ let x=0; for(const v of pl) x^=v; return new Uint8Array([0xA5,t,pl.length,...pl,x]); };
  window.mkInfo=(missed)=>{ const i=new Uint8Array(10), d=new DataView(i.buffer); d.setUint32(0,3300,true); i[4]=11; i[5]=0; i[6]=120; i[7]=5; d.setUint16(8,missed,true); return i; };
  usb=true; serialFeed(fr(0x5B,mkInfo(0))); let seq=0, owed=0, last=performance.now(), ph=0; window.miss=0;
  setInterval(()=>{ const now=performance.now(); owed+=(now-last)/1000*3300; last=now; while(owed>=120){ owed-=120; const p=new Uint8Array(242), d=new DataView(p.buffer); d.setUint16(0,seq++,true);
    for(let i=0;i<120;i++){ ph+=2*Math.PI*440/3300; d.setUint16(2+2*i,Math.round(1024+500*Math.sin(ph)),true); } serialFeed(fr(0x5A,p)); } },15);
  setInterval(()=>serialFeed(fr(0x5B,mkInfo(window.miss))),1000); });
await pg.click('#bResp'); await pg.waitForTimeout(6000);
const T=id=>pg.evaluate(i=>document.getElementById(i).textContent,id);
console.log('config:',await pg.evaluate(()=>({FS,BITS,MID,aUp,ctx:actx&&actx.state,fila:+(aNext-actx.currentTime).toFixed(2)})));
console.log('método:',await T('meth')); console.log('aviso (sem perdas):',JSON.stringify(await T('warn')));
console.log('pico Hz (tom de 440):',await pg.evaluate(()=>{ const a=new Float64Array(KD); for(let c=0;c<COLS;c++) for(let k=0;k<KD;k++) a[k]+=10**(spec[c*KD+k]/10); let m=3; for(let k=3;k<KD;k++) if(a[k]>a[m]) m=k; return +(m*FS/NFFT).toFixed(1); }));
await pg.evaluate(()=>{ setInterval(()=>window.miss+=200,1000); }); await pg.waitForTimeout(3500);
console.log('aviso (200 perdidas/s):',await T('warn')); console.log('FS segue',await pg.evaluate(()=>FS),'| erros:',errs); await b.close();
