import { chromium } from 'playwright';
const b=await chromium.launch({channel:'chrome',args:['--autoplay-policy=no-user-gesture-required']}); const errs=[];
const UA='Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 Chrome/131 Mobile Safari/537.36';
const ph=await b.newPage({viewport:{width:390,height:844},deviceScaleFactor:2,userAgent:UA});
ph.on('pageerror',e=>errs.push('PAGE '+e.message)); ph.on('console',m=>{ if(m.type()==='error') errs.push('CONSOLE '+m.text()); });
await ph.goto('http://localhost:8765/index.html'); await ph.waitForTimeout(500); await ph.screenshot({path:'f_idle.png',fullPage:true});
const T=id=>ph.evaluate(i=>document.getElementById(i).textContent,id);
console.log('1 inicial:',await ph.evaluate(()=>({FS,BITS,MID,btn:bConn.textContent,dis:bConn.disabled})), '|', await T('help'));
await ph.evaluate(()=>document.querySelector('details:not(.meth)').open=true);
await ph.click('#bCal'); await ph.click('#bAud'); await ph.waitForTimeout(13000);
console.log('2 autoteste @860:',await T('rate'),'| pico Hz',await ph.evaluate(()=>{ const a=new Float64Array(KD); for(let c=0;c<COLS;c++) for(let k=0;k<KD;k++) a[k]+=10**(spec[c*KD+k]/10); let m=3; for(let k=3;k<KD;k++) if(a[k]>a[m]) m=k; return +(m*FS/NFFT).toFixed(1); }));
console.log('3 áudio @860:',await ph.evaluate(()=>({ctx:actx&&actx.state,taxaBuffer:FS*aUp,fila:+(aNext-actx.currentTime).toFixed(2),pressed:bAud.getAttribute('aria-pressed')})),'| help:',(await T('help')).slice(0,50));
await ph.click('#bRec'); await ph.waitForTimeout(3500); await ph.click('#bRec'); console.log('4 gravação:',await T('recs'));
await ph.click('#recs button'); await ph.waitForTimeout(800); console.log('5 tocar gravação:',await ph.evaluate(()=>player&&player.state), '| download:',await ph.evaluate(()=>document.querySelector('#recs a').download));
const wavOk=await ph.evaluate(async()=>{ const ab=await (await fetch(document.querySelector('#recs a').href)).arrayBuffer(); const w=parseWav(ab); return {fs:w.fs,seg:+(w.data.length/w.fs).toFixed(1),pico:+Math.max(...w.data.map(Math.abs)).toFixed(2)}; }); console.log('6 WAV relido:',wavOk);
await ph.click('#bResp'); await ph.waitForTimeout(400); console.log('7 modo pulmão:',await T('posName'),'|',(await T('warn')).slice(0,70),'|',(await T('meth')).slice(0,95));
await ph.click('#bHr'); await ph.evaluate(()=>stopPlay()); await ph.evaluate(()=>document.querySelector('details:not(.meth)').open=false);
// USB: INFO + DATA com lixo, quadro partido e pacote perdido
console.log('8 parser USB:',await ph.evaluate(()=>{ const fr=(t,pl)=>{ let x=0; for(const v of pl) x^=v; return [0xA5,t,pl.length,...pl,x]; };
  const info=new Uint8Array(8); new DataView(info.buffer).setUint32(0,860,true); info[4]=16; info[5]=1; info[6]=43;
  const mk=s=>{ const p=new Uint8Array(88), d=new DataView(p.buffer); d.setUint16(0,s,true); for(let i=0;i<43;i++) d.setInt16(2+2*i,Math.round(8000*Math.sin(i/3)),true); return p; };
  const bad=fr(0x5A,mk(9)); bad[10]^=0xFF;   // quadro corrompido: deve ser rejeitado
  const by=[9,0xA5,0x5A,3,...fr(0x5B,info),...fr(0x5A,mk(0)),...bad,...fr(0x5A,mk(1)),...fr(0x5A,mk(3))]; serialFeed(new Uint8Array(by.slice(0,90))); serialFeed(new Uint8Array(by.slice(90)));
  return {FS,BITS,SIGNED,MID,pkts,lost,samples,sentSamples}; }));
await ph.waitForTimeout(300);
// celular: exemplo real tocando para a captura de tela
await ph.evaluate(async()=>{ applyConfig(860,15,false); setMode(1); const w=parseWav(await (await fetch('real/coracao__normal__150_1306776340746_C__860.wav')).arrayBuffer()), r=toFs(w.data,w.fs); play(r.buf,r.pk,'file','Conectado por Bluetooth'); document.getElementById('state').className='on'; document.getElementById('help').textContent='Recebendo o som. Encoste o microfone no peito e toque em Ouvir.'; });
await ph.waitForTimeout(12500); console.log('9 coração real @860 (ref 61):',await T('rate')); await ph.screenshot({path:'f_heart.png',fullPage:true});
await ph.evaluate(async()=>{ setMode(0); const w=parseWav(await (await fetch('real/pulmao__152_1b1_Al_sc_Meditron__860.wav')).arrayBuffer()), r=toFs(w.data,w.fs); play(r.buf,r.pk,'file','Conectado por Bluetooth'); document.getElementById('state').className='on'; document.getElementById('help').textContent='Recebendo o som. Encoste o microfone no peito e toque em Ouvir.'; });
await ph.waitForTimeout(19500); console.log('10 pulmão real @860 (ref 20):',await T('rate')); await ph.screenshot({path:'f_lung.png',fullPage:true});
// navegadores sem suporte
for(const [nome,ua] of [['iPhone','Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 Version/18.0 Mobile/15E148 Safari/604.1'],['Android sem BLE','Mozilla/5.0 (Android 14; Mobile; rv:130.0) Gecko/130.0 Firefox/130.0']]){
  const p=await b.newPage({userAgent:ua}); await p.addInitScript(()=>{ Object.defineProperty(Navigator.prototype,'serial',{get:()=>undefined}); Object.defineProperty(Navigator.prototype,'bluetooth',{get:()=>undefined}); });
  await p.goto('http://localhost:8765/index.html'); console.log('11',nome+':',await p.evaluate(()=>[document.getElementById('help').textContent.slice(0,75),bConn.disabled])); await p.close(); }
console.log('ERROS:',errs); await b.close();
