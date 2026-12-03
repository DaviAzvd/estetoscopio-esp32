# estetoscopio-esp32

Estetoscópio digital experimental. Um ESP32 (C3 Super Mini ou DevKit) lê um microfone de ausculta por um ADS1015 ou ADS1115 e envia os valores crus por Bluetooth ou USB; um aplicativo web toca, mostra e grava o som.

**Aplicativo:** https://daviazvd.github.io/estetoscopio-esp32/

**Instruções (2 páginas):** [docs/ausculta_instrucoes.pdf](docs/ausculta_instrucoes.pdf)

**Posição da campânula e valores esperados (2 páginas):** [docs/ausculta_posicao_e_valores.pdf](docs/ausculta_posicao_e_valores.pdf)

**Pinagem da placa, desenho 2D e teste de cada componente (6 páginas):** [docs/ausculta_pinagem_e_testes.pdf](docs/ausculta_pinagem_e_testes.pdf)

**Esquemático (KiCad), netlist extraída do cobre, simulação e pontos fracos do projeto (5 páginas):** [docs/ausculta_esquematico_e_verificacao.pdf](docs/ausculta_esquematico_e_verificacao.pdf). Arquivos em [hardware/](hardware/): `estetoscopio.kicad_sch`, `estetoscopio.cir`, `netlist_atual.json`, `resultados_simulacao.json` e os programas que os geram.

**Esquemático e diagrama completo da placa, em 2 folhas (jumpers em verde, valores esperados nos pontos de teste):** [docs/ausculta_diagrama_da_placa.pdf](docs/ausculta_diagrama_da_placa.pdf)

**Posição do microfone e protocolo de teste (1 folha):** [docs/ausculta_protocolo_de_teste.pdf](docs/ausculta_protocolo_de_teste.pdf)

**ADS1115 ou ADS1015: o que cada um mede e a precisão prevista:** [docs/ausculta_conversores.pdf](docs/ausculta_conversores.pdf)

**Relatório técnico (fórmulas, tabelas completas dos testes):** [docs/ausculta_relatorio_tecnico.pdf](docs/ausculta_relatorio_tecnico.pdf)

> Projeto acadêmico (Engenharia Elétrica, UFMG). Não é dispositivo médico e não deve ser usado para diagnóstico.

## Estado: o que é medido, o que é simulado e o que falta

- **Aplicativo:** testado em navegador com sinais de taxa conhecida e com gravações públicas de coração e pulmão (feitas por terceiros) passadas por um modelo do circuito e do conversor, nas taxas do ADS1115 e do ADS1015.
- **Todos os números de precisão deste repositório vêm dessa simulação.** São uma previsão, e otimista: a simulação não tem o ruído do microfone, do amplificador nem do contato com a pele.
- **Firmware:** compilado e gravado no ESP32-C3 Super Mini em 03/12/2026 (Arduino IDE 2.3.10, NimBLE-Arduino 2.6.0). Na placa do grupo, o ESP encontrou o ADS1115 (LED apagado, o que exige resposta no I2C e pulsos no ALERT/RDY).
- **Aparelho montado:** medidas com som ainda não registradas. Nenhum número deste repositório vem do microfone, do circuito e do conversor reais. A ficha para registrar essas medidas está no documento dos conversores.
- **Conversor do grupo:** o módulo em mãos é um ADS1115 (marcação `BOGI`). O ADS1015 é a alternativa, se for encontrado.

## Quem fez o quê

O circuito analógico (microfone, amplificador, filtros passa-altas e passa-baixas), a montagem e os testes com o aparelho são do grupo. O aplicativo, o firmware e os testes automatizados foram escritos com auxílio de um assistente de inteligência artificial, sob orientação e revisão do grupo, como mostra o histórico de alterações. As gravações de teste são de terceiros ([origem e conferência](testes/ORIGEM_DOS_DADOS.md)).

## O que o aplicativo faz

1. **O som.** Ouvir ao vivo (com fones) e gravar em WAV o sinal cru.
2. **Duas vistas do mesmo trecho, com o mesmo eixo de tempo:** forma de onda sobre papel quadriculado e espectrograma em tons de cinza.
3. **A frequência em destaque:** frequência cardíaca (bpm) ou respiratória (rpm) em número grande e em gráfico ao longo do tempo, com a faixa esperada em adultos em repouso (60 a 100 bpm; 12 a 20 respirações por minuto).
4. **Linhas de referência no espectrograma:** 150 Hz no coração; 100 e 200 Hz no pulmão.
5. **Velocidade do traçado:** normal, lenta ou muito lenta.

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
| `docs/` | Instruções (2 páginas), comparação dos conversores, relatório técnico, fontes LaTeX e QR code. |
| `testes/` | Programas de teste, resultados por gravação, lista das gravações com SHA-256 e origem dos dados. |
| `.github/workflows/pages.yml` | Publica o aplicativo no GitHub Pages a cada envio para `main`. |

## Montagem em resumo

| Módulo ADS | ESP32-C3 Super Mini | ESP32 DevKit |
|---|---|---|
| VDD, GND | 3V3, GND | 3V3, GND |
| SDA, SCL | GPIO6, GPIO7 | GPIO21, GPIO22 |
| ALERT/RDY (obrigatório) | GPIO4 | GPIO19 |
| ADDR | GND | GND |
| A0 | saída do circuito analógico, polarizada em metade de VDD | idem |

**ADS1015 ou ADS1115.** Os dois têm a mesma pinagem e vêm na mesma placa ("GY-ADS1115/ADS1015"). O firmware detecta qual está ligado medindo a taxa de conversão na partida. O aplicativo mostra, na linha "Conversor", o chip informado e a taxa que ele mesmo mediu, e avisa se as duas não combinarem. No chip: marcação `BRPI` = ADS1015, `BOGI` = ADS1115; a marcação ajuda, mas o que prova é a taxa medida, porque há módulos vendidos como ADS1015 com chip ADS1115.

| | ADS1015 | ADS1115 |
|---|---|---|
| Taxa | 3300 amostras/s | 860 amostras/s |
| Bits em modo simples | 11 | 15 |
| Banda medida | até 1000 Hz | até 387 Hz |
| Passa-baixas analógico (993 Hz na placa) | serve como está | recomenda-se baixar para ~340 Hz: R31, R32, R41 e R42 de 1,6 kΩ para 4,7 kΩ |

## Resultados dos testes (simulação com gravações públicas)

| | Gravações | Com leitura | Erro até 10 % (IC 95 %) | Erro mediano |
|---|---|---|---|---|
| Respiratória, ADS1115 (860 amostras/s, 15 bits) | 25 | 25 | 19 (57 a 89 %) | 3,3 % |
| Respiratória, ADS1015 (3300 amostras/s, 11 bits) | 25 | 25 | 18 (52 a 86 %) | 3,3 % |
| Cardíaca, ADS1115 | 35 | 32 | 30 (71 a 94 %) | 1,1 % |
| Cardíaca, ADS1015 | 35 | 32 | 31 (74 a 95 %) | 0,8 % |

Na leitura da frequência os dois conversores empatam: a diferença é de uma gravação. O que muda é a faixa medida (387 Hz contra 1000 Hz) e a sensibilidade ao ganho: com o sinal muito fraco (pico em 1 % da escala), a leitura respiratória com o ADS1015 cai para 13 de 25, e com o ADS1115 não muda.

Referências: no pulmão, ciclos anotados por especialistas na base ICBHI (pessoas saudáveis, todas crianças ou adolescentes). No coração, a base PASCAL não traz a frequência; ela foi calculada aqui por dois métodos, e só as 35 gravações (de 65) em que eles concordaram entram na conta, o que favorece o resultado.

**Estimativa acima de 387 Hz (estudo, fora do aplicativo desde 03/12/2026).** O aplicativo mostra apenas a faixa medida. No estudo, feito com a versão anterior, o nível do espectro medido de 150 a 380 Hz é prolongado até 1000 Hz por uma reta de mínimos quadrados (dB contra log da frequência). Contra o conteúdo verdadeiro das 25 gravações, o erro absoluto mediano foi de 1,1 dB (400–550 Hz), 2,3 dB (550–750 Hz) e 3,7 dB (750–1000 Hz). É uma estimativa do fundo da respiração: um som que só exista acima de 387 Hz não aparece.

Gravações passadas por um modelo do circuito; as duas primeiras linhas a 860 amostras por segundo (ADS1115). Método, tabelas completas, testes funcionais e o que falta testar: ver o relatório técnico.

## Referências

1. Sovijärvi ARA, Vanderschoot J, Earis JE (eds.). Standardization of computerized respiratory sound analysis (CORSA). Eur Respir Rev 2000;10(77):585–649.
2. Springer DB, Tarassenko L, Clifford GD. Logistic regression-HSMM-based heart sound segmentation. IEEE Trans Biomed Eng 2016;63(4):822–832. doi:10.1109/TBME.2015.2475278
3. Springer D. Logistic Regression-HSMM-based Heart Sound Segmentation (software). PhysioNet, 2019. doi:10.13026/vnt9-kf93
4. Rocha BM et al. An open access database for the evaluation of respiratory sound classification algorithms. Physiol Meas 2019;40:035001. doi:10.1088/1361-6579/ab03ea
5. Bentley P, Nordehn G, Coimbra M, Mannor S. The PASCAL Classifying Heart Sounds Challenge 2011.
6. Texas Instruments. ADS1113, ADS1114, ADS1115 (SBAS444); ADS1013, ADS1014, ADS1015 (SBAS473).
