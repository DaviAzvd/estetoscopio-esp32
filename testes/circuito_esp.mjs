// Teste de ponta a ponta do aparelho (ESP32-C3 direto): cada gravação pública foi passada pelo circuito no
// simulador ngspice (hardware/simula_spice.py) e convertida em códigos de 12 bits a 4000 amostras/s,
// como o conversor interno do ESP32-C3 entregaria. Aqui os códigos entram no aplicativo pela mesma
// função onPacket usada pelo aparelho, e a frequência mostrada é comparada com a referência.
// Uso: servir a pasta do app com real/*.u16 em http://localhost:8765 e rodar: node circuito_esp.mjs
import { chromium } from 'playwright';
import fs from 'fs';
const refs = JSON.parse(fs.readFileSync('dados/refs.json'));
const b = await chromium.launch({ channel: 'chrome' }); const pg = await b.newPage(); await pg.goto('http://localhost:8765/index.html');
const all = {}, linhas = [];
for (const nivel of [1, 5, 20]) for (const kind of ['coracao', 'pulmao']) {
  const keys = Object.keys(refs).filter((k) => k.startsWith(kind) && refs[k].ref); const out = [];
  for (const k of keys) {
    const r = await pg.evaluate(async ([k, nivel, m]) => {
      applyConfig(4000, 12, false); FULL = true; setMode(m);
      const cod = new Uint16Array(await (await fetch('real/' + k + '__esp' + nivel + '.u16')).arrayBuffer());
      playT = 1; let sat = 0;
      for (let i = 0, seq = 0; i + 120 <= cod.length; i += 120) {
        const dv = new DataView(new ArrayBuffer(242)); dv.setUint16(0, seq++ & 0xffff, true);
        for (let j = 0; j < 120; j++) { dv.setUint16(2 + 2 * j, cod[i + j], true); if (cod[i + j] === 0 || cod[i + j] === 4095) sat++; }
        onPacket(dv);
      }
      playT = null;
      return { app: rateNow, sat: 100 * sat / cod.length, aviso: document.getElementById('warn').textContent };
    }, [k, nivel, kind === 'pulmao' ? 0 : 1]);
    out.push({ k, ref: refs[k].ref, app: r.app, saturadas_pct: +r.sat.toFixed(2), aviso: r.aviso });
  }
  const e = out.map((o) => (o.app ? Math.abs(o.app - o.ref) / o.ref * 100 : 999)).sort((a, b) => a - b);
  const l = `${kind}, pico de ${nivel} mV no microfone: n=${out.length} sem leitura=${out.filter((o) => !o.app).length} <=5%: ${e.filter((v) => v <= 5).length} <=10%: ${e.filter((v) => v <= 10).length} <=20%: ${e.filter((v) => v <= 20).length} mediana=${e[e.length >> 1].toFixed(1)}% | com saturação: ${out.filter((o) => o.saturadas_pct > 0).length}`;
  console.log(l); linhas.push(l); all[`${kind}_${nivel}mV`] = out;
}
fs.writeFileSync('resultados_circuito_esp.json', JSON.stringify({ resumo: linhas, detalhe: all }, null, 1)); await b.close();
