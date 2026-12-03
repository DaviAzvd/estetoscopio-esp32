/* =====================================================================================
   AUSCULTA — aplicativo web do estetoscópio digital (ESP32 + ADS1015 ou ADS1115)
   Projeto acadêmico, Engenharia Elétrica, UFMG. Não é dispositivo médico.

   O QUE ESTE ARQUIVO FAZ
   O ESP32 apenas amostra o microfone e envia os valores crus. Tudo o mais acontece
   aqui, no navegador: filtrar, tocar, desenhar, gravar e estimar a frequência cardíaca
   ou respiratória. A divisão foi escolhida para manter o firmware mínimo (ele já cuida
   de ADC, rádio e bateria) e para que qualquer ajuste de processamento seja feito sem
   regravar a placa.

   ORGANIZAÇÃO
     1. Protocolo e parâmetros            6. Ouvir (áudio ao vivo)
     2. Estado do programa                7. Gravar (WAV do sinal cru)
     3. Filtros digitais                  8. Desenho dos dois gráficos
     4. Processamento de cada pacote      9. Taxa real de amostragem e avisos
     5. Frequência cardíaca/respiratória 10. Conexão: Bluetooth e cabo USB
                                         11. Sem o aparelho: autoteste e arquivo WAV
                                         12. Botões e partida

   Os números de desempenho citados nos comentários vêm dos testes descritos em
   docs/ausculta_relatorio_tecnico.pdf (25 gravações de pulmão e 33 de coração).
   ===================================================================================== */

"use strict";

/* =====================================================================================
   1. PROTOCOLO E PARÂMETROS
   ===================================================================================== */

/* Protocolo (igual no Bluetooth e no USB; tudo em little-endian):
     Serviço BLE  0000ff00-0000-1000-8000-00805f9b34fb
     DATA  ff01 (Notify)  [seq u16][N amostras u16]
     INFO  ff02 (Read)    [taxa u32][bits u8][flags u8][N u8][versão u8]
                          flags bit0 = 1 se as amostras forem int16 com sinal
     Quadro USB           A5 5A len payload xor   -> payload é um pacote DATA
                          A5 5B 08  payload xor   -> payload é o INFO (enviado 1 vez por segundo)
   O contador seq permite medir a perda de pacotes; o INFO permite ao app se configurar
   sozinho (taxa e resolução), sem menus.                                                */
const SVC = "0000ff00-0000-1000-8000-00805f9b34fb";
const CH_DATA = "0000ff01-0000-1000-8000-00805f9b34fb";
const CH_INFO = "0000ff02-0000-1000-8000-00805f9b34fb";

/* Um modo = o que se quer ouvir. Cada modo fixa o filtro, a janela de tempo dos gráficos
   e a posição do microfone.

   hp, lp  Faixa do filtro digital, em Hz (Butterworth de 4ª ordem, 24 dB por oitava).
           Coração 25–400 Hz: faixa do código de referência de segmentação de bulhas
           (Springer et al., PhysioNet).
           Pulmão 100–1000 Hz: a diretriz CORSA pede passa-altas de pelo menos 60 Hz com
           mais de 18 dB por oitava para atenuar coração e músculo; 100 Hz atenua mais as
           bulhas. O limite superior real é o que a taxa de amostragem permite (ver lpEff).
   sec     Segundos mostrados nos gráficos. 10 s no coração (conta-se batimentos × 6) e
           30 s no pulmão (conta-se respirações × 2).
   major   Segundos por quadrado grande do papel quadriculado.
   fmax    Frequência máxima mostrada no espectrograma, em Hz.
   win     Duração da janela da FFT, em s. 32 ms no pulmão (dentro dos 20–50 ms usuais em
           sons respiratórios); 64 ms no coração (melhor resolução em baixa frequência).
   pos     Posição única do microfone. Pulmão na frente direita: entre as posições com 3
           ou mais gravações de teste, foi a de menor erro mediano (3,0 %) e sem erro
           grosseiro (6 de 7 gravações dentro de 10 %; pior caso 13,8 %). A amostra é
           pequena: é um indício, não uma prova. Coração no foco mitral: escolha clínica
           usual (onde a 1ª bulha é mais intensa), sem medida própria de precisão.       */
const MODES = {
  1: {
    name: "Coração", unit: "bpm", hp: 25, lp: 400, sec: 10, major: 1, fmax: 500, win: 0.064,
    pos: {
      id: "mitral",
      n: "Foco mitral (ponta do coração)",
      t: "Apoie o microfone no 5º espaço entre costelas, lado esquerdo, na linha que desce do meio da clavícula.",
    },
    check: "Cada quadrado grande vale 1 s. Para conferir: conte os batimentos (pares de pulsos) em 10 s e multiplique por 6.",
  },
  0: {
    name: "Pulmão", unit: "rpm", hp: 100, lp: 1000, sec: 30, major: 5, fmax: 1000, win: 0.032,
    pos: {
      id: "frente-direita",
      n: "Frente, lado direito",
      t: "Apoie o microfone abaixo da clavícula direita, entre a 2ª e a 3ª costela. Respire pela boca, um pouco mais fundo que o normal.",
    },
    check: "Cada quadrado grande vale 5 s. Para conferir: conte as respirações em 30 s e multiplique por 2.",
  },
};

const ENV_HZ = 50; // valores de envelope por segundo (mesma taxa usada por Springer et al.)
const ENV_N = ENV_HZ * 40; // memória do envelope: 40 s
const SPEC_DB = 40; // faixa dinâmica do espectrograma, em dB: o que estiver 40 dB abaixo do topo fica branco
const MAX_REC_S = 300; // duração máxima de uma gravação, em s

const $ = (id) => document.getElementById(id);
const fmt = (v, digits = 0) => v.toLocaleString("pt-BR", { maximumFractionDigits: digits });

/* =====================================================================================
   2. ESTADO DO PROGRAMA
   ===================================================================================== */

/* Configuração do ADC. Valores iniciais para o ADS1115 em modo simples; são substituídos
   pelo INFO lido do aparelho. MID é o meio da escala (valor que corresponde a 0 V de sinal). */
let FS = 860; // amostras por segundo em uso (nominal ou medida)
let BITS = 15;
let SIGNED = false;
let FULL = false; // true: o conversor usa a escala inteira (conversor interno do ESP32)
let MID = 2 ** (BITS - 1);
let infoKey = ""; // último INFO aplicado, para não reconfigurar a cada repetição
let adcInfo = null; // { fs, bits } informados pelo aparelho; null sem aparelho conectado

let mode = 1; // 1 = coração, 0 = pulmão

/* Velocidade do traçado: 1 = normal, 2 = lenta, 4 = muito lenta. A janela de tempo dos
   gráficos é multiplicada por este fator; mais tempo na tela = traçado andando mais devagar.
   Não altera filtros, áudio nem o cálculo da frequência.                                  */
let slow = 1;
const winSec = () => MODES[mode].sec * slow; // segundos mostrados nos gráficos de som
const majorSec = () => MODES[mode].major * slow; // segundos por divisão do eixo de tempo

/* Faixas de referência da literatura, desenhadas como linhas fixas nos gráficos. São
   valores de adultos em repouso e de sons normais; servem de comparação, não de diagnóstico.
     Frequência cardíaca: 60 a 100 bpm (American Heart Association).
     Frequência respiratória: 12 a 20 respirações por minuto (StatPearls, NBK537306).
     Bulhas B1 e B2: a maior parte da energia fica abaixo de 150 Hz
       (Arnott, Pfeiffer e Tavel, J Biomed Eng 1984;6:121).
     Som pulmonar normal (vesicular): 100 a 1000 Hz, com queda de energia em 200 Hz
       (Bohadana, Izbicki e Kraman, N Engl J Med 2014;370:744).                            */
const REF = {
  1: { lo: 60, hi: 100, yMin: 40, yMax: 160, yStep: 20, hz: [150], band: [0, 150],
       rate: "Esperado em adulto em repouso: 60 a 100 bpm",
       sound: "Faixa verde: até 150 Hz, onde as bulhas B1 e B2 concentram a energia." },
  0: { lo: 12, hi: 20, yMin: 0, yMax: 60, yStep: 10, hz: [100, 200, 1000], band: [100, 1000],
       rate: "Esperado em adulto em repouso: 12 a 20 respirações por minuto",
       sound: "Faixa verde: de 100 a 1000 Hz, faixa do som pulmonar normal. Linha em 200 Hz: a energia cai a partir dela." },
};

/* Origem do sinal */
let dev = null; // dispositivo Bluetooth
let ble = false; // recebendo por Bluetooth
let usb = false; // recebendo por USB
let playT = null; // temporizador de reprodução (autoteste ou arquivo)
let playKind = null; // "cal" ou "file"
const live = () => ble || usb || !!playT;

/* Contadores do enlace */
let lastSeq = null; // último número de sequência recebido
let pkts = 0; // pacotes recebidos
let lost = 0; // pacotes perdidos (saltos no número de sequência)
let samples = 0; // amostras recebidas
let sentSamples = 0; // amostras que o aparelho produziu (recebidas + perdidas)
let t0 = 0; // instante em que a contagem começou
let clip = 0; // amostras saturadas
let clipAt = 0; // instante da última saturação

/* Memórias de desenho e análise (dimensionadas em rebuild) */
let chain = []; // filtro passa-faixa do modo
let dcBlk = null; // passa-altas de 5 Hz para o espectrograma
let DISP, WAVE_N, wave, wi, dispAcc; // forma de onda (até 1000 pontos por segundo)
const env = new Float32Array(ENV_N); // envelope RMS circular
let ei = 0, envCnt = 0, envAcc = 0, sq = 0, sqN = 0, envTick = 0;
let WIN, NFFT, HOP, KD, COLS, spec, sc, hann, winGain, fbuf, ffill, re, im, specTop;
// Projeção da banda não medida (ver pushSpec): KM = nº de faixas medidas; ext = dados do ajuste
let KM, ext;
let rateNow = null; // frequência mostrada (bpm ou rpm), ou null
const hist = []; // últimas estimativas, para a mediana

/* =====================================================================================
   3. FILTROS DIGITAIS
   ===================================================================================== */

/* Seção de 2ª ordem (biquad) na forma direta II transposta. Coeficientes do
   "Audio EQ Cookbook" (R. Bristow-Johnson) para passa-baixas e passa-altas.
   Duas seções em série com Q = 0,5412 e Q = 1,3066 formam um Butterworth de 4ª ordem
   (resposta plana na banda de passagem, como recomenda a CORSA).                        */
class Biquad {
  constructor(type, f, fs, q) {
    const w = (2 * Math.PI * f) / fs;
    const c = Math.cos(w);
    const a = Math.sin(w) / (2 * q);
    const a0 = 1 + a;
    const b0 = type === "lp" ? (1 - c) / 2 : (1 + c) / 2;
    const b1 = type === "lp" ? 1 - c : -(1 + c);
    this.b0 = b0 / a0;
    this.b1 = b1 / a0;
    this.b2 = b0 / a0;
    this.a1 = (-2 * c) / a0;
    this.a2 = (1 - a) / a0;
    this.z1 = 0;
    this.z2 = 0;
  }
  p(x) {
    const y = this.b0 * x + this.z1;
    this.z1 = this.b1 * x - this.a1 * y + this.z2;
    this.z2 = this.b2 * x - this.a2 * y;
    return y;
  }
}
const Q4 = [0.5412, 1.3066];
const butter4 = (type, f, fs) => [new Biquad(type, f, fs, Q4[0]), new Biquad(type, f, fs, Q4[1])];

/* Limite superior efetivo do filtro: nunca acima de 45 % da taxa de amostragem.
   Com o ADS1115 (860 amostras/s) isso dá 387 Hz. Nas gravações de teste, 98 % (mediana)
   da energia do som pulmonar entre 100 e 1000 Hz está abaixo desse limite.              */
const lpEff = () => Math.min(MODES[mode].lp, 0.45 * FS);

/* Recria filtros e memórias. Chamada sempre que muda o modo, a taxa ou a origem do
   sinal, para que nenhum resíduo de uma configuração contamine a seguinte.             */
function rebuild() {
  const M = MODES[mode];
  chain = [...butter4("hp", M.hp, FS), ...butter4("lp", lpEff(), FS)];
  dcBlk = new Biquad("hp", 5, FS, 0.7071);

  DISP = Math.min(1000, FS);
  WAVE_N = winSec() * DISP;
  wave = new Float32Array(WAVE_N);
  wi = 0;
  dispAcc = 0;

  // Janela da FFT: potência de 2 mais próxima da duração pedida; zero-padding até 512.
  WIN = Math.max(32, Math.min(1024, 2 ** Math.round(Math.log2(M.win * FS))));
  NFFT = Math.max(512, WIN);
  HOP = WIN / 2; // 50 % de sobreposição
  const df = FS / NFFT;
  KD = Math.min(NFFT / 2, Math.floor(Math.min(M.fmax, FS / 2) / df));
  KM = KD;
  ext = null;
  /* O espectrograma mostra só o que foi medido, até metade da taxa de amostragem. A
     projeção da banda não medida (projectBand) fica desativada: ext permanece null.      */
  COLS = Math.ceil((winSec() * FS) / HOP);
  spec = new Float32Array(COLS * KD).fill(-200);
  sc = 0;
  ffill = 0;
  specTop = -30;
  hann = Float32Array.from({ length: WIN }, (_, i) => 0.5 - 0.5 * Math.cos((2 * Math.PI * i) / WIN));
  winGain = hann.reduce((a, b) => a + b, 0) / 2; // ganho da janela para uma senoide
  fbuf = new Float32Array(WIN);
  re = new Float32Array(NFFT);
  im = new Float32Array(NFFT);

  env.fill(0);
  ei = envCnt = envAcc = sq = sqN = envTick = 0;
  hist.length = 0;
  rateNow = null;

  lastSeq = null;
  pkts = lost = samples = sentSamples = clip = 0;
  t0 = performance.now();
  fit.length = 0;
  audioReset();

  trend.length = 0;
  $("waveSub").textContent = `Cada divisão vale ${fmt(majorSec())} s.`;
  $("rateRef").textContent = REF[mode].rate;
  $("specRef").textContent = REF[mode].sound;
  showRate();
  methods();
}

/* =====================================================================================
   4. PROCESSAMENTO DE CADA PACOTE
   ===================================================================================== */

/* Recebe um pacote DATA (DataView) vindo do Bluetooth, do USB ou da reprodução.
   Para cada amostra:
     - centra em zero e verifica saturação;
     - guarda o valor cru na gravação, se houver uma em curso;
     - alimenta o espectrograma (sinal cru, só sem o nível contínuo);
     - aplica o filtro do modo e alimenta o áudio, a forma de onda e o envelope.         */
function onPacket(dv) {
  if (dv.byteLength < 4) return;
  const n = (dv.byteLength - 2) >> 1;

  const seq = dv.getUint16(0, true);
  if (lastSeq !== null) {
    const d = (seq - lastSeq) & 0xffff;
    if (d > 1) {
      lost += d - 1;
      sentSamples += (d - 1) * n; // o aparelho produziu essas amostras, mesmo sem chegarem
    }
  }
  lastSeq = seq;
  pkts++;
  sentSamples += n;

  /* Saturação. Lado de baixo: valor no zero da escala (0 V). Lado de cima: com a entrada
     em modo simples a escala vai a 4,096 V, mas o circuito é alimentado com 3,3 V e não
     passa disso; por isso o limite de cima é 80 % da escala (3,28 V), e não o fim dela.   */
  const lim = MID - 3;
  const limHi = SIGNED || FULL ? lim : 0.6 * MID;
  for (let i = 0; i < n; i++) {
    let x = SIGNED ? dv.getInt16(2 + 2 * i, true) : dv.getUint16(2 + 2 * i, true) - MID;
    samples++;
    if (x <= -lim || x >= limHi) {
      clip++;
      clipAt = performance.now();
    }
    if (rec) {
      rec.raw.push(x);
      if (rec.raw.length >= FS * MAX_REC_S) stopRec();
    }

    for (const f of chain) x = f.p(x);
    pushSpec(x); // o espectrograma mostra o mesmo sinal filtrado que se ouve e se vê no traçado
    audioPush(x);

    // Forma de onda: no máximo DISP pontos por segundo (acumulador de fração, vale para qualquer FS)
    dispAcc += DISP;
    if (dispAcc >= FS) {
      dispAcc -= FS;
      wave[wi] = x;
      wi = (wi + 1) % WAVE_N;
    }

    // Envelope: valor RMS a cada 1/50 s
    sq += x * x;
    sqN++;
    envAcc += ENV_HZ;
    if (envAcc >= FS) {
      envAcc -= FS;
      env[ei] = Math.sqrt(sq / sqN);
      ei = (ei + 1) % ENV_N;
      envCnt++;
      sq = sqN = 0;
      if (++envTick >= ENV_HZ) {
        envTick = 0;
        estimate(); // uma estimativa por segundo
      }
    }
  }
}

/* FFT radix-2 no lugar (Cooley–Tukey). re e im têm comprimento potência de 2. */
function fft(re, im) {
  const n = re.length;
  for (let i = 1, j = 0; i < n; i++) {
    let bit = n >> 1;
    for (; j & bit; bit >>= 1) j ^= bit;
    j ^= bit;
    if (i < j) {
      let t = re[i]; re[i] = re[j]; re[j] = t;
      t = im[i]; im[i] = im[j]; im[j] = t;
    }
  }
  for (let len = 2; len <= n; len <<= 1) {
    const a = (-2 * Math.PI) / len;
    const wr = Math.cos(a);
    const ws = Math.sin(a);
    for (let i = 0; i < n; i += len) {
      let cr = 1, ci = 0;
      for (let j = 0; j < len / 2; j++) {
        const p = i + j;
        const q = p + len / 2;
        const vr = re[q] * cr - im[q] * ci;
        const vi = re[q] * ci + im[q] * cr;
        re[q] = re[p] - vr; im[q] = im[p] - vi;
        re[p] += vr; im[p] += vi;
        const t = cr * wr - ci * ws;
        ci = cr * ws + ci * wr;
        cr = t;
      }
    }
  }
}

/* Espectrograma: a cada HOP amostras calcula o espectro das últimas WIN amostras com
   janela de Hann e guarda uma coluna em dB relativos ao fundo de escala (0 dB = senoide
   que ocupa toda a faixa do ADC). Usar dB relativos ao fundo de escala torna os números
   independentes do ganho de exibição e comparáveis entre medições.                      */
function pushSpec(x) {
  fbuf[ffill++] = x;
  if (ffill < WIN) return;

  re.fill(0);
  im.fill(0);
  for (let i = 0; i < WIN; i++) re[i] = fbuf[i] * hann[i];
  fft(re, im);

  const base = sc * KD;
  const norm = 1 / (winGain * MID) ** 2;
  let colMax = -200;
  for (let k = 0; k < KM; k++) {
    const db = 10 * Math.log10((re[k] * re[k] + im[k] * im[k]) * norm + 1e-20);
    spec[base + k] = db;
    if (k > 2 && db > colMax) colMax = db;
  }
  if (ext) projectBand(base);
  // Topo da escala de cinza: sobe rápido com o sinal e desce devagar (0,01 dB por coluna)
  specTop += colMax > specTop ? (colMax - specTop) * 0.3 : -0.01;

  sc = (sc + 1) % COLS;
  fbuf.copyWithin(0, HOP);
  ffill = WIN - HOP;
}

/* Projeção da banda não medida (só no pulmão, quando a taxa não chega a 1 kHz).
   O som pulmonar normal é ruído de banda larga cujo nível cai de forma aproximadamente
   linear em dB contra o logaritmo da frequência. Por isso, em cada coluna:
     1. ajusta-se por mínimos quadrados a reta  nível(dB) = a + b·log2(f)  às faixas
        medidas entre 150 e 380 Hz (b é a inclinação em dB por oitava, limitada a b <= 0);
     2. o nível médio e a inclinação são suavizados no tempo (média exponencial de 1 s),
        porque o espectro de uma janela só é muito ruidoso;
     3. a reta é prolongada até 1000 Hz.
   Conferido contra o conteúdo verdadeiro de 25 gravações (as mesmas amostradas a 4 kHz):
   erro absoluto mediano de 1,1 dB em 400–550 Hz, 2,3 dB em 550–750 Hz e 3,7 dB em
   750–1000 Hz; na pior gravação, 3,4, 6,8 e 10,1 dB (testes/projecao.mjs).
   LIMITE: é uma estimativa do ruído de fundo da respiração, não uma medição. Um som que
   só exista acima de 387 Hz (um sibilo agudo, por exemplo) NÃO aparece. Por isso a região
   é desenhada hachurada e rotulada, e o áudio e a gravação continuam só com o que foi medido. */
function projectBand(base) {
  const e = ext;
  let yMean = 0;
  for (let k = e.k0; k <= e.k1; k++) yMean += spec[base + k];
  yMean /= e.k1 - e.k0 + 1;
  let sxy = 0;
  for (let k = e.k0; k <= e.k1; k++) sxy += (e.X[k] - e.xMean) * (spec[base + k] - yMean);
  const b = Math.min(0, sxy / e.sxx);
  if (!e.started) {
    e.y = yMean;
    e.b = b;
    e.started = true;
  } else {
    e.y += e.alpha * (yMean - e.y);
    e.b += e.alpha * (b - e.b);
  }
  for (let k = KM; k < KD; k++) spec[base + k] = e.y + e.b * (e.X[k] - e.xMean);
}

/* =====================================================================================
   5. FREQUÊNCIA CARDÍACA E RESPIRATÓRIA (o único valor calculado além do som)
   ===================================================================================== */

/* Os dois métodos partem do LOGARITMO do envelope RMS. Motivo: nas gravações reais, um
   estalo ou uma batida isolada tem amplitude muito maior que a respiração e dominava a
   conta; o logaritmo comprime esses picos. Com o envelope linear, calibrado só com sinais
   sintéticos, a frequência respiratória acertava cerca de 8 de 25 gravações reais (erro
   até 10 %); com o método abaixo, 19 de 25.

   Coração: autocorrelação do log do envelope em janela de 10 s, atrasos de 0,4 a 1,5 s
   (40 a 150 bpm). Um sinal periódico repete o pico em T, 2T, 3T…; fica-se com o menor
   atraso cujo pico chega a 70 % do maior. Resultado nos testes: de 32 gravações com leitura,
   30 ficaram com erro até 5 %; erro mediano de 1,1 %.

   Pulmão: frequência do maior pico do espectro do log do envelope entre 0,15 e 1 Hz
   (9 a 60 rpm), em janela de 12 a 30 s. Resultado: 19 de 25 com erro até 10 %, erro mediano de 3,3 %.

   Em ambos mostra-se a mediana das 5 últimas estimativas, para não oscilar.             */

/* Últimos n valores do envelope, em logaritmo. O piso (5 % da mediana) evita log de zero
   e limita o peso dos trechos de silêncio.                                              */
function logEnv(n) {
  const x = new Float32Array(n);
  for (let i = 0; i < n; i++) x[i] = env[(ei - n + i + 2 * ENV_N) % ENV_N];
  const floor = 0.05 * [...x].sort((a, b) => a - b)[n >> 1] + 1e-9;
  for (let i = 0; i < n; i++) x[i] = Math.log(x[i] + floor);
  return x;
}

/* Pico da autocorrelação normalizada de x entre os atrasos lmin e lmax (em amostras).
   Devolve { lag, r } com o atraso refinado por interpolação parabólica, ou null.        */
function acPeak(x, lmin, lmax, rel) {
  const W = x.length;
  let mean = 0;
  for (let i = 0; i < W; i++) mean += x[i];
  mean /= W;
  let r0 = 0;
  for (let i = 0; i < W; i++) {
    x[i] -= mean;
    r0 += x[i] * x[i];
  }
  if (r0 <= 0) return null;

  const r = new Float32Array(lmax + 2);
  for (let l = lmin - 1; l <= lmax + 1; l++) {
    let s = 0;
    for (let i = 0; i < W - l; i++) s += x[i] * x[i + l];
    r[l] = s / (W - l) / (r0 / W);
  }
  const isPeak = (l) => r[l] > 0 && r[l] >= r[l - 1] && r[l] >= r[l + 1];

  let best = 0, bl = 0;
  for (let l = lmin; l <= lmax; l++) {
    if (isPeak(l) && r[l] > best) {
      best = r[l];
      bl = l;
    }
  }
  if (!bl) return null;
  for (let l = lmin; l < bl; l++) {
    if (isPeak(l) && r[l] >= rel * best) {
      bl = l;
      best = r[l];
      break;
    }
  }
  const den = r[bl - 1] - 2 * r[bl] + r[bl + 1];
  const off = den < 0 ? (0.5 * (r[bl - 1] - r[bl + 1])) / den : 0;
  return { lag: bl + off, r: best };
}

const RN = 8192; // pontos da FFT do envelope: resolução de 0,37 rpm
const rre = new Float32Array(RN);
const rim = new Float32Array(RN);

function heartPerMin() {
  const W = 10 * ENV_HZ;
  if (envCnt < W) return undefined; // ainda não há 10 s de sinal
  const p = acPeak(logEnv(W), Math.round(0.4 * ENV_HZ), Math.round(1.5 * ENV_HZ), 0.7);
  return p && p.r >= 0.15 ? (60 * ENV_HZ) / p.lag : null;
}

function breathsPerMin() {
  const W = Math.min(envCnt, 30 * ENV_HZ);
  if (W < 12 * ENV_HZ) return undefined; // ainda não há 12 s de sinal
  const x = logEnv(W);

  // Remove a tendência com uma reta de mínimos quadrados (o nível médio varia com a pressão do microfone)
  let sx = 0, sy = 0, sxx = 0, sxy = 0;
  for (let i = 0; i < W; i++) {
    sx += i; sy += x[i]; sxx += i * i; sxy += i * x[i];
  }
  const b = (W * sxy - sx * sy) / (W * sxx - sx * sx);
  const a = (sy - b * sx) / W;

  rre.fill(0);
  rim.fill(0);
  for (let i = 0; i < W; i++) {
    rre[i] = (x[i] - a - b * i) * (0.5 - 0.5 * Math.cos((2 * Math.PI * i) / W));
  }
  fft(rre, rim);

  const df = ENV_HZ / RN;
  const k0 = Math.ceil(0.15 / df);
  const k1 = Math.floor(1 / df);
  const P = (k) => rre[k] * rre[k] + rim[k] * rim[k];
  let kb = k0, pb = 0, total = 0;
  for (let k = k0; k <= k1; k++) {
    const p = P(k);
    total += p;
    if (p > pb) {
      pb = p;
      kb = k;
    }
  }
  if (pb <= (2 * total) / (k1 - k0 + 1)) return null; // nenhum pico se destaca: sem leitura

  const l = P(kb - 1);
  const r = P(kb + 1);
  const den = l - 2 * pb + r;
  return 60 * df * (kb + (den < 0 ? (0.5 * (l - r)) / den : 0));
}

/* Histórico para o gráfico "Frequência ao longo do tempo": um ponto por segundo, com o
   mesmo valor mostrado no número grande (mediana das 5 últimas estimativas).             */
const trend = [];

function estimate() {
  const v = mode ? heartPerMin() : breathsPerMin();
  if (v === undefined) return;

  if (v === null) {
    // Sem periodicidade clara: esvazia aos poucos em vez de manter um número velho na tela
    hist.shift();
    if (!hist.length) rateNow = null;
  } else {
    hist.push(v);
    if (hist.length > 5) hist.shift();
    rateNow = Math.round([...hist].sort((a, b) => a - b)[hist.length >> 1]);
  }
  trend.push({ t: performance.now(), v: rateNow });
  if (trend.length > 1500) trend.shift();
  showRate();
}

function showRate() {
  const el = $("rate");
  el.textContent = "";
  if (!live()) return;
  const small = document.createElement("small");
  if (rateNow) {
    el.append(rateNow + " ");
    small.textContent = MODES[mode].unit;
  } else {
    small.textContent = "medindo…";
  }
  el.append(small);
}

/* =====================================================================================
   6. OUVIR (áudio ao vivo do sinal filtrado)
   ===================================================================================== */

/* O navegador não reproduz áudio abaixo de alguns milhares de amostras por segundo, e o
   ADS1115 entrega 860. Por isso o sinal é reamostrado por um fator inteiro U até pelo
   menos 8000 amostras/s: interpolação linear seguida de um passa-baixas de 4ª ordem em
   0,45·FS, que remove as imagens espectrais criadas pela interpolação.
   Um controle automático de ganho leva o pico para 60 % da escala.
   Os blocos de 100 ms são agendados com 150 ms de folga; se a fila passar de 0,8 s
   (relógios diferentes no aparelho e no celular), o bloco é descartado.                 */
let actx = null;
let aNext = 0; // instante de início do próximo bloco
let aChunk = [];
let aPeak = 1;
let aPrev = 0; // última amostra do bloco anterior (para a interpolação)
let aUp = 1; // fator de reamostragem
let aLp = []; // filtro anti-imagem

function audioReset() {
  aChunk = [];
  aPrev = 0;
  aUp = Math.max(1, Math.ceil(8000 / FS));
  aLp = aUp > 1 ? butter4("lp", 0.45 * FS, FS * aUp) : [];
}

function upsample(block, gain) {
  const out = new Float32Array(block.length * aUp);
  let o = 0;
  for (const cur of block) {
    for (let u = 1; u <= aUp; u++) {
      let y = aPrev + ((cur - aPrev) * u) / aUp;
      for (const f of aLp) y = f.p(y);
      out[o++] = y * gain;
    }
    aPrev = cur;
  }
  return out;
}

function audioPush(x) {
  if (!actx) return;
  aChunk.push(x);
  if (aChunk.length < Math.round(FS / 10)) return;

  let pk = 1;
  for (const v of aChunk) pk = Math.max(pk, Math.abs(v));
  aPeak = Math.max(pk, aPeak * 0.97);
  const data = upsample(aChunk, 0.6 / aPeak);
  aChunk = [];

  try {
    const buf = actx.createBuffer(1, data.length, FS * aUp);
    buf.getChannelData(0).set(data);
    const now = actx.currentTime;
    if (aNext < now + 0.02) aNext = now + 0.15;
    if (aNext - now < 0.8) {
      const src = actx.createBufferSource();
      src.buffer = buf;
      src.connect(actx.destination);
      src.start(aNext);
      aNext += data.length / (FS * aUp);
    }
  } catch (e) {
    setAudio(false);
    help("Este navegador não conseguiu tocar o áudio: " + e.message, true);
  }
}

function setAudio(on) {
  if (on && !actx) {
    actx = new (window.AudioContext || window.webkitAudioContext)();
    aNext = 0;
    aPeak = 1;
    audioReset();
  }
  if (!on && actx) {
    actx.close();
    actx = null;
  }
  $("bAud").setAttribute("aria-pressed", on);
  $("bAud").textContent = on ? "Ouvindo" : "Ouvir";
}

/* =====================================================================================
   7. GRAVAR (arquivo WAV do sinal cru)
   ===================================================================================== */

/* Grava-se o sinal CRU, antes de qualquer filtro digital, para que a gravação possa ser
   reanalisada em outro programa (Audacity, MATLAB, Python) sem depender deste app.
   Formato: WAV PCM de 16 bits, mono, na taxa de amostragem em uso. A amostra é alinhada
   aos bits mais significativos da palavra de 16 bits, como recomenda a CORSA.           */
let rec = null;
let player = null; // contexto de áudio da reprodução de uma gravação

function wavBlob(raw, fs, bits) {
  const n = raw.length;
  const buf = new ArrayBuffer(44 + 2 * n);
  const v = new DataView(buf);
  const text = (o, s) => {
    for (let i = 0; i < s.length; i++) v.setUint8(o + i, s.charCodeAt(i));
  };
  text(0, "RIFF"); v.setUint32(4, 36 + 2 * n, true);
  text(8, "WAVE"); text(12, "fmt ");
  v.setUint32(16, 16, true); // tamanho do bloco fmt
  v.setUint16(20, 1, true); // PCM
  v.setUint16(22, 1, true); // 1 canal
  v.setUint32(24, fs, true);
  v.setUint32(28, fs * 2, true); // bytes por segundo
  v.setUint16(32, 2, true); // bytes por amostra
  v.setUint16(34, 16, true); // bits por amostra
  text(36, "data"); v.setUint32(40, 2 * n, true);
  const shift = 2 ** (16 - bits);
  for (let i = 0; i < n; i++) {
    v.setInt16(44 + 2 * i, Math.max(-32768, Math.min(32767, raw[i] * shift)), true);
  }
  return new Blob([buf], { type: "audio/wav" });
}

/* Toca uma gravação pelo mesmo caminho do áudio ao vivo (filtro do modo + reamostragem),
   porque um WAV a 860 amostras/s pode não tocar no reprodutor nativo do navegador.      */
function playRecording(item) {
  if (player) player.close();
  player = new (window.AudioContext || window.webkitAudioContext)();
  const M = MODES[item.mode];
  const up = Math.max(1, Math.ceil(8000 / item.fs));
  const filters = [
    ...butter4("hp", M.hp, item.fs),
    ...butter4("lp", Math.min(M.lp, 0.45 * item.fs), item.fs),
  ];
  const anti = up > 1 ? butter4("lp", 0.45 * item.fs, item.fs * up) : [];
  const out = new Float32Array(item.raw.length * up);
  let prev = 0, o = 0, pk = 1e-9;
  for (let x of item.raw) {
    for (const f of filters) x = f.p(x);
    for (let u = 1; u <= up; u++) {
      let y = prev + ((x - prev) * u) / up;
      for (const f of anti) y = f.p(y);
      out[o++] = y;
      // ignora o primeiro meio segundo ao medir o pico (transitório do filtro)
      if (o > (item.fs * up) / 2) pk = Math.max(pk, Math.abs(y));
    }
    prev = x;
  }
  for (let i = 0; i < out.length; i++) out[i] = Math.max(-1, Math.min(1, (out[i] * 0.6) / pk));
  const buf = player.createBuffer(1, out.length, item.fs * up);
  buf.getChannelData(0).set(out);
  const src = player.createBufferSource();
  src.buffer = buf;
  src.connect(player.destination);
  src.start();
}

function startRec() {
  if (!live()) {
    help("Conecte o estetoscópio antes de gravar.", true);
    return;
  }
  const known = ble || usb ? adcKnown(adcInfo) : null;
  rec = { raw: [], fs: FS, bits: BITS, mode, t0: performance.now(), adc: known ? known.name : "" };
  $("bRec").setAttribute("aria-pressed", true);
}

function stopRec() {
  if (!rec) return;
  const r = rec;
  rec = null;
  $("bRec").setAttribute("aria-pressed", false);
  $("bRec").textContent = "Gravar";
  if (r.raw.length < r.fs / 2) return; // menos de meio segundo: descarta

  const M = MODES[r.mode];
  const d = new Date();
  const two = (v) => String(v).padStart(2, "0");
  const clock = `${two(d.getHours())}:${two(d.getMinutes())}:${two(d.getSeconds())}`;
  const stamp = `${d.getFullYear()}-${two(d.getMonth() + 1)}-${two(d.getDate())}_${clock.replace(/:/g, "-")}`;
  const item = { raw: r.raw, fs: r.fs, mode: r.mode };

  const li = document.createElement("li");
  const text = document.createElement("span");
  text.textContent =
    `${clock}, ${M.name.toLowerCase()}, ${M.pos.n.toLowerCase()}, ${fmt(r.raw.length / r.fs)} s` +
    (r.adc ? `, ${r.adc}` : "") +
    (rateNow ? `, ${rateNow} ${M.unit}` : "");
  const bPlay = document.createElement("button");
  bPlay.textContent = "Tocar";
  bPlay.onclick = () => playRecording(item);
  const link = document.createElement("a");
  link.href = URL.createObjectURL(wavBlob(r.raw, r.fs, r.bits));
  link.download = `ausculta_${r.mode ? "coracao" : "pulmao"}_${M.pos.id}_${stamp}_${r.adc ? r.adc + "_" : ""}${r.fs}Hz.wav`;
  link.textContent = "Baixar";
  link.className = "btn";
  li.append(text, bPlay, link);
  $("recs").prepend(li);
}

/* =====================================================================================
   8. DESENHO DOS DOIS GRÁFICOS
   ===================================================================================== */

/* As duas vistas usam as mesmas margens e a mesma janela de tempo, de modo que um evento
   na forma de onda fica exatamente acima do mesmo evento no espectrograma.
   Forma de onda: papel quadriculado como o de um registrador (linhas finas e grossas),
   para que a frequência possa ser conferida contando quadrados.
   Espectrograma: tons de cinza (claro = fraco, escuro = intenso), a forma clássica do
   sonograma, com a escala em dB indicada abaixo do gráfico.                             */
const PAD = { l: 46, r: 6, t: 6, b: 20 }; // margens em pixels CSS
const GRID_STRONG = "rgba(47,143,107,.55)";
const GRID_WEAK = "rgba(47,143,107,.2)";
const REF_COLOR = "#0b6b3a"; // linhas e faixas de referência da literatura

function plot(canvas) {
  const box = canvas.getBoundingClientRect();
  const d = window.devicePixelRatio || 1;
  const W = Math.round(box.width * d);
  const H = Math.round(box.height * d);
  if (canvas.width !== W || canvas.height !== H) {
    canvas.width = W;
    canvas.height = H;
  }
  return {
    g: canvas.getContext("2d"), d, W, H,
    x: PAD.l * d, y: PAD.t * d,
    w: W - (PAD.l + PAD.r) * d, h: H - (PAD.t + PAD.b) * d,
  };
}

function label(p, text, X, Y, align, baseline) {
  p.g.fillStyle = "#5f6368";
  p.g.font = `${11 * p.d}px "Helvetica Neue",Helvetica,Arial,sans-serif`;
  p.g.textAlign = align;
  p.g.textBaseline = baseline;
  p.g.fillText(text, X, Y);
}

function line(p, x1, y1, x2, y2, color, width) {
  p.g.strokeStyle = color;
  p.g.lineWidth = width;
  p.g.beginPath();
  p.g.moveTo(x1, y1);
  p.g.lineTo(x2, y2);
  p.g.stroke();
}

/* Eixo de tempo: "agora" à direita, passado à esquerda. */
function timeAxis(p, withGrid) {
  const { d, x, y, w, h } = p;
  const T = winSec();
  const major = majorSec();
  if (withGrid) {
    // Só as divisões principais: o traço fica mais limpo e a contagem continua possível
    for (let i = 0; i <= T / major + 1e-6; i++) {
      const X = Math.round(x + ((i * major) / T) * w) + 0.5;
      line(p, X, y, X, y + h, GRID_WEAK, Math.max(1, d * 0.6));
    }
  }
  const step = mode && w / d < 420 ? 2 * major : major; // em telas estreitas, menos rótulos
  for (let s = 0; s <= T + 1e-6; s += step) {
    const X = Math.min(x + w - 14 * d, Math.max(x + 12 * d, x + w - (s / T) * w));
    label(p, s === 0 ? "agora" : `−${s} s`, X, y + h + 5 * d, "center", "top");
  }
}

/* Escalas verticais permitidas, em fração do fundo de escala. Passos fixos (e não ajuste
   contínuo) para que o rótulo do eixo seja sempre um número redondo.                    */
const SCALES = [0.005, 0.01, 0.02, 0.05, 0.1, 0.2, 0.5, 1];

function drawWave() {
  const p = plot($("wave"));
  const { g, d, x, y, w, h } = p;
  g.fillStyle = "#fff";
  g.fillRect(0, 0, p.W, p.H);

  let peak = 0;
  for (let i = 0; i < WAVE_N; i++) peak = Math.max(peak, Math.abs(wave[i]));
  const scale = SCALES.find((s) => s * MID >= peak * 1.05) || 1;
  const top = scale * MID;

  timeAxis(p, true);
  line(p, x, Math.round(y + h / 2) + 0.5, x + w, Math.round(y + h / 2) + 0.5, GRID_STRONG, Math.max(1, d * 0.6));
  g.strokeStyle = "#000";
  g.lineWidth = d;
  g.strokeRect(x + 0.5, y + 0.5, w - 1, h - 1);
  const pct = fmt(scale * 100, 1) + " %";
  label(p, "+" + pct, x - 5 * d, y + 2 * d, "right", "top");
  label(p, "0", x - 5 * d, y + h / 2, "right", "middle");
  label(p, "−" + pct, x - 5 * d, y + h - 2 * d, "right", "bottom");

  // Uma coluna de pixels = mínimo e máximo das amostras daquele intervalo (não perde picos)
  g.strokeStyle = "#000";
  g.lineWidth = Math.max(1, 1.1 * d);
  g.beginPath();
  const cols = Math.floor(w);
  const per = WAVE_N / cols;
  for (let c = 0; c < cols; c++) {
    const a = Math.floor(c * per);
    const b = Math.max(a + 1, Math.floor((c + 1) * per));
    let lo = Infinity, hi = -Infinity;
    for (let i = a; i < b; i++) {
      const v = wave[(wi + i) % WAVE_N];
      if (v < lo) lo = v;
      if (v > hi) hi = v;
    }
    const X = x + c + 0.5;
    g.moveTo(X, y + h / 2 - ((hi / top) * h) / 2);
    g.lineTo(X, y + h / 2 - ((lo / top) * h) / 2 + 0.6);
  }
  g.stroke();
}

/* Frequência ao longo do tempo. Eixo vertical fixo por modo, para que a posição do traço
   tenha sempre o mesmo significado. A faixa verde é o intervalo esperado da literatura. */
function drawTrend() {
  const p = plot($("trend"));
  const { g, d, x, y, w, h } = p;
  const R = REF[mode];
  const T = 6 * MODES[mode].sec; // 60 s no coração e 180 s no pulmão, em qualquer velocidade
  g.fillStyle = "#fff";
  g.fillRect(0, 0, p.W, p.H);
  const Yof = (v) => y + h - ((v - R.yMin) / (R.yMax - R.yMin)) * h;

  // Faixa esperada
  g.fillStyle = "rgba(11,107,58,.10)";
  g.fillRect(x, Yof(R.hi), w, Yof(R.lo) - Yof(R.hi));
  g.setLineDash([6 * d, 4 * d]);
  for (const v of [R.lo, R.hi]) {
    const Y = Math.round(Yof(v)) + 0.5;
    line(p, x, Y, x + w, Y, REF_COLOR, Math.max(1, 1.2 * d));
  }
  g.setLineDash([]);

  for (let v = R.yMin; v <= R.yMax + 1e-6; v += R.yStep) {
    const Y = Math.round(Yof(v)) + 0.5;
    line(p, x, Y, x + w, Y, GRID_WEAK, Math.max(1, d * 0.6));
    label(p, String(v), x - 5 * d, Math.min(y + h - 6 * d, Math.max(y + 6 * d, Y)), "right", "middle");
  }
  for (let i = 0; i <= 6; i++) {
    const sgn = (i * T) / 6;
    const X = Math.min(x + w - 14 * d, Math.max(x + 12 * d, x + w - (i / 6) * w));
    label(p, i === 0 ? "agora" : `−${fmt(sgn)} s`, X, y + h + 5 * d, "center", "top");
  }
  g.strokeStyle = "#000";
  g.lineWidth = d;
  g.strokeRect(x + 0.5, y + 0.5, w - 1, h - 1);

  // Traço: une pontos consecutivos; falha de leitura interrompe a linha
  const now = performance.now();
  g.strokeStyle = "#000";
  g.fillStyle = "#000";
  g.lineWidth = Math.max(1, 1.6 * d);
  g.beginPath();
  let pen = false, lastT = 0;
  for (const q of trend) {
    const age = (now - q.t) / 1000;
    if (age > T || !q.v) { pen = false; continue; }
    const X = x + w - (age / T) * w;
    const Y = Yof(Math.max(R.yMin, Math.min(R.yMax, q.v)));
    if (pen && q.t - lastT < 2500) g.lineTo(X, Y); else g.moveTo(X, Y);
    pen = true;
    lastT = q.t;
  }
  g.stroke();
  const last = trend[trend.length - 1];
  if (last && last.v && now - last.t < 2500) {
    g.beginPath();
    g.arc(x + w - 2 * d, Yof(Math.max(R.yMin, Math.min(R.yMax, last.v))), 3 * d, 0, 2 * Math.PI);
    g.fill();
  }
}

/* Frequência de pico do som, em Hz: a faixa de frequência com mais energia, na média de
   toda a janela mostrada, dentro da banda do modo. Resolução: FS/NFFT (1,7 Hz a 860/s).
   Só vale com sinal presente; sem sinal devolve null.                                    */
function peakHz() {
  if (!live() || !KD) return null;
  const df = FS / NFFT;
  const k0 = Math.max(1, Math.ceil(MODES[mode].hp / df));
  const k1 = Math.min(KD - 1, Math.floor(lpEff() / df));
  let best = -1, bestP = 0, total = 0;
  for (let k = k0; k <= k1; k++) {
    let pw = 0;
    for (let c = 0; c < COLS; c++) pw += 10 ** (spec[c * KD + k] / 10);
    total += pw;
    if (pw > bestP) { bestP = pw; best = k; }
  }
  if (best < 0 || !(total > 1e-12 * COLS)) return null;
  return best * df;
}

function showPeak() {
  const el = $("peak");
  const f = peakHz();
  el.textContent = "";
  if (f === null) return;
  const small = document.createElement("small");
  small.textContent = "Hz";
  el.append(fmt(f) + " ", small);
}

let specImg = null;
let specBusy = false;

function drawSpec() {
  if (specBusy) return;
  const p = plot($("spec"));
  const { g, d, x, y, w, h } = p;
  if (!specImg || specImg.width !== COLS || specImg.height !== KD) specImg = new ImageData(COLS, KD);

  // Topo da escala arredondado para cima em passos de 10 dB: rótulos estáveis
  const top = Math.ceil(specTop / 10) * 10;
  const bottom = top - SPEC_DB;
  const px = specImg.data;
  for (let c = 0; c < COLS; c++) {
    const col = (sc + c) % COLS;
    for (let k = 0; k < KD; k++) {
      const t = Math.max(0, Math.min(1, (spec[col * KD + k] - bottom) / SPEC_DB));
      const gray = 255 - Math.round(255 * t);
      const q = 4 * ((KD - 1 - k) * COLS + c);
      px[q] = px[q + 1] = px[q + 2] = gray;
      px[q + 3] = 255;
    }
  }

  specBusy = true;
  createImageBitmap(specImg)
    .then((bmp) => {
      specBusy = false;
      g.fillStyle = "#fff";
      g.fillRect(0, 0, p.W, p.H);
      g.imageSmoothingEnabled = true;
      g.drawImage(bmp, x, y, w, h);
      bmp.close();

      const fmax = (KD * FS) / NFFT;
      const step = fmax <= 500 ? 100 : 200;
      for (let f = 0; f <= fmax + 1; f += step) {
        const Y = Math.round(y + h - (f / fmax) * h) + 0.5;
        line(p, x, Y, x + w, Y, "rgba(47,143,107,.35)", Math.max(1, d * 0.6));
        label(p, f + (f ? "" : " Hz"), x - 5 * d, Math.min(y + h - 6 * d, Math.max(y + 6 * d, Y)), "right", "middle");
      }
      // Faixa esperada da literatura (ver REF): verde translúcido sobre o espectrograma
      {
        const [f0, f1] = REF[mode].band;
        const Y1 = y + h - (Math.min(f1, fmax) / fmax) * h;
        const Y0 = y + h - (Math.min(f0, fmax) / fmax) * h;
        g.fillStyle = "rgba(11,170,90,.16)";
        g.fillRect(x, Y1, w, Y0 - Y1);
      }
      g.setLineDash([6 * d, 4 * d]);
      for (const f of REF[mode].hz) {
        if (f >= fmax) continue;
        const Y = Math.round(y + h - (f / fmax) * h) + 0.5;
        line(p, x, Y, x + w, Y, REF_COLOR, Math.max(1, 1.2 * d));
      }
      g.setLineDash([]);
      if (ext) {
        // Região projetada: véu claro, hachura e rótulo, para nunca ser confundida com medição
        const yLim = y + h - (KM / KD) * h;
        g.save();
        g.beginPath();
        g.rect(x, y, w, yLim - y);
        g.clip();
        g.fillStyle = "rgba(255,255,255,.25)";
        g.fillRect(x, y, w, yLim - y);
        g.strokeStyle = "rgba(47,143,107,.45)";
        g.lineWidth = Math.max(1, d * 0.7);
        g.beginPath();
        for (let X = x - h; X < x + w; X += 9 * d) {
          g.moveTo(X, yLim);
          g.lineTo(X + (yLim - y), y);
        }
        g.stroke();
        g.restore();
        g.setLineDash([5 * d, 4 * d]);
        line(p, x, yLim, x + w, yLim, "#000", d);
        g.setLineDash([]);
        const text = `acima de ${fmt(lpEff())} Hz: estimativa, não medição`;
        g.font = `${11 * d}px "Helvetica Neue",Helvetica,Arial,sans-serif`;
        g.fillStyle = "#fff";
        g.fillRect(x + 4 * d, y + 4 * d, g.measureText(text).width + 8 * d, 16 * d);
        label(p, text, x + 8 * d, y + 12 * d, "left", "middle");
        g.fillStyle = "#000";
        g.fillText(text, x + 8 * d, y + 12 * d);
      }
      g.strokeStyle = "#000";
      g.lineWidth = d;
      g.strokeRect(x + 0.5, y + 0.5, w - 1, h - 1);
      timeAxis(p, false);
      $("dbLo").textContent = `${bottom} dB (claro)`;
      $("dbHi").textContent = `${top} dB re fundo de escala (escuro)`;
    })
    .catch(() => {
      specBusy = false;
    });
}

/* =====================================================================================
   9. TAXA REAL DE AMOSTRAGEM, LINHA DE MÉTODO E AVISOS
   ===================================================================================== */

/* O oscilador interno do ADS1115 pode desviar até ±10 % da taxa nominal (datasheet), e
   todo valor em Hz, bpm ou rpm depende da taxa verdadeira. O app mede essa taxa: guarda,
   uma vez por segundo, o par (tempo, amostras produzidas pelo aparelho) e ajusta uma reta
   por mínimos quadrados; a inclinação é a taxa real em amostras por segundo.
   "Amostras produzidas" inclui as de pacotes perdidos (deduzidas do número de sequência),
   para que a perda de pacotes não seja confundida com um ADC lento.
   Se a taxa medida diferir mais de 1,5 % da usada, o app passa a usar a medida.
   Teste: ADC simulado a 946/s com firmware declarando 860/s -> o app corrigiu para 946 e
   um tom de 100 Hz apareceu em 99,8 Hz.                                                 */
const fit = [];
let fsMeas = null;
let fsSeen = null; // última taxa medida com pelo menos 15 s de dados; vale até desconectar

function trackRate(now) {
  if (!(ble || usb)) {
    fit.length = 0;
    fsMeas = null;
    fsSeen = null;
    return;
  }
  fit.push([now / 1000, sentSamples]);
  if (fit.length > 30) fit.shift();
  if (fit.length < 10) return;

  let mx = 0, my = 0;
  for (const [x, y] of fit) {
    mx += x;
    my += y;
  }
  mx /= fit.length;
  my /= fit.length;
  let num = 0, den = 0;
  for (const [x, y] of fit) {
    num += (x - mx) * (y - my);
    den += (x - mx) ** 2;
  }
  fsMeas = num / den;
  if (fit.length >= 15 && fsMeas > 200) fsSeen = fsMeas;

  if (fit.length >= 15 && fsMeas > 200 && Math.abs(fsMeas - FS) / FS > 0.015) {
    const f = Math.round(fsMeas);
    setRate(f);
    help(`Taxa real medida: ${fmt(f)} amostras por segundo. O app passou a usá-la.`);
  }
}

/* Linha de método: tudo o que é preciso para reproduzir os dois gráficos, mais o que foi
   realmente medido no enlace. Os avisos só aparecem quando há algo a corrigir.           */
function methods() {
  const M = MODES[mode];
  const elapsed = (performance.now() - t0) / 1000;
  const sps = samples / elapsed;
  const on = live() && elapsed > 3;
  const lossPct = (100 * lost) / Math.max(1, pkts + lost);

  $("meth").textContent =
    `Método: ${fmt(FS)} amostras/s, ${BITS} bits; filtro Butterworth de 4ª ordem, ` +
    `${M.hp} a ${fmt(lpEff())} Hz; espectrograma com janela de Hann de ` +
    `${fmt((1000 * WIN) / FS)} ms e 50 % de sobreposição.` +
    (ext
      ? ` Com ${fmt(FS)} amostras/s mede-se até ${fmt(lpEff())} Hz; daí até ${M.fmax} Hz o espectrograma mostra uma projeção (reta de mínimos quadrados do nível em dB contra o log da frequência, de 150 a 380 Hz, média de 1 s). Sons que só existem acima de ${fmt(lpEff())} Hz não aparecem.`
      : "") +
    (on ? ` Recebido: ${fmt(sps)} amostras/s, ${fmt(lossPct, 1)} % de pacotes perdidos.` : "");

  const warn = [];
  if (missedDelta > 0.01 * FS && performance.now() - missedAt < 3000) {
    warn.push(`O ESP deixou de ler ${fmt(missedDelta)} conversões do ADC no último segundo: o som fica distorcido.`);
  }
  if (clip && performance.now() - clipAt < 3000) {
    warn.push("Sinal saturando (encostou no limite do conversor): reduza o ganho ou a pressão do microfone.");
  }
  // Taxa medida muito longe da nominal do conversor informado (tolerância do chip: ±10 %)
  if (adcInfo && (ble || usb) && fsSeen && Math.abs(fsSeen - adcInfo.fs) / adcInfo.fs > 0.15) {
    warn.push(
      `A taxa medida (${fmt(fsSeen)} amostras/s) não corresponde ao conversor informado (${fmt(adcInfo.fs)}): ` +
        "confira o módulo e o firmware."
    );
  }
  if (on && lossPct > 2) {
    warn.push("Perda de pacotes acima de 2 %: aproxime o celular do aparelho.");
  }
  $("warn").hidden = !warn.length;
  $("warn").textContent = warn.join(" ");
}

let frame = 0;
let lastTick = 0;

function loop() {
  drawWave();
  if (frame % 6 === 0) drawTrend();
  if (frame++ % 3 === 0) drawSpec();
  const now = performance.now();
  if (now - lastTick > 1000) {
    lastTick = now;
    trackRate(now);
    showPeak();
    methods();
    adcLine();
    if (rec) $("bRec").textContent = "Parar " + Math.floor((now - rec.t0) / 1000) + " s";
  }
  requestAnimationFrame(loop);
}

/* =====================================================================================
   10. CONEXÃO: BLUETOOTH E CABO USB
   ===================================================================================== */

let wake = null;

function help(text, isError) {
  $("help").textContent = text;
  $("help").className = isError ? "err" : "";
}

function state(text, on) {
  $("state").textContent = text;
  $("state").className = on ? "on" : "";
}

/* Mantém a tela acesa durante a ausculta (o navegador solta o bloqueio ao trocar de aba). */
async function keepAwake(on) {
  try {
    if (on && !wake && navigator.wakeLock) {
      wake = await navigator.wakeLock.request("screen");
      wake.addEventListener("release", () => (wake = null));
    }
    if (!on && wake) wake.release();
  } catch (e) {
    /* sem suporte: a tela pode apagar, o resto funciona */
  }
}
document.addEventListener("visibilitychange", () => {
  if (document.visibilityState === "visible" && (ble || usb)) keepAwake(true);
});

function setMode(m) {
  if (rec) stopRec();
  mode = m;
  $("bHr").setAttribute("aria-pressed", m === 1);
  $("bResp").setAttribute("aria-pressed", m === 0);
  $("posName").textContent = MODES[m].pos.n;
  $("posTxt").textContent = MODES[m].pos.t;
  rebuild();
}

/* Muda só a taxa em uso (correção pela taxa medida). */
function setRate(fs) {
  if (rec) stopRec();
  FS = fs;
  rebuild();
}

function applyConfig(fs, bits, signed) {
  if (rec) stopRec();
  FS = fs;
  BITS = bits;
  SIGNED = !!signed;
  MID = 2 ** (bits - 1);
  rebuild();
}

/* Lê o INFO. Só reconfigura quando o conteúdo muda: pelo USB ele chega a cada segundo, e
   reaplicá-lo desfaria a correção da taxa medida.                                       */
let lastMissed = null; // último valor do contador de conversões perdidas
let missedDelta = 0; // quantas foram perdidas entre os dois últimos INFO (1 s)
let missedAt = 0;

function parseInfo(dv) {
  if (dv.byteLength < 6) return false;
  const fs = dv.getUint32(0, true);
  const bits = dv.getUint8(4);
  const signed = dv.getUint8(5) & 1;
  const full = (dv.getUint8(5) & 2) !== 0;
  if (fs < 200 || fs > 48000 || bits < 8 || bits > 16) return false;
  const key = `${fs}/${bits}/${signed}/${full}`;
  if (key !== infoKey) {
    infoKey = key;
    lastMissed = null;
    adcInfo = { fs, bits };
    FULL = full;
    applyConfig(fs, bits, signed);
  }
  // Contador de conversões que o ESP não conseguiu ler (firmware versão 5 em diante)
  if (dv.byteLength >= 10) {
    const m = dv.getUint16(8, true);
    if (lastMissed !== null && m >= lastMissed) {
      missedDelta = m - lastMissed;
      missedAt = performance.now();
    }
    lastMissed = m;
  }
  return true;
}

/* -------------------------------------------------------------------------------------
   Qual conversor está ligado
   -------------------------------------------------------------------------------------
   O ADS1115 e o ADS1015 usam a mesma placa e os mesmos registradores; o que os distingue
   é a taxa: 860 ou 3300 conversões por segundo. O firmware conta as conversões ao ligar e
   informa no INFO a taxa nominal e os bits úteis. O app NÃO adivinha o chip: mostra o que
   o aparelho informou e, ao lado, a taxa que o próprio app mediu no enlace (trackRate).
   Se as duas não combinarem, avisa. Isso importa porque há módulos vendidos como ADS1015
   que trazem um ADS1115: a marcação da placa não prova nada, a taxa medida prova.        */
const ADCS = [
  { name: "ADS1115", fs: 860, bits: 15 },
  { name: "ADS1015", fs: 3300, bits: 11 },
  { name: "ADC interno do ESP32-C3", fs: 4000, bits: 12 },
];

function adcKnown(info) {
  return info ? ADCS.find((a) => a.fs === info.fs && a.bits === info.bits) || null : null;
}

/* Linha "Conversor": só aparece com o aparelho conectado. */
function adcLine() {
  const el = $("adc");
  if (!adcInfo || !(ble || usb)) {
    el.hidden = true;
    return;
  }
  const known = adcKnown(adcInfo);
  let text = known
    ? `Conversor: ${known.name}, ${fmt(known.fs)} amostras/s nominais, ${known.bits} bits úteis.`
    : `Conversor não reconhecido: o aparelho informou ${fmt(adcInfo.fs)} amostras/s e ${adcInfo.bits} bits.`;
  text += fsSeen ? ` Taxa medida pelo app: ${fmt(fsSeen)} amostras/s.` : " Medindo a taxa (15 s)…";
  el.textContent = text;
  el.hidden = false;
}

function connected(text, helpText) {
  state(text, true);
  $("bConn").textContent = "Desconectar";
  $("bConn").classList.add("on");
  help(helpText);
  keepAwake(true);
}

function idle() {
  ble = false;
  usb = false;
  infoKey = "";
  adcInfo = null;
  adcLine();
  state("Desconectado");
  $("bConn").textContent = connLabel;
  $("bConn").classList.remove("on");
  showRate();
  keepAwake(false);
  if (rec) stopRec();
}

/* ---------- Bluetooth Low Energy (Web Bluetooth) ---------- */

async function subscribe() {
  const server = await dev.gatt.connect();
  const service = await server.getPrimaryService(SVC);
  infoKey = "";
  try {
    parseInfo(await (await service.getCharacteristic(CH_INFO)).readValue());
  } catch (e) {
    /* firmware sem INFO: mantém a configuração padrão */
  }
  const ch = await service.getCharacteristic(CH_DATA);
  await ch.startNotifications();
  ch.oncharacteristicvaluechanged = (e) => onPacket(e.target.value);
  rebuild();
  ble = true;
  connected("Conectado por Bluetooth", "Recebendo o som. Encoste o microfone no peito e toque em Ouvir.");
}

/* Queda de conexão: tenta reconectar sozinho até 5 vezes, com espera crescente. */
async function lostLink() {
  ble = false;
  if (!dev) return; // desconexão pedida pelo usuário
  state("Reconectando…");
  help("A conexão caiu. Tentando reconectar.", true);
  for (let i = 0; i < 5 && dev; i++) {
    await new Promise((r) => setTimeout(r, 700 * (i + 1)));
    try {
      await subscribe();
      return;
    } catch (e) {
      /* tenta de novo */
    }
  }
  dev = null;
  idle();
  help("Não foi possível reconectar. Verifique se o aparelho está ligado e toque em Conectar.", true);
}

async function connectBle() {
  try {
    stopPlay();
    state("Procurando…");
    help("Na lista que abrir, escolha Ausculta-C3 e toque em Parear.");
    // O filtro pelo serviço faz a lista mostrar só o estetoscópio
    dev = await navigator.bluetooth.requestDevice({
      filters: [{ services: [SVC] }, { namePrefix: "Ausculta" }],
      optionalServices: [SVC],
    });
    dev.addEventListener("gattserverdisconnected", lostLink);
    state("Conectando…");
    await subscribe();
  } catch (e) {
    dev = null;
    idle();
    const cancelled = /cancel/i.test(e.message);
    const off = /adapter|not available/i.test(e.message);
    help(
      cancelled ? firstHelp : off ? "O Bluetooth está desligado. Ligue-o e toque em Conectar." : "Não conectou: " + e.message,
      !cancelled,
    );
  }
}

/* ---------- Cabo USB (Web Serial) ---------- */

let port = null;
let reader = null;
let sbuf = new Uint8Array(0); // bytes recebidos ainda sem um quadro completo

/* Procura quadros no fluxo de bytes. Um quadro só é aceito se o cabeçalho, o comprimento
   e o xor conferem; caso contrário avança um byte e tenta de novo (ressincronização).
   Assim, mensagens de texto do boot ou bytes perdidos não corrompem o sinal.            */
function serialFeed(chunk) {
  const b = new Uint8Array(sbuf.length + chunk.length);
  b.set(sbuf);
  b.set(chunk, sbuf.length);
  let i = 0;
  while (b.length - i >= 4) {
    const type = b[i + 1];
    const len = b[i + 2];
    if (b[i] !== 0xa5 || (type !== 0x5a && type !== 0x5b) || len < 4 || len & 1) {
      i++;
      continue;
    }
    if (b.length - i < len + 4) break; // quadro incompleto: espera mais bytes
    let x = 0;
    for (let j = 0; j < len; j++) x ^= b[i + 3 + j];
    if (x !== b[i + 3 + len]) {
      i++;
      continue;
    }
    const dv = new DataView(b.buffer, i + 3, len);
    if (type === 0x5a) onPacket(dv);
    else parseInfo(dv);
    i += len + 4;
  }
  sbuf = b.slice(i);
}

async function closeUsb() {
  if (!port) return;
  const p = port;
  port = null;
  usb = false;
  try {
    if (reader) await reader.cancel();
  } catch (e) {
    /* já fechado */
  }
  try {
    await p.close();
  } catch (e) {
    /* já fechado */
  }
}

async function connectUsb() {
  try {
    stopPlay();
    port = await navigator.serial.requestPort();
    await port.open({ baudRate: 921600, bufferSize: 16384 });
  } catch (e) {
    port = null;
    if (!/No port selected/i.test(e.message)) help("Não conectou pelo cabo: " + e.message, true);
    return;
  }
  sbuf = new Uint8Array(0);
  infoKey = "";
  rebuild();
  usb = true;
  connected("Conectado por USB", "Recebendo o som pelo cabo.");

  const p = port;
  try {
    while (port === p && p.readable) {
      reader = p.readable.getReader();
      try {
        for (;;) {
          const { value, done } = await reader.read();
          if (done) break;
          if (value) serialFeed(value);
        }
      } finally {
        reader.releaseLock();
      }
    }
  } catch (e) {
    /* cabo removido */
  }
  if (port === p) {
    await closeUsb();
    idle();
    help("O cabo foi desconectado.", true);
  }
}

async function disconnect() {
  if (dev) {
    const d = dev;
    dev = null;
    try {
      d.gatt.disconnect();
    } catch (e) {
      /* já desconectado */
    }
  }
  await closeUsb();
  idle();
  help(firstHelp);
}

/* =====================================================================================
   11. SEM O APARELHO: AUTOTESTE E ARQUIVO WAV
   ===================================================================================== */

/* Estas duas funções alimentam o MESMO caminho de processamento usado pelo aparelho
   (onPacket), de modo que servem para conferir o app sem a placa.                       */

/* Lê um WAV PCM (8, 16, 24 ou 32 bits, ou float de 32 bits). Com mais de um canal, usa o primeiro. */
function parseWav(ab) {
  const v = new DataView(ab);
  if (v.byteLength < 44 || v.getUint32(0) !== 0x52494646) throw new Error("não é um arquivo WAV");
  let fs = 0, ch = 1, bits = 16, format = 1, out = null;
  for (let p = 12; p < v.byteLength - 8; ) {
    const id = v.getUint32(p);
    const len = v.getUint32(p + 4, true);
    if (id === 0x666d7420) { // "fmt "
      format = v.getUint16(p + 8, true);
      ch = v.getUint16(p + 10, true);
      fs = v.getUint32(p + 12, true);
      bits = v.getUint16(p + 22, true);
    } else if (id === 0x64617461 && fs) { // "data"
      const bytes = bits / 8;
      const n = Math.floor(Math.min(len, v.byteLength - p - 8) / (bytes * ch));
      out = new Float32Array(n);
      for (let i = 0; i < n; i++) {
        const o = p + 8 + i * bytes * ch;
        if (format === 3) out[i] = v.getFloat32(o, true);
        else if (bits === 16) out[i] = v.getInt16(o, true) / 32768;
        else if (bits === 8) out[i] = (v.getUint8(o) - 128) / 128;
        else if (bits === 24) out[i] = (v.getUint8(o) | (v.getUint8(o + 1) << 8) | (v.getInt8(o + 2) << 16)) / 8388608;
        else out[i] = v.getInt32(o, true) / 2147483648;
      }
    }
    p += 8 + len + (len & 1);
  }
  if (!out) throw new Error("o arquivo não tem áudio PCM");
  return { fs, data: out };
}

/* Converte para a taxa FS por interpolação linear. Ao reduzir a taxa, filtra antes em
   0,45·FS para não criar aliasing na conversão.                                         */
function toFs(data, fs) {
  let d = data;
  if (fs > FS) {
    const lp = butter4("lp", 0.45 * FS, fs);
    d = new Float32Array(data.length);
    for (let i = 0; i < data.length; i++) {
      let x = data[i];
      for (const f of lp) x = f.p(x);
      d[i] = x;
    }
  }
  const n = Math.floor((d.length * FS) / fs);
  const buf = new Float32Array(n);
  let pk = 1e-9;
  for (let i = 0; i < n; i++) {
    const t = (i * fs) / FS;
    const k = Math.floor(t);
    buf[i] = d[k] + (d[Math.min(k + 1, d.length - 1)] - d[k]) * (t - k);
    pk = Math.max(pk, Math.abs(buf[i]));
  }
  return { buf, pk };
}

/* Reproduz um vetor em repetição, em tempo real, montando pacotes iguais aos do aparelho. */
function play(buf, pk, kind, text) {
  stopPlay();
  playKind = kind;
  SIGNED = false;
  rebuild();
  state(text);
  help("Tocando sem o aparelho. Para parar, toque de novo no mesmo botão.");

  const gain = (0.5 * MID) / pk;
  let seq = 0, pos = 0, owed = 0, last = performance.now();
  playT = setInterval(() => {
    const now = performance.now();
    owed += Math.min(0.25, (now - last) / 1000) * FS; // amostras devidas desde a última chamada
    last = now;
    for (let n = Math.min(120, Math.floor(owed)); n >= 20; n = Math.min(120, Math.floor(owed))) {
      owed -= n;
      const dv = new DataView(new ArrayBuffer(2 + 2 * n));
      dv.setUint16(0, seq++ & 0xffff, true);
      for (let i = 0; i < n; i++) {
        const v = Math.round(MID + buf[pos] * gain);
        dv.setUint16(2 + 2 * i, Math.max(0, Math.min(2 * MID - 1, v)), true);
        pos = (pos + 1) % buf.length;
      }
      onPacket(dv);
    }
  }, 20);
}

function stopPlay() {
  if (!playT) return;
  clearInterval(playT);
  playT = null;
  playKind = null;
  if (rec) stopRec();
  if (!ble && !usb) {
    state("Desconectado");
    help(firstHelp);
    showRate();
  }
}

function deviceBusy() {
  if (!(ble || usb)) return false;
  help("Desconecte o aparelho para usar esta opção.", true);
  return true;
}

/* Autoteste: rajadas de 100 Hz (envoltória gaussiana, desvio padrão de 25 ms), exatamente
   uma por segundo. Resultado esperado: 60 bpm e uma faixa escura em 100 Hz. Como a
   entrada é conhecida, qualquer pessoa confere se a cadeia de análise está correta.     */
function selfTest() {
  if (playKind === "cal") return stopPlay();
  if (deviceBusy()) return;
  if (mode !== 1) setMode(1);
  const x = new Float32Array(FS * 10);
  for (let i = 0; i < x.length; i++) {
    const t = i / FS;
    const ph = (t % 1) - 0.5;
    x[i] = Math.exp(-0.5 * (ph / 0.025) ** 2) * Math.sin(2 * Math.PI * 100 * t);
  }
  play(x, 1, "cal", "Autoteste: esperado 60 bpm e 100 Hz");
}

async function openWav(file) {
  try {
    const w = parseWav(await file.arrayBuffer());
    const r = toFs(w.data, w.fs);
    if (r.buf.length < FS) throw new Error("o arquivo tem menos de 1 s");
    play(r.buf, r.pk, "file", "Arquivo: " + file.name);
  } catch (e) {
    help("Não foi possível abrir: " + e.message + ".", true);
  }
}

/* =====================================================================================
   12. BOTÕES E PARTIDA
   ===================================================================================== */

/* O botão principal escolhe sozinho o caminho que este aparelho permite, para que a
   conexão no celular seja um toque só:
     - há Web Bluetooth (Chrome no Android e no computador): conecta por Bluetooth;
     - não há Bluetooth mas há Web Serial: conecta pelo cabo USB;
     - não há nenhum (iPhone, Firefox): o botão fica desativado e a tela diz o que abrir. */
const ua = navigator.userAgent;
const isIos = /iPhone|iPad|iPod/.test(ua);
const isAndroid = /Android/.test(ua);

let connect = connectBle;
let connLabel = "Conectar ao estetoscópio";
let firstHelp = "Ligue o estetoscópio e toque em Conectar. Na lista, escolha Ausculta-C3.";

if (!window.isSecureContext) {
  connect = null;
  firstHelp = "Esta página precisa ser aberta por https para acessar o Bluetooth.";
} else if (!navigator.bluetooth) {
  if (navigator.serial) {
    connect = connectUsb;
    connLabel = "Conectar pelo cabo USB";
    firstHelp = "Este navegador não tem Bluetooth para páginas. Ligue o estetoscópio no cabo USB e toque em Conectar.";
  } else {
    connect = null;
    firstHelp = isIos
      ? "O iPhone não deixa o Safari nem o Chrome usarem Bluetooth em páginas. Instale o app Bluefy na App Store e abra este mesmo endereço nele."
      : isAndroid
        ? "Este navegador não tem Bluetooth para páginas. Abra este mesmo endereço no Chrome."
        : "Este navegador não tem Bluetooth para páginas. Abra este mesmo endereço no Chrome ou no Edge.";
  }
}

$("bConn").textContent = connLabel;
$("bConn").disabled = !connect;
$("bConn").onclick = () => (ble || usb ? disconnect() : connect());
help(firstHelp, !connect);

$("bHr").onclick = () => setMode(1);
/* Velocidade do traçado: muda só a janela de tempo dos gráficos (recomeça o desenho). */
for (const [id, k] of [["bV1", 1], ["bV2", 2], ["bV4", 4]]) {
  $(id).onclick = () => {
    slow = k;
    for (const [other, kk] of [["bV1", 1], ["bV2", 2], ["bV4", 4]]) $(other).setAttribute("aria-pressed", kk === k);
    rebuild();
  };
}
$("bResp").onclick = () => setMode(0);
$("bRec").onclick = () => (rec ? stopRec() : startRec());
$("bAud").onclick = () => {
  setAudio(!actx);
  if (actx) help("Use fones de ouvido: o alto-falante do celular quase não reproduz sons abaixo de 150 Hz.");
};

$("bCal").onclick = selfTest;
$("bFile").onclick = () => {
  if (playKind === "file") return stopPlay();
  if (!deviceBusy()) $("fWav").click();
};
$("fWav").onchange = (e) => {
  const file = e.target.files[0];
  e.target.value = "";
  if (file) openWav(file);
};
$("bUsb").onclick = () => {
  if (!navigator.serial) return help("Conexão por cabo só funciona no Chrome ou Edge do computador.", true);
  if (ble || usb) return help("Já há um aparelho conectado.", true);
  connectUsb();
};

setMode(1);
requestAnimationFrame(loop);

/* Service worker: guarda o app no aparelho para abrir sem internet depois da primeira visita. */
if ("serviceWorker" in navigator && location.protocol === "https:") {
  navigator.serviceWorker.register("sw.js").catch(() => {});
}
