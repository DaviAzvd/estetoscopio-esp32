# estetoscopio-esp32

Estetoscópio digital experimental: um ESP32-C3 Super Mini amostra o sinal de um microfone de ausculta e envia os valores crus por Bluetooth ou USB. Um app web toca, mostra e grava o som.

> **Aviso:** projeto acadêmico (Engenharia Elétrica, UFMG). Não é dispositivo médico e não deve ser usado para diagnóstico.

## O que o app faz

1. **O som.** Ouvir ao vivo (com fones) e gravar em WAV o sinal cru, sem filtro digital.
2. **Duas vistas do mesmo trecho, com o mesmo eixo de tempo.**
   - *Som ao longo do tempo*: forma de onda sobre papel quadriculado, amplitude em % do fundo de escala do ADC.
   - *Frequências ao longo do tempo*: espectrograma em tons de cinza, em dB relativos ao fundo de escala.
3. **Um extra:** frequência cardíaca (bpm) ou respiratória (rpm).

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
| `sim-data.js` + `tools/embed_sim.py` | Gravações de exemplo embutidas e o script que as gera a partir de `sim/*.wav`. |
| `sw.js`, `manifest.json`, `icon*` | Instalação na tela inicial e uso offline. |
| `docs/` | QR code e documentação técnica IEEE (descreve a primeira versão do app). |

## Gravações de exemplo

O `.gitignore` antigo excluía `*.wav`, então as gravações nunca chegaram ao GitHub. Para incluí-las:

```
python tools/embed_sim.py sim/lung_normal_21rpm.wav sim/heart_normal_61bpm.wav
git add sim-data.js sim/*.wav
```

- `sim/heart_normal_61bpm.wav`: PhysioNet/CinC Challenge 2016, registro `a0007`. Liu et al., *Physiol. Meas.* 37(12), 2016.
- `sim/lung_normal_21rpm.wav`: ICBHI 2017 Respiratory Sound Database, registro `152_1b1_Al_sc_Meditron`. Rocha et al., *Physiol. Meas.* 40(3), 2019.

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
- `ADC_FONTE` — `ADC_INTERNO` (GPIO0, 12 bits) ou `ADC_MCP320X` (MCP3202/3204/3208 por SPI, 12 bits);
- para qualquer outro ADC, reescreva `readSample()` e ajuste `ADC_BITS` / `ADC_SIGNED`. O app se adapta pelo INFO.

**Escolha do ADC externo.** A banda do pulmão vai até 1 kHz, então o ADC precisa entregar pelo menos 3–4 mil amostras/s. Pelos valores de datasheet, o ADS1115 (máx. 860 amostras/s) só serve para o modo batimento; o ADS1015 (máx. 3300 amostras/s) fica no limite; MCP3008/MCP320x (dezenas de milhares de amostras/s) atendem com folga.

## Hardware (condicionamento analógico)

- Microfone de eletreto → amplificador → passa-altas ≈ 20 Hz → passa-baixas ≈ 1 kHz (Butterworth 4ª ordem) → ADC.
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
| Envelope para a frequência | RMS a 50 valores/s | Mesma taxa dos envelopes usados na segmentação de bulhas [4]. |

Frequência cardíaca e respiratória: autocorrelação do envelope (40–150 bpm em janela de 10 s; 6–40 rpm em janela de até 30 s), menor atraso com pico ≥ 85 % do máximo, mediana das 5 últimas estimativas. Em sinais sintéticos de taxa conhecida o app devolveu o valor exato (50, 60, 66, 95 e 130 bpm; 10, 15, 24 e 32 rpm).

1. Sovijärvi ARA, Vanderschoot J, Earis JE (eds.). *Standardization of computerized respiratory sound analysis* (CORSA). Eur Respir Rev 2000;10(77):585–649. Em especial Vannuccini et al. (616–620) e Cheetham et al. (621–624).
2. Idem: Earis & Cheetham (586–590) e Sovijärvi et al. (591–596).
3. Bohadana A, Izbicki G, Kraman SS. Fundamentals of lung auscultation. N Engl J Med 2014;370:744–751. doi:10.1056/NEJMra1302901
4. Springer DB, Tarassenko L, Clifford GD. Logistic regression-HSMM-based heart sound segmentation. IEEE Trans Biomed Eng 2016;63(4):822–832. doi:10.1109/TBME.2015.2475278
5. Springer D. Logistic Regression-HSMM-based Heart Sound Segmentation (software), PhysioNet, 2019. doi:10.13026/vnt9-kf93
6. Rocha BM et al. Physiol Meas 2019;40:035001. doi:10.1088/1361-6579/ab03ea
7. Liu C et al. Physiol Meas 2016;37(12):2181. doi:10.1088/0967-3334/37/12/2181
