# estetoscopio-esp32

Estetoscópio digital experimental: um ESP32-C3 Super Mini amostra o sinal de um microfone de ausculta e envia os valores crus por Bluetooth ou USB. Um app web toca, mostra e grava o som.

> **Aviso:** projeto acadêmico (Engenharia Elétrica, UFMG). Não é dispositivo médico e não deve ser usado para diagnóstico.

## O que o app faz

1. **O som.** Ouvir ao vivo (com fones) e gravar em WAV o sinal cru, sem filtro digital.
2. **Duas vistas do mesmo trecho, com o mesmo eixo de tempo.**
   - *Som ao longo do tempo*: forma de onda sobre papel quadriculado, amplitude em % do fundo de escala do ADC.
   - *Frequências ao longo do tempo*: espectrograma em tons de cinza, em dB relativos ao fundo de escala.
3. **Um extra:** frequência cardíaca (bpm) ou respiratória (rpm).

Antes de ouvir, escolhe-se **o que** ouvir. Cada modo tem um filtro (coração 25–400 Hz, pulmão 100–1000 Hz, limitado ao que a taxa de amostragem permite) e **uma única posição** do microfone, mostrada na tela: foco mitral para o coração e frente direita para o pulmão.

Tudo é conferível sem confiar no app:

- a frequência se confere contando no quadriculado (batimentos em 10 s × 6; respirações em 30 s × 2);
- a linha "Método" traz os parâmetros exatos (taxa, bits, filtro, janela) e a taxa e a perda realmente medidas;
- "Mais opções → Sinal de verificação" injeta pulsos de 100 Hz, um por segundo: o app tem de mostrar 60 bpm e uma faixa em 100 Hz;
- o WAV gravado é o sinal cru e pode ser reanalisado em qualquer programa (Audacity, MATLAB, Python).

## Conectar pelo celular

<img src="docs/qr-app.png" width="160" alt="QR code do app">

1. Aponte a câmera para o QR code (ou abra `https://daviazvd.github.io/estetoscopio-esp32/`) no **Chrome** do Android.
2. Ligue o estetoscópio e toque em **Conectar ao estetoscópio**. Na lista, escolha `Ausculta-C3`.
3. Toque em **Ouvir**.

Opcional: menu ⋮ → *Adicionar à tela inicial* instala o app, que passa a abrir sem internet. O QR code pode ser impresso e colado no aparelho.

| Aparelho | Como conectar |
|---|---|
| Android | Chrome, por Bluetooth |
| Computador | Chrome ou Edge, por Bluetooth ou pelo cabo USB (Mais opções) |
| iPhone / iPad | Safari e Chrome não têm Bluetooth para páginas; usar um navegador com Web BLE, como o Bluefy |

O botão principal escolhe sozinho o caminho que o aparelho permite e, quando não há nenhum, diz qual navegador abrir. A página precisa estar em HTTPS (GitHub Pages).

## Estrutura

| Caminho | Conteúdo |
|---|---|
| `index.html` | App web (arquivo único), publicado pelo GitHub Pages. |
| `firmware/esp32c3_ausculta.ino` | Firmware: amostra o ADC e envia por BLE e USB. |
| `sim-data.js`, `sim/*.wav`, `tools/embed_sim.py` | Gravações de exemplo embutidas, os arquivos de origem e o script que as embute. |
| `sw.js`, `manifest.json`, `icon*` | Instalação na tela inicial e uso offline. |
| `docs/` | QR code e documentação técnica IEEE (descreve a primeira versão do app). |

## Gravações de exemplo

Embutidas em `sim-data.js` (funcionam offline). Para trocar: `python tools/embed_sim.py sim/lung_normal_20rpm.wav sim/heart_normal_61bpm.wav`.

- `sim/lung_normal_20rpm.wav`: ICBHI 2017 Respiratory Sound Database, registro `152_1b1_Al_sc_Meditron` (saudável, frente esquerda). Rocha et al., *Physiol. Meas.* 40(3), 2019. Base de uso livre para pesquisa.
- `sim/heart_normal_61bpm.wav`: PASCAL Classifying Heart Sounds Challenge (Bentley et al., 2011), conjunto B, registro `normal__150_1306776340746_C`.

Ambas reamostradas para 4 kHz e limitadas a 20–1000 Hz, como sairiam do condicionamento analógico.

## ADS1115: o que muda

O ADS1115 entrega no máximo 860 amostras/s, então o app só enxerga até cerca de 390 Hz. Três consequências, com o que foi feito para cada uma:

1. **Banda.** Nas 25 gravações de pulmão saudável testadas, a mediana de 98 % (mínimo 85 %) da energia entre 100 e 1000 Hz está abaixo de 387 Hz; no coração, 98 % ou mais. O som principal cabe. O que não cabe são sibilos e crepitações agudos, acima de ~390 Hz: isso não se recupera por software.
2. **Aliasing.** O passa-baixas analógico atual corta em 1 kHz, e tudo entre 430 Hz e 1 kHz rebate para dentro da banda. Simulado sobre as gravações reais, o erro de aliasing fica em −18 dB (mediana) e chega a −8 dB no pior caso. Com o corte em 350 Hz, fica em −34 dB (mediana) e −24 dB no pior caso. **Correção no hardware: multiplicar por ~3 os capacitores do passa-baixas** (escala de frequência; o tipo Butterworth se mantém).
3. **Taxa real.** O oscilador do ADS1115 tem tolerância de ±10 %, e todo valor em Hz, bpm ou rpm depende da taxa verdadeira. O app ajusta uma reta (mínimos quadrados) ao número de amostras recebidas em função do tempo e passa a usar a inclinação como taxa quando ela difere mais de 1,5 % da nominal. Teste: ADC simulado a 946/s com firmware declarando 860/s; o app corrigiu para 946 e o tom de 100 Hz apareceu em 99,8 Hz.

Ligação: SDA no GPIO5, SCL no GPIO6, **ALERT/RDY no GPIO7** (obrigatório: é ele que marca cada conversão), ADDR em GND, sinal em AIN0 polarizado em VDD/2.

## Validação com gravações reais

Cada gravação passou por um modelo da cadeia do aparelho (passa-altas de 20 Hz, passa-baixas de 1 kHz, amostragem a 860/s sem nenhum filtro extra) e foi tocada no app.

| | Gravações | Referência | Erro ≤ 10 % | Erro mediano |
|---|---|---|---|---|
| Frequência respiratória | 25 (ICBHI, sujeitos saudáveis, tórax) | ciclos anotados por especialistas | 19 de 25 | 3,4 % |
| Frequência cardíaca | 33 (PASCAL, normais, ≥ 10 s) | dois métodos independentes concordando em 8 % | 30 de 33 | 0,9 % |

- A 4000 amostras/s os números são praticamente os mesmos (18 de 25 e 30 de 33): o limite é o método, não o ADS1115.
- Antes deste ajuste, o método antigo (calibrado só com sinais sintéticos) acertava 8 de 25 nas respirações reais.
- As 6 respirações com erro maior são quase todas de bebês e crianças pequenas, com respiração rápida e irregular.
- Outras 32 gravações cardíacas ficaram de fora porque os dois métodos de referência não concordaram (a maioria é marcada como ruidosa na base); para elas não há valor verdadeiro confiável.
- Subir o passa-altas para 150 Hz na frente esquerda, para tirar as bulhas, não melhorou as leituras.

Erro da frequência respiratória por posição (mesmas 25 gravações):

| Posição | Gravações | Erro ≤ 10 % | Erro mediano | Erro máximo |
|---|---|---|---|---|
| Frente direita | 7 | 7 | 3,0 % | 9,6 % |
| Frente esquerda | 10 | 7 | 3,9 % | 64,5 % |
| Costas direita | 2 | 2 | 5,6 % | 7,8 % |
| Costas esquerda | 2 | 1 | 16,1 % | 29,8 % |
| Lateral direita | 1 | 1 | 1,2 % | 1,2 % |
| Lateral esquerda | 3 | 1 | 15,1 % | 34,8 % |

A frente direita foi a única posição com mais de duas gravações em que todas ficaram dentro de 10 %; por isso é a posição do modo pulmão. As amostras por posição são pequenas e vêm de outro estetoscópio, então isto é um indício, não uma prova. Para o coração a base não informa a posição de cada gravação; o foco mitral foi escolhido por ser onde a 1ª bulha é mais intensa, não por medida de precisão.
- Nada disto substitui o teste com o aparelho montado.

## Divisão de responsabilidades

**ESP32-C3** — lê o ADC a `FS` Hz com período fixo, empacota 120 amostras + contador de sequência e envia.

**App** — todo o resto: filtra, toca, mostra e grava.

## Protocolo

| Item | Valor |
|---|---|
| Nome do dispositivo | `Ausculta-C3` |
| Serviço | `0000ff00-0000-1000-8000-00805f9b34fb` |
| DATA (Notify) `…ff01…` | `seq uint16` + `N × uint16` amostras cruas, little-endian, N = (len − 2)/2 |
| INFO (Read) `…ff02…` | `fs uint32`, `bits uint8`, `flags uint8` (bit 0 = amostras `int16` com sinal), `N uint8`, `versão uint8` |
| Quadro USB | `A5 5A len payload xor` (DATA) e `A5 5B 08 payload xor` (INFO, 1×/s); `xor` = OU-exclusivo do payload |

INFO é opcional: com um firmware antigo (sem INFO), valem os dois menus de "Mais opções".

## Firmware

Arduino IDE, placa *ESP32C3 Dev Module* (USB CDC On Boot: Enabled), biblioteca **NimBLE-Arduino** 2.x. No bloco `CONFIGURAÇÃO`:

- `FS` — taxa de amostragem;
- `ADC_FONTE` — `ADC_ADS1115` (padrão; I2C, 860 amostras/s), `ADC_INTERNO` (GPIO0, 12 bits, 4 kHz) ou `ADC_MCP320X` (SPI, 12 bits);
- para qualquer outro ADC, reescreva `readSample()` e ajuste `ADC_BITS` / `ADC_SIGNED`. O app se adapta pelo INFO.

O ADC interno do ESP32-C3 (`ADC_INTERNO`) amostra a 4 kHz com o filtro de 1 kHz como está, cobrindo a banda inteira do pulmão, ao custo de 12 bits em vez de 16.

## Hardware (condicionamento analógico)

- Microfone de eletreto → amplificador → passa-altas ≈ 20 Hz → passa-baixas (Butterworth 4ª ordem; ≈ 350 Hz com o ADS1115, ≈ 1 kHz com o ADC interno) → ADC.
- ADC interno: polarizar em ≈ 1,25 V e limitar a 0–2,5 V (atenuação 11 dB); usar só ADC1 (GPIO0–4).
- O app avisa em vermelho quando o sinal satura o ADC (ganho excessivo).

## Base científica dos parâmetros

| Parâmetro | Valor | Fundamento |
|---|---|---|
| Filtro, pulmão | 100–1000 Hz, 24 dB/oitava | CORSA recomenda passa-altas de 60 Hz com mais de 18 dB/oitava para reduzir sons cardíacos, musculares e de contato [1]; 100 Hz rejeita mais as bulhas. Som pulmonar normal vai de menos de 100 Hz a 1000 Hz [3]. |
| Filtro, coração | 25–400 Hz, 24 dB/oitava | Banda do código de referência de segmentação de bulhas do PhysioNet [5]. |
| Taxa de amostragem | ≥ 3 kHz, padrão 4 kHz | O anti-aliasing deve atenuar ≥ 24 dB o que rebate para dentro da banda [1]. Com Butterworth de 4ª ordem em 1 kHz: 38 dB a 4 kHz, 24 dB a 3 kHz, 3 dB a 2 kHz. |
| Resolução | ≥ 12 bits; WAV de 16 bits com a amostra nos bits mais significativos | [1] |
| Espectrograma | Hann, 32 ms (pulmão) ou 64 ms (coração), 50 % de sobreposição | Segmentos de 20–50 ms com janela não retangular e sobreposição são a prática em sons respiratórios [2]. |
| Envelope para a frequência | RMS a 50 valores/s, em logaritmo | Mesma taxa dos envelopes usados na segmentação de bulhas [4]. |

Frequência cardíaca: autocorrelação do log do envelope, 40–150 bpm, janela de 10 s. Frequência respiratória: maior pico do espectro do log do envelope entre 0,15 e 1 Hz (9–60 rpm), janela de 12 a 30 s. Em ambos, mediana das 5 últimas estimativas. Desempenho medido: seção "Validação com gravações reais".

1. Sovijärvi ARA, Vanderschoot J, Earis JE (eds.). *Standardization of computerized respiratory sound analysis* (CORSA). Eur Respir Rev 2000;10(77):585–649. Em especial Vannuccini et al. (616–620) e Cheetham et al. (621–624).
2. Idem: Earis & Cheetham (586–590) e Sovijärvi et al. (591–596).
3. Bohadana A, Izbicki G, Kraman SS. Fundamentals of lung auscultation. N Engl J Med 2014;370:744–751. doi:10.1056/NEJMra1302901
4. Springer DB, Tarassenko L, Clifford GD. Logistic regression-HSMM-based heart sound segmentation. IEEE Trans Biomed Eng 2016;63(4):822–832. doi:10.1109/TBME.2015.2475278
5. Springer D. Logistic Regression-HSMM-based Heart Sound Segmentation (software), PhysioNet, 2019. doi:10.13026/vnt9-kf93
6. Rocha BM et al. Physiol Meas 2019;40:035001. doi:10.1088/1361-6579/ab03ea
7. Bentley P, Nordehn G, Coimbra M, Mannor S. The PASCAL Classifying Heart Sounds Challenge 2011. www.peterjbentley.com/heartchallenge
8. Texas Instruments. ADS1113/ADS1114/ADS1115 datasheet (SBAS444): taxa máxima de 860 SPS, variação da taxa de ±10 %.
