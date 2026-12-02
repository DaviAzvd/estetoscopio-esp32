# estetoscopio-esp32

Estetoscópio digital experimental: um ESP32-C3 Super Mini amostra o sinal de um microfone de ausculta e transmite os valores crus por BLE ou USB; um app web faz toda a filtragem e análise em tempo real.

> **Aviso:** projeto acadêmico (Engenharia Elétrica, UFMG). Não é dispositivo médico e não deve ser usado para diagnóstico.

## Estrutura

| Caminho | Conteúdo |
|---|---|
| `index.html` | App web (arquivo único). Publicado via GitHub Pages. |
| `sim-data.js` | Os dois sons de teste embutidos em base64 (gerado por `tools/embed_sim.py`). |
| `tools/embed_sim.py` | Gera `sim-data.js` a partir de `sim/*.wav`. |
| `firmware/esp32c3_ausculta.ino` | Firmware: amostra o ADC e envia por BLE e USB. |
| `sw.js`, `manifest.json`, `icon*` | PWA: instalação na tela inicial e uso offline. |
| `docs/` | Documentação técnica em formato IEEE (PDF + LaTeX). Descreve a versão anterior do app; as bandas e gráficos atuais estão neste README. |

## Onde o app funciona

| Aparelho | Navegador | BLE | USB |
|---|---|---|---|
| Android (celular/tablet) | Chrome | sim | só em Chrome/Android recentes |
| Windows / macOS / Linux / ChromeOS | Chrome ou Edge | sim (PC com Bluetooth 4.0+; no Linux o suporte é parcial) | sim |
| iPhone / iPad | Safari, Chrome | não (o iOS não tem Web Bluetooth) | não |
| iPhone / iPad | navegador com Web BLE (ex.: Bluefy) | sim | não |
| Qualquer um | Firefox, Samsung Internet | não | não |

A página precisa estar em **HTTPS** (GitHub Pages) ou em `localhost`; aberta por `file://` só funcionam o som de teste e a leitura de arquivos WAV. O card "Como conectar neste aparelho" do app mostra o que o navegador atual suporta.

### No celular (Android)

1. Abra `https://daviazvd.github.io/estetoscopio-esp32/` no **Chrome**.
2. Menu ⋮ → *Adicionar à tela inicial*. O app passa a abrir em tela cheia e sem internet.
3. Ligue o Bluetooth (no Android 11 ou anterior, também a Localização; no 12+, permita "Dispositivos próximos" para o Chrome).
4. **Conectar BLE** → `Ausculta-C3`. O app lê do ESP a taxa de amostragem e a resolução do ADC e se configura sozinho.
5. Escolha o modo, a posição no tórax e **Iniciar medição**.

### No computador

Chrome ou Edge → **Conectar USB** (cabo USB-C do ESP; escolha a porta serial) ou **Conectar BLE**. O USB não perde pacotes e é o melhor caminho para depurar o hardware.

### Sem o ESP

- **Som de teste**: toca a gravação embutida do modo atual (pulmão ou coração).
- **Abrir WAV**: analisa qualquer WAV PCM (8/16/24/32 bits, mono ou estéreo — usa o canal 1), inclusive os exportados pelo próprio app.
- **Ouvir**: reproduz o sinal filtrado. Use fones: alto-falantes de celular quase não reproduzem abaixo de ~150 Hz.

## Sons de teste embutidos

O `.gitignore` antigo excluía `*.wav`, então as gravações nunca chegaram ao GitHub e o botão de simulação caía no sinal sintético. Agora:

```
python tools/embed_sim.py sim/lung_normal_21rpm.wav sim/heart_normal_61bpm.wav
git add sim-data.js sim/*.wav
```

O app procura, nesta ordem: `sim-data.js` (embutido, funciona offline e em `file://`) → `sim/*.wav` → sinal sintético.

Fontes das gravações (ambas a 4 kHz, 20–1000 Hz):

- `sim/heart_normal_61bpm.wav` — PhysioNet/CinC Challenge 2016, registro `a0007` (normal). Liu et al., *Physiol. Meas.* 37(12), 2016.
- `sim/lung_normal_21rpm.wav` — ICBHI 2017 Respiratory Sound Database, registro `152_1b1_Al_sc_Meditron` (saudável). Rocha et al., *Physiol. Meas.* 40(3), 2019.

## Divisão de responsabilidades

**ESP32-C3** — lê o ADC a `FS` Hz com período fixo, empacota 120 amostras + contador de sequência e envia.

**App** — todo o resto: filtros, envelope, frequências, espectrograma, espectro, diagnóstico do link, sessões, exportação CSV/WAV.

## Protocolo

| Item | Valor |
|---|---|
| Nome do dispositivo | `Ausculta-C3` |
| Serviço | `0000ff00-0000-1000-8000-00805f9b34fb` |
| DATA (Notify) `…ff01…` | `seq uint16` + `N × uint16` amostras cruas, little-endian, N = (len − 2)/2 |
| INFO (Read) `…ff02…` | `fs uint32`, `bits uint8`, `flags uint8` (bit 0 = amostras `int16` com sinal), `N uint8`, `versão uint8` |
| Quadro USB | `A5 5A len payload xor` (DATA) e `A5 5B 08 payload xor` (INFO, 1×/s); `xor` = OU-exclusivo do payload |

INFO é opcional: com um firmware antigo (sem INFO), valem os menus **FS** e **ADC** do card "Link / sinal".

## Firmware

Arduino IDE, placa *ESP32C3 Dev Module* (USB CDC On Boot: Enabled), biblioteca **NimBLE-Arduino** 2.x. No bloco `CONFIGURAÇÃO`:

- `FS` — taxa de amostragem;
- `ADC_FONTE` — `ADC_INTERNO` (GPIO0, 12 bits) ou `ADC_MCP320X` (MCP3202/3204/3208 por SPI, 12 bits);
- para qualquer outro ADC, reescreva `readSample()` e ajuste `ADC_BITS` / `ADC_SIGNED`. O app se adapta pelo INFO.

**Escolha do ADC externo.** A banda do pulmão vai até 1 kHz, então o ADC precisa entregar pelo menos 3–4 mil amostras/s. Pelos valores de datasheet, o ADS1115 (máx. 860 amostras/s) só serve para o modo batimento; o ADS1015 (máx. 3300 amostras/s) fica no limite; MCP3008/MCP320x (dezenas de milhares de amostras/s) atendem com folga.

## Hardware (condicionamento analógico)

- Microfone de eletreto → amplificador → passa-altas ≈ 20 Hz → passa-baixas ≈ 1 kHz (Butterworth 4ª ordem) → ADC.
- ADC interno: polarizar em ≈ 1,25 V e limitar a 0–2,5 V (atenuação 11 dB); usar só ADC1 (GPIO0–4).
- O campo "saturações" do app indica ganho excessivo.

## Base científica dos parâmetros

| Parâmetro do app | Valor | Fundamento |
|---|---|---|
| Passa-altas (respiração) | 100 Hz, 24 dB/oitava | CORSA recomenda passa-altas de 60 Hz com mais de 18 dB/oitava para reduzir sons cardíacos, musculares e de contato [1]; 100 Hz rejeita mais as bulhas. |
| Passa-baixas (respiração) | 1000 Hz | Som pulmonar normal vai de menos de 100 Hz a 1000 Hz [3]; no tórax a energia principal fica até ~200–250 Hz [2]. |
| Banda (batimento) | 25–400 Hz | Banda do código de referência de segmentação de bulhas do PhysioNet [5]. |
| Taxa de amostragem | ≥ 3 kHz, padrão 4 kHz | O anti-aliasing deve atenuar ≥ 24 dB o que rebate para dentro da banda [1]. Com Butterworth de 4ª ordem em 1 kHz: 38 dB a FS = 4 kHz, 24 dB a 3 kHz, 3 dB a 2 kHz. O app calcula e mostra esse valor. |
| Resolução | ≥ 12 bits; WAV de 16 bits com a amostra nos bits mais significativos | [1] |
| Espectrograma | Hann, ~32 ms (respiração) / ~64 ms (batimento), 50 % de sobreposição | Segmentos de 20–50 ms com janela não retangular e sobreposição são a prática em análise de sons respiratórios [2]. |
| Espectro médio | F25, F50 (mediana), F75 e pico na banda | Quartis da distribuição de energia espectral [2]. |
| Envelope | RMS a 50 Hz | Mesma taxa dos envelopes usados na segmentação de bulhas [4]. |
| Guia de leitura | sibilo > 100 ms e > 100 Hz; crepitação < 20 ms (fina ≈ 650 Hz/5 ms, grossa ≈ 350 Hz/15 ms) | [2], [3] |
| Razão I:E "acústica" | som : silêncio | O som vesicular normal só é audível na inspiração e no início da expiração [3]; por isso o valor não é a razão I:E ventilatória. |

Frequência cardíaca e respiratória: autocorrelação do envelope (40–150 bpm, janela de 10 s; 6–40 rpm, janela de até 30 s), escolhendo o menor atraso com pico ≥ 85 % do máximo e mediana das 5 últimas estimativas. Em sinais sintéticos de taxa conhecida o app devolveu o valor exato (50, 66, 95 e 130 bpm; 10, 15, 24 e 32 rpm).

1. Sovijärvi ARA, Vanderschoot J, Earis JE (eds.). *Standardization of computerized respiratory sound analysis* (CORSA). Eur Respir Rev 2000;10(77):585–649 — em especial Vannuccini et al., "Capturing and preprocessing of respiratory sounds" (616–620) e Cheetham et al., "Digitization of data for respiratory sound recordings" (621–624).
2. Idem — Earis & Cheetham, "Current methods used for computerized respiratory sound analysis" (586–590) e Sovijärvi et al., "Characteristics of breath sounds and adventitious respiratory sounds" (591–596).
3. Bohadana A, Izbicki G, Kraman SS. Fundamentals of lung auscultation. N Engl J Med 2014;370:744–751. doi:10.1056/NEJMra1302901
4. Springer DB, Tarassenko L, Clifford GD. Logistic regression-HSMM-based heart sound segmentation. IEEE Trans Biomed Eng 2016;63(4):822–832. doi:10.1109/TBME.2015.2475278
5. Springer D. Logistic Regression-HSMM-based Heart Sound Segmentation (software), PhysioNet, 2019. doi:10.13026/vnt9-kf93
6. Rocha BM et al. An open access database for the evaluation of respiratory sound classification algorithms. Physiol Meas 2019;40:035001. doi:10.1088/1361-6579/ab03ea
7. Liu C et al. An open access database for the evaluation of heart sound algorithms. Physiol Meas 2016;37(12):2181. doi:10.1088/0967-3334/37/12/2181
