# estetoscopio-esp32

Estetoscópio digital experimental. Um ESP32-C3 Super Mini lê um microfone de ausculta por um ADS1115 e envia os valores crus por Bluetooth ou USB; um aplicativo web toca, mostra e grava o som.

**Aplicativo:** https://daviazvd.github.io/estetoscopio-esp32/

**Documentação (funcionamento, montagem e testes):** [docs/ausculta_documentacao.pdf](docs/ausculta_documentacao.pdf)

> Projeto acadêmico (Engenharia Elétrica, UFMG). Não é dispositivo médico e não deve ser usado para diagnóstico.

## Estado

- **Aplicativo:** testado em navegador com sinais de taxa conhecida e com 60 gravações reais passadas por um modelo do circuito e do ADS1115.
- **Firmware:** escrito e revisado, mas ainda não compilado nem executado em placa.
- **Aparelho montado:** ainda não testado. A lista de verificação da primeira ligação está na documentação.

## O que o aplicativo faz

1. **O som.** Ouvir ao vivo (com fones) e gravar em WAV o sinal cru.
2. **Duas vistas do mesmo trecho, com o mesmo eixo de tempo:** forma de onda sobre papel quadriculado e espectrograma em tons de cinza.
3. **Um valor calculado:** frequência cardíaca (bpm) ou respiratória (rpm).

Escolhe-se o que ouvir; cada modo tem seu filtro e uma única posição do microfone.

| Modo | Filtro digital | Posição |
|---|---|---|
| Coração | 25 a 400 Hz (387 Hz com o ADS1115) | foco mitral |
| Pulmão | 100 a 1000 Hz (387 Hz com o ADS1115) | frente, lado direito |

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
| `docs/` | Documentação em PDF (com o fonte LaTeX) e QR code. |
| `testes/` | Programas de teste e resultados. |
| `.github/workflows/pages.yml` | Publica o aplicativo no GitHub Pages a cada envio para `main`. |

## Montagem em resumo

| ADS1115 | ESP32-C3 Super Mini |
|---|---|
| VDD, GND | 3V3, GND |
| SDA, SCL | GPIO5, GPIO6 |
| ALERT/RDY | GPIO7 (obrigatório) |
| ADDR | GND |
| AIN0 | saída do circuito analógico, polarizada em metade de VDD |

Com as 860 amostras por segundo do ADS1115, o passa-baixas analógico de 1 kHz precisa cair para cerca de 350 Hz (capacitores multiplicados por 2,9), para reduzir o aliasing. A alternativa é usar o conversor interno do ESP32-C3 a 4000 amostras por segundo (`ADC_INTERNO` no firmware). Detalhes e números na documentação.

## Resultados dos testes

| | Gravações | Com leitura | Erro até 10 % | Erro mediano |
|---|---|---|---|---|
| Frequência respiratória (ICBHI, anotada por especialistas) | 25 | 25 | 19 | 3,3 % |
| Frequência cardíaca (PASCAL, referência por dois métodos) | 35 | 32 | 30 | 1,1 % |

Gravações passadas por um modelo do circuito e amostradas a 860 por segundo. Método, tabelas completas, testes funcionais e o que falta testar: ver a documentação.

## Referências

1. Sovijärvi ARA, Vanderschoot J, Earis JE (eds.). Standardization of computerized respiratory sound analysis (CORSA). Eur Respir Rev 2000;10(77):585–649.
2. Springer DB, Tarassenko L, Clifford GD. Logistic regression-HSMM-based heart sound segmentation. IEEE Trans Biomed Eng 2016;63(4):822–832. doi:10.1109/TBME.2015.2475278
3. Springer D. Logistic Regression-HSMM-based Heart Sound Segmentation (software). PhysioNet, 2019. doi:10.13026/vnt9-kf93
4. Rocha BM et al. An open access database for the evaluation of respiratory sound classification algorithms. Physiol Meas 2019;40:035001. doi:10.1088/1361-6579/ab03ea
5. Bentley P, Nordehn G, Coimbra M, Mannor S. The PASCAL Classifying Heart Sounds Challenge 2011.
6. Texas Instruments. ADS1113, ADS1114, ADS1115 (SBAS444).
