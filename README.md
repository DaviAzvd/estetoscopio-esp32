# estetoscopio-esp32

Estetoscópio digital experimental. Um ESP32 (C3 Super Mini ou DevKit) lê um microfone de ausculta por um ADS1015 ou ADS1115 e envia os valores crus por Bluetooth ou USB; um aplicativo web toca, mostra e grava o som.

**Aplicativo:** https://daviazvd.github.io/estetoscopio-esp32/

**Instruções (2 páginas):** [docs/ausculta_instrucoes.pdf](docs/ausculta_instrucoes.pdf)

**Relatório técnico (fórmulas, tabelas completas dos testes):** [docs/ausculta_relatorio_tecnico.pdf](docs/ausculta_relatorio_tecnico.pdf)

> Projeto acadêmico (Engenharia Elétrica, UFMG). Não é dispositivo médico e não deve ser usado para diagnóstico.

## Estado

- **Aplicativo:** testado em navegador com sinais de taxa conhecida e com 60 gravações reais passadas por um modelo do circuito e do conversor, nas taxas do ADS1115 e do ADS1015.
- **Firmware:** escrito e revisado, mas ainda não compilado nem executado em placa.
- **Aparelho montado:** ainda não testado. A lista de verificação da primeira ligação está nas instruções.

## O que o aplicativo faz

1. **O som.** Ouvir ao vivo (com fones) e gravar em WAV o sinal cru.
2. **Duas vistas do mesmo trecho, com o mesmo eixo de tempo:** forma de onda sobre papel quadriculado e espectrograma em tons de cinza.
3. **Um valor calculado:** frequência cardíaca (bpm) ou respiratória (rpm).

Escolhe-se o que ouvir; cada modo tem seu filtro e uma única posição do microfone.

| Modo | Filtro digital | Posição |
|---|---|---|
| Coração | 25 a 400 Hz (até 387 Hz com o ADS1115) | foco mitral |
| Pulmão | 100 a 1000 Hz (até 387 Hz com o ADS1115) | frente, lado direito |

Tudo se confere sem confiar no aplicativo: a frequência, contando no quadriculado; os parâmetros, na linha "Método"; a análise, pelo "Autoteste" (pulsos de 100 Hz, um por segundo, devem dar 60 bpm e uma faixa em 100 Hz); e o WAV gravado abre em qualquer programa de áudio.

## Conectar

<img src="docs/qr-app.png" width="150" alt="QR code do aplicativo">

| Aparelho | Como |
|---|---|
| Celular Android | Chrome → "Conectar ao estetoscópio" → `Ausculta-C3` → "Ouvir" |
| Computador | Chrome ou Edge, por Bluetooth ou pelo cabo USB (em "Mais opções") |
| iPhone / iPad | Safari e Chrome não dão Bluetooth a páginas; usar um navegador com Web Bluetooth, como o Bluefy |

No Android, "Adicionar à tela inicial" instala o aplicativo, que passa a abrir sem internet.

## Arquivos

| Caminho | Conteúdo |
|---|---|
| `index.html`, `estilo.css`, `app.js` | O aplicativo. Todo o processamento está em `app.js`, comentado seção por seção. |
| `sw.js`, `manifest.json`, `icon*` | Instalação na tela inicial e uso sem internet. |
| `firmware/esp32c3_ausculta/` | Firmware (Arduino). Instruções de gravação e ligação no cabeçalho do arquivo. |
| `docs/` | Instruções (2 páginas), relatório técnico, fontes LaTeX e QR code. |
| `testes/` | Programas de teste e resultados. |
| `.github/workflows/pages.yml` | Publica o aplicativo no GitHub Pages a cada envio para `main`. |

## Montagem em resumo

| Módulo ADS | ESP32-C3 Super Mini | ESP32 DevKit |
|---|---|---|
| VDD, GND | 3V3, GND | 3V3, GND |
| SDA, SCL | GPIO5, GPIO6 | GPIO21, GPIO22 |
| ALERT/RDY (obrigatório) | GPIO7 | GPIO19 |
| ADDR | GND | GND |
| A0 | saída do circuito analógico, polarizada em metade de VDD | idem |

**ADS1015 ou ADS1115.** Os dois têm a mesma pinagem e vêm na mesma placa ("GY-ADS1115/ADS1015"). O firmware detecta qual está ligado medindo a taxa de conversão na partida, e o aplicativo mostra o resultado na linha "Método". No chip: marcação `BRPI` = ADS1015, `BOGI` = ADS1115.

| | ADS1015 | ADS1115 |
|---|---|---|
| Taxa | 3300 amostras/s | 860 amostras/s |
| Bits em modo simples | 11 | 15 |
| Banda medida | até 1000 Hz | até 387 Hz; daí a 1000 Hz o espectrograma mostra uma estimativa, hachurada |
| Filtro analógico de 1 kHz | serve como está | precisa cair para ~350 Hz (capacitores × 2,9) |

## Resultados dos testes

| | Gravações | Com leitura | Erro até 10 % | Erro mediano |
|---|---|---|---|---|
| Frequência respiratória (ICBHI, anotada por especialistas) | 25 | 25 | 19 | 3,3 % |
| Frequência cardíaca (PASCAL, referência por dois métodos) | 35 | 32 | 30 | 1,1 % |
| Respiratória, na taxa e resolução do ADS1015 | 25 | 25 | 18 | 3,3 % |
| Cardíaca, na taxa e resolução do ADS1015 | 35 | 32 | 31 | 0,8 % |

**Estimativa acima de 387 Hz** (ADS1115, pulmão): o nível do espectro medido de 150 a 380 Hz é prolongado até 1000 Hz por uma reta de mínimos quadrados (dB contra log da frequência). Contra o conteúdo verdadeiro das 25 gravações, o erro absoluto mediano foi de 1,1 dB (400–550 Hz), 2,3 dB (550–750 Hz) e 3,7 dB (750–1000 Hz). É uma estimativa do fundo da respiração: um som que só exista acima de 387 Hz não aparece.

Gravações passadas por um modelo do circuito; as duas primeiras linhas a 860 amostras por segundo (ADS1115). Método, tabelas completas, testes funcionais e o que falta testar: ver o relatório técnico.

## Referências

1. Sovijärvi ARA, Vanderschoot J, Earis JE (eds.). Standardization of computerized respiratory sound analysis (CORSA). Eur Respir Rev 2000;10(77):585–649.
2. Springer DB, Tarassenko L, Clifford GD. Logistic regression-HSMM-based heart sound segmentation. IEEE Trans Biomed Eng 2016;63(4):822–832. doi:10.1109/TBME.2015.2475278
3. Springer D. Logistic Regression-HSMM-based Heart Sound Segmentation (software). PhysioNet, 2019. doi:10.13026/vnt9-kf93
4. Rocha BM et al. An open access database for the evaluation of respiratory sound classification algorithms. Physiol Meas 2019;40:035001. doi:10.1088/1361-6579/ab03ea
5. Bentley P, Nordehn G, Coimbra M, Mannor S. The PASCAL Classifying Heart Sounds Challenge 2011.
6. Texas Instruments. ADS1113, ADS1114, ADS1115 (SBAS444); ADS1013, ADS1014, ADS1015 (SBAS473).
