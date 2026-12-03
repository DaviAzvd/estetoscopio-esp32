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
| `projecao.mjs`, `projecao.json` | Compara a banda de 387 a 1000 Hz estimada pelo app (a 860 amostras/s) com a medida na mesma gravação a 4000 amostras/s. |
| `resultados.json` | Resultado da última execução de `gravacoes_reais.mjs`. |

## Como repetir

1. Baixar as gravações (não estão no repositório):
   - pulmão: ICBHI 2017 Respiratory Sound Database, arquivos `.wav` e `.txt` dos sujeitos saudáveis, posições torácicas;
   - coração: PASCAL Classifying Heart Sounds Challenge, pasta `normal`.
2. `python simular_cadeia.py PASTA_ICBHI PASTA_PASCAL dados`
3. Copiar `dados/` para `real/` na raiz do repositório e servir a raiz em `http://localhost:8765` (por exemplo, `python -m http.server 8765`).
4. `npm install playwright` e `node gravacoes_reais.mjs` (idem para os demais).
