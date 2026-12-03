# Testes

Os testes rodam o aplicativo real em um Chrome automatizado (Playwright) e entregam o sinal pela mesma função que recebe os pacotes do aparelho (`onPacket`).

| Arquivo | O que faz |
|---|---|
| `simular_cadeia.py` | Passa as gravações originais por um modelo do circuito e do ADS1115, gera os arquivos de teste, mede banda e aliasing e calcula as frequências de referência. |
| `gravacoes_reais.mjs` | Entrega cada gravação ao aplicativo e compara a frequência mostrada com a referência. Determinístico. Grava `resultados.json`. |
| `sinteticos.mjs` | Sinais sintéticos de frequência conhecida. |
| `funcional.mjs` | Autoteste, áudio, gravação, leitor de quadros USB, modos, navegadores sem suporte. |
| `taxa_real.mjs` | Conversor simulado fora da taxa nominal: o aplicativo deve medir e corrigir. |
| `perda_de_pacotes.mjs` | 10 % de perda: a taxa medida não pode mudar. |
| `ads1015.mjs` | ADS1015 simulado pelo USB: configuração de 3300 amostras/s e 11 bits, áudio e aviso de conversões não lidas. |
| `projecao.mjs`, `projecao.json` | Estudo feito com a versão anterior do app (commit `fd53ca3`): compara a banda de 387 a 1000 Hz estimada com a medida a 4000 amostras/s. A estimativa foi retirada do app em 03/12/2026; o programa não roda na versão atual. |
| `resultados.json` | Resultado da última execução de `gravacoes_reais.mjs`. |
| `resumo.py`, `resumo_por_conversor.json` | Acertos, erro mediano, pior erro e intervalo de confiança por conversor e por nível de sinal, a partir de `resultados.json`. |
| `banda_e_aliasing.json` | Por gravação: fração da energia abaixo de 387 Hz e erro de aliasing a 860 amostras/s. Saída de `simular_cadeia.py`. |
| `conversor.mjs`, `conversor.json` | Identificação do conversor: ADS1115, ADS1015 e o caso em que a taxa informada não bate com a medida. |
| `telas.mjs` | Gera as duas telas do documento dos conversores (fluxo simulado). |
| `ORIGEM_DOS_DADOS.md` | De onde vêm as gravações, o que foi conferido e o que não foi. |
| `gravacoes_usadas.csv`, `origem_das_gravacoes.py` | Lista das 90 gravações originais usadas, com SHA-256, e o programa que a gera. |
| `baixar_gravacoes.sh` | Baixa as gravações nas versões conferidas e gera os arquivos de teste. |

## Como repetir

1. `sh baixar_gravacoes.sh` (baixa as gravações, gera `dados/` e confere os SHA-256). Requer git, python3, numpy e scipy.
2. Copiar `dados/` para `real/` na raiz do repositório e servir a raiz em `http://localhost:8765` (por exemplo, `python -m http.server 8765`).
3. `npm install playwright` e `node gravacoes_reais.mjs` (idem para os demais `.mjs`). É preciso ter o Chrome instalado.
4. `python resumo.py` para refazer o resumo por conversor.

As gravações originais não estão no repositório; o motivo está em `ORIGEM_DOS_DADOS.md`.

Os testes rodam no computador. Nenhum deles usa o aparelho montado.
