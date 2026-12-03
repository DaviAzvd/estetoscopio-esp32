// Identificação do conversor: o app mostra o que o aparelho informou no INFO e a taxa que
// ele mesmo mediu. Três casos, todos simulados pelo leitor de quadros USB (serialFeed):
//   1. ADS1115 verdadeiro: INFO 860/15 bits, amostras chegando a 860 por segundo;
//   2. ADS1015 verdadeiro: INFO 3300/11 bits, amostras chegando a 3300 por segundo;
//   3. incoerência: INFO diz 3300 mas as amostras chegam a 860 por segundo (firmware errado
//      ou módulo vendido como ADS1015 com chip ADS1115) -> o app tem de avisar.
// Em cada caso o sinal é um tom de 200 Hz, que deve aparecer em 200 Hz no espectrograma.
import { chromium } from 'playwright';
import fs from 'fs';
const b = await chromium.launch({ channel: 'chrome' });
const out = [];
for (const [nome, infoFs, bits, realFs, n] of [
  ['ADS1115', 860, 15, 860, 43],
  ['ADS1015', 3300, 11, 3300, 120],
  ['INFO 3300 com taxa real 860', 3300, 11, 860, 120],
]) {
  const errs = [];
  const pg = await b.newPage();
  pg.on('pageerror', (e) => errs.push(e.message));
  await pg.goto('http://localhost:8765/index.html');
  await pg.evaluate(([infoFs, bits, realFs, n]) => {
    const fr = (t, pl) => { let x = 0; for (const v of pl) x ^= v; return new Uint8Array([0xA5, t, pl.length, ...pl, x]); };
    const info = () => { const i = new Uint8Array(10), d = new DataView(i.buffer); d.setUint32(0, infoFs, true); i[4] = bits; i[6] = n; i[7] = 5; return i; };
    usb = true; serialFeed(fr(0x5B, info()));
    const mid = 2 ** (bits - 1);
    let seq = 0, owed = 0, last = performance.now(), ph = 0;
    setInterval(() => {
      const now = performance.now(); owed += (now - last) / 1000 * realFs; last = now;
      while (owed >= n) {
        owed -= n; const p = new Uint8Array(2 + 2 * n), d = new DataView(p.buffer); d.setUint16(0, seq++ & 0xffff, true);
        for (let i = 0; i < n; i++) { ph += 2 * Math.PI * 200 / realFs; d.setUint16(2 + 2 * i, Math.round(mid + 0.4 * mid * Math.sin(ph)), true); }
        serialFeed(fr(0x5A, p));
      }
    }, 15);
    setInterval(() => serialFeed(fr(0x5B, info())), 1000);
  }, [infoFs, bits, realFs, n]);
  await pg.click('#bResp');
  await pg.waitForTimeout(22000);
  const r = await pg.evaluate(() => {
    const a = new Float64Array(KD); for (let c = 0; c < COLS; c++) for (let k = 0; k < KM; k++) a[k] += 10 ** (spec[c * KD + k] / 10);
    let m = 3; for (let k = 3; k < KM; k++) if (a[k] > a[m]) m = k;
    return { conversor: document.getElementById('adc').textContent, oculto: document.getElementById('adc').hidden,
      aviso: document.getElementById('warn').hidden ? '' : document.getElementById('warn').textContent,
      FS, fsMedida: fsSeen && Math.round(fsSeen), picoHz: +(m * FS / NFFT).toFixed(1), projecao: !!ext };
  });
  r.caso = nome; r.erros = errs; out.push(r);
  console.log(JSON.stringify(r, null, 1));
  await pg.close();
}
fs.writeFileSync('conversor.json', JSON.stringify(out, null, 1));
await b.close();
