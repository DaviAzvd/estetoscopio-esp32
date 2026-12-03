#!/bin/sh
# Baixa as gravações públicas usadas nos testes, nas mesmas versões conferidas em
# ORIGEM_DOS_DADOS.md, e gera os arquivos de teste em ./dados.
# Requer git, python3, numpy e scipy. Uso: sh baixar_gravacoes.sh
set -e
mkdir -p originais && cd originais

# Pulmão: ICBHI 2017 (cópia pública). Baixa só as 25 gravações usadas e suas anotações.
if [ ! -d pulmao ]; then
  git clone --filter=blob:none --no-checkout https://github.com/aashnajoshi/Respiratory_Sound_Dataset pulmao
  (cd pulmao && git sparse-checkout init --no-cone &&
   { echo "/patient_diagnosis.csv"; awk -F, '$1=="pulmao"{sub(/\.wav$/,"",$2); print "/audio_and_txt_files/"$2".*"}' ../../gravacoes_usadas.csv; } > .git/info/sparse-checkout &&
   git checkout 5de1a21c4866f0368d8a990a266c3e48d25243a3)
fi

# Coração: PASCAL Classifying Heart Sounds Challenge (cópia pública), pasta "normal".
if [ ! -d coracao ]; then
  git clone --filter=blob:none --no-checkout https://github.com/Wadahupy/Heartbeat-Sounds-Dataset coracao
  (cd coracao && git sparse-checkout init --no-cone && echo "/Heartbeat_Sound/normal/" > .git/info/sparse-checkout &&
   git checkout c1f03f32dbb80f59048125c09b35f5f8b5885ba0)
fi
cd ..

python3 simular_cadeia.py originais/pulmao/audio_and_txt_files originais/coracao/Heartbeat_Sound/normal dados
python3 origem_das_gravacoes.py originais/pulmao/audio_and_txt_files originais/coracao/Heartbeat_Sound/normal dados
git diff --stat -- gravacoes_usadas.csv || true   # sem saída = mesmos arquivos (mesmos SHA-256)
