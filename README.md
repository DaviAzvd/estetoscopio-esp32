# estetoscopio-esp32

Estetoscópio digital experimental. O som do microfone é amplificado e filtrado por um circuito analógico e medido **diretamente por um ESP32-C3 Super Mini** (conversor interno de 12 bits, 4000 amostras por segundo), sem conversor externo. O ESP envia os valores crus por Bluetooth ou USB; um aplicativo web toca, mostra e grava o som.

**Aplicativo:** https://daviazvd.github.io/estetoscopio-esp32/

**Resumo do projeto em 5 folhas (foto com os blocos, simulações, esquemático, diagrama da placa, fotos da construção e gráficos originais do ngspice):** [docs/ausculta_resumo.pdf](docs/ausculta_resumo.pdf)

**Esquemático, netlist extraída do cobre, verificação e simulações (6 páginas):** [docs/ausculta_esquematico_e_verificacao.pdf](docs/ausculta_esquematico_e_verificacao.pdf)

**Pinagem da placa e teste de cada componente (6 páginas):** [docs/ausculta_pinagem_e_testes.pdf](docs/ausculta_pinagem_e_testes.pdf)

> Projeto acadêmico (Engenharia Elétrica, UFMG). Não é dispositivo médico e não deve ser usado para diagnóstico.

## Estado: o que é medido, o que é simulado e o que falta

- **Projeto do circuito:** o esquemático foi reconstruído da imagem do cobre da placa (172 ilhas, 52 redes) e conferido por regras elétricas, sem erro de ligação. Foi simulado no ngspice 42: ganho total de 133 vezes, banda de 19,4 a 971 Hz.
- **Teste de ponta a ponta, em simulação:** 60 gravações públicas de coração e pulmão (feitas por terceiros) passaram pelo circuito simulado, por um modelo do conversor do ESP e pelo aplicativo. Com pico de 5 mV no microfone, a frequência saiu a até 10 % da referência em 32 de 35 gravações de coração e 18 de 25 de pulmão.
- **Todos os números de precisão deste repositório vêm de simulação.** São uma previsão, e otimista: não incluem o microfone real, o ruído real do ESP nem o contato com a pele.
- **Firmware:** compilado e gravado no ESP32-C3 Super Mini em 03/12/2026 (Arduino IDE 2.3.10, NimBLE-Arduino 2.6.0).
- **Aparelho montado:** em 03/12/2026 o ESP funcionava sozinho, mas parava de responder quando encaixado na placa (hipótese: ponte de solda entre 3,3 V e GND no conector J3, que não é usado). Em 26/11/2026 o circuito analógico foi visto no osciloscópio respondendo a um tom de 1000 Hz (senoide de 1,00 kHz, 7,8 V pico a pico; o ponto de medida não foi registrado). **Nenhum som foi registrado pelo ESP e pelo aplicativo até essa data.**

## Quem fez o quê

O circuito analógico (microfone, amplificador, filtros passa-altas e passa-baixas), a placa, a montagem e os testes com o aparelho são do grupo. O aplicativo, o firmware, a reconstrução do esquemático, as simulações e os testes automatizados foram feitos com auxílio de um assistente de inteligência artificial, sob orientação e revisão do grupo, como mostra o histórico de alterações. As gravações de teste são de terceiros ([origem e conferência](testes/ORIGEM_DOS_DADOS.md)).

## O circuito

Microfone (J1) → amplificação (U3, ganho 20,6) → passa-altas de 19,4 Hz (U1) → passa-baixas de 993 Hz (U2) → condicionamento (repouso em 1,65 V) → pino IO4 do ESP32-C3. Três LM358, alimentados com ±12 V. O 3,3 V do ESP alimenta o microfone e a referência.

Pontos de atenção encontrados na verificação: o sinal satura acima de cerca de 13 mV pico a pico no microfone; o pino IO4 pode sair da faixa segura com sinal forte demais e ao ligar a fonte (recomenda-se 1 kΩ em série); o microfone é alimentado pelo 3,3 V do ESP sem filtro.

## O que o aplicativo faz

1. **O som.** Ouvir ao vivo (com fones) e gravar em WAV o sinal cru.
2. **Frequência de pico do som (Hz)** em destaque, e espectrograma com a faixa esperada segundo a literatura.
3. **Forma de onda** no mesmo eixo de tempo.
4. **Batimentos ou respirações por minuto**, em número e em gráfico ao longo do tempo, com a faixa esperada em adultos em repouso (60 a 100 bpm; 12 a 20 respirações por minuto).
5. **Velocidade do traçado:** normal, lenta ou muito lenta.

| Modo | Filtro digital | Posição |
|---|---|---|
| Coração | 25 a 400 Hz | foco mitral |
| Pulmão | 100 a 1000 Hz | frente, lado direito |

## Conectar

<img src="docs/qr-app.png" width="150" alt="QR code do aplicativo">

| Aparelho | Como |
|---|---|
| Celular Android | Chrome → "Conectar ao estetoscópio" → `Ausculta-C3` → "Ouvir" |
| Computador | Chrome ou Edge, por Bluetooth ou pelo cabo USB (em "Mais opções") |
| iPhone / iPad | Safari e Chrome não dão Bluetooth a páginas; usar um navegador com Web Bluetooth, como o Bluefy |

A linha "Conversor" do aplicativo deve mostrar "ADC interno do ESP32-C3, 4.000 amostras/s nominais, 12 bits úteis".

## Arquivos

| Caminho | Conteúdo |
|---|---|
| `index.html`, `estilo.css`, `app.js` | O aplicativo. Todo o processamento está em `app.js`, comentado seção por seção. |
| `firmware/esp32c3_ausculta/` | Firmware (Arduino). Instruções de gravação e ligação no cabeçalho do arquivo. |
| `hardware/` | Netlist extraída do cobre, esquemático (desenho, KiCad e SPICE), simulações no ngspice e os programas que geram tudo. |
| `docs/` | Resumo em 5 folhas, fotos do projeto, relatório de verificação, pinagem e testes, fontes LaTeX. |
| `testes/` | Testes do aplicativo, teste de ponta a ponta com o circuito simulado, lista das gravações com SHA-256 e origem dos dados. |
| `historico/` | Documentos e testes de uma versão anterior, que usava um conversor externo. Não descrevem o aparelho atual. |

## Simulações (ngspice 42)

| Arquivo em `hardware/` | O que simula | Resultado |
|---|---|---|
| `sim_passa_altas.cir` | só o passa-altas (U1) | ganho 2,57; corte em 19,4 Hz |
| `sim_passa_baixas.cir` | só o passa-baixas (U2) | ganho 2,57; corte em 993 Hz |
| `sim_cadeia.cir` | tudo menos o ESP | ganho 133; banda de 19,4 a 971 Hz |
| `estetoscopio_completo.cir` | tudo, com o pino do ESP | ponto de operação, resposta e senoide de teste |

Cada arquivo roda com `ngspice -b arquivo`. Os gráficos desenhados pelo próprio ngspice, com o arquivo exato de cada um, estão em `hardware/ngspice_original/`. O modelo do LM358 é simplificado (ganho, banda, taxa de subida e saturação); o microfone é uma fonte ideal.

## Referências

1. Sovijärvi ARA, Vanderschoot J, Earis JE (eds.). Standardization of computerized respiratory sound analysis (CORSA). Eur Respir Rev 2000;10(77):585–649.
2. Springer DB, Tarassenko L, Clifford GD. Logistic regression-HSMM-based heart sound segmentation. IEEE Trans Biomed Eng 2016;63(4):822–832. doi:10.1109/TBME.2015.2475278
3. Rocha BM et al. An open access database for the evaluation of respiratory sound classification algorithms. Physiol Meas 2019;40:035001. doi:10.1088/1361-6579/ab03ea
4. Bentley P, Nordehn G, Coimbra M, Mannor S. The PASCAL Classifying Heart Sounds Challenge 2011.
