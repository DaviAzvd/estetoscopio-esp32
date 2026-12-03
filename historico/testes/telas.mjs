// Gera as duas telas do documento de conversores. O sinal é uma gravação pública de pulmão
// (ICBHI, 127_1b1_Ar_sc_Meditron) entregue pelo leitor de quadros USB, como se viesse do
// aparelho, a 860 amostras/s (ADS1115) e a 3300 amostras/s (ADS1015). NÃO é medição do aparelho.
import { chromium } from 'playwright';
const b = await chromium.launch({ channel: 'chrome' });
for (const [nome, FSX, bits, n] of [['ads1115', 860, 15, 43], ['ads1015', 3300, 11, 120]]) {
  const pg = await b.newPage({ viewport: { width: 412, height: 1000 }, deviceScaleFactor: 2 });
  await pg.goto('http://localhost:8765/index.html');
  await pg.evaluate(async ([FSX, bits, n]) => {
    const w = parseWav(await (await fetch('real/pulmao__127_1b1_Ar_sc_Meditron__' + FSX + '.wav')).arrayBuffer());
    const fr = (t, pl) => { let x = 0; for (const v of pl) x ^= v; return new Uint8Array([0xA5, t, pl.length, ...pl, x]); };
    const info = () => { const i = new Uint8Array(10), d = new DataView(i.buffer); d.setUint32(0, FSX, true); i[4] = bits; i[6] = n; i[7] = 5; return i; };
    usb = true; serialFeed(fr(0x5B, info())); connected('Conectado por USB', 'Recebendo o som pelo cabo.');
    const mid = 2 ** (bits - 1), g = 0.5 * mid / Math.max(...w.data.map(Math.abs));
    let seq = 0, owed = 0, last = performance.now(), pos = 0;
    setInterval(() => {
      const now = performance.now(); owed += (now - last) / 1000 * FSX; last = now;
      while (owed >= n) {
        owed -= n; const p = new Uint8Array(2 + 2 * n), d = new DataView(p.buffer); d.setUint16(0, seq++ & 0xffff, true);
        for (let i = 0; i < n; i++) { d.setUint16(2 + 2 * i, Math.round(mid + g * w.data[pos]), true); pos = (pos + 1) % w.data.length; }
        serialFeed(fr(0x5A, p));
      }
    }, 15);
    setInterval(() => serialFeed(fr(0x5B, info())), 1000);
  }, [FSX, bits, n]);
  await pg.click('#bResp');
  await pg.waitForTimeout(34000);
  await pg.screenshot({ path: `tela_${nome}.png`, fullPage: true });
  console.log(nome, await pg.evaluate(() => [document.getElementById('adc').textContent, document.getElementById('rate').textContent]));
  await pg.close();
}
await b.close();
