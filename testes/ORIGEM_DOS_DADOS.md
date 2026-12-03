# Origem dos sons usados nos testes

Nenhuma gravação usada nos testes foi feita com o aparelho do grupo. São gravações públicas, feitas por terceiros com estetoscópios eletrônicos comerciais.

## De onde foram baixadas

| | Pulmão | Coração |
|---|---|---|
| Base original | ICBHI 2017 Respiratory Sound Database (Rocha et al., *Physiol. Meas.* 40(3):035001, 2019) | PASCAL Classifying Heart Sounds Challenge (Bentley, Nordehn, Coimbra, Mannor, 2011) |
| Site oficial | https://bhichallenge.med.auth.gr/ | http://www.peterjbentley.com/heartchallenge/ |
| Cópia usada | https://github.com/aashnajoshi/Respiratory_Sound_Dataset | https://github.com/Wadahupy/Heartbeat-Sounds-Dataset |
| Versão da cópia (commit) | `5de1a21c4866f0368d8a990a266c3e48d25243a3` | `c1f03f32dbb80f59048125c09b35f5f8b5885ba0` |
| Pasta | `audio_and_txt_files` | `Heartbeat_Sound/normal` |

As cópias são de terceiros, sem vínculo com os autores das bases. A de pulmão declara ter sido obtida de uma cópia no Kaggle.

## O que foi conferido

1. **Totais da base de pulmão.** A cópia tem 920 gravações de 126 pessoas. Somando todos os arquivos de anotação: 6898 ciclos respiratórios, sendo 1864 só com estertores, 886 só com sibilos, 506 com ambos e 3642 sem ruídos adventícios. São os totais publicados pelos autores. (Uma linha do arquivo `151_2p2_Ll_mc_AKGC417L.txt` tem um erro de formatação na própria cópia; ela foi contada como um ciclo com estertor. Esse arquivo não é usado nos testes.)
2. **Identidade dos arquivos.** `gravacoes_usadas.csv` traz o SHA-256 de cada gravação original usada. Quem baixar os mesmos arquivos pode conferir.
3. **Repetibilidade.** Os arquivos de teste foram gerados duas vezes a partir dos originais (`simular_cadeia.py`), em execuções separadas, e saíram idênticos byte a byte, assim como `refs.json`.

## O que não foi conferido

Não foi possível comparar as cópias, arquivo por arquivo, com a distribuição oficial das bases.

## Quais gravações foram usadas, e por quê

**Pulmão: 25 gravações de 21 pessoas.** São todas as gravações de pessoas com diagnóstico "Healthy" em `patient_diagnosis.csv` (35), menos as 10 gravadas na traqueia. Todas com o estetoscópio Meditron, 44,1 kHz, 20 s. Posições: 10 anterior esquerda, 7 anterior direita, 3 lateral esquerda, 1 lateral direita, 2 posterior esquerda, 2 posterior direita. Idades: de 3 meses a 16 anos.

**Coração: 65 gravações.** São todas as da pasta `normal` com 10 s ou mais (a pasta tem 351 arquivos). Todas a 4 kHz, 16 bits.

## Valores de referência

- **Pulmão:** 60 dividido pela duração mediana dos ciclos respiratórios anotados na própria base, descartando o primeiro e o último ciclo (que costumam estar cortados).
- **Coração:** a base não traz a frequência cardíaca. A referência é calculada em `simular_cadeia.py` por dois métodos independentes (intervalos entre picos do envelope; soma de harmônicos do espectro do envelope) e só é aceita quando os dois concordam em até 8 %. Isso aconteceu em 35 das 65 gravações; as outras 30 não entram na contagem de acertos.

## Limitações

- As pessoas saudáveis da base de pulmão são crianças e adolescentes. A frequência respiratória delas (11 a 57 por minuto nas gravações usadas) é em geral mais alta que a de um adulto em repouso.
- A referência do coração foi calculada neste trabalho, não por especialistas, e o critério de concordância tende a excluir as gravações mais ruidosas. Isso favorece o resultado.
- As gravações vêm de estetoscópios comerciais, com microfone, acoplamento e ruído diferentes dos do aparelho do grupo.

## Por que os áudios não estão neste repositório

As bases são distribuídas pelos autores para pesquisa, com citação. Para não redistribuí-las sem autorização, o repositório traz a lista dos arquivos com SHA-256 e um script que os baixa nas versões conferidas: `sh baixar_gravacoes.sh`.
