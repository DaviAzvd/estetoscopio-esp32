#!/usr/bin/env python3
"""Gera gravacoes_usadas.csv: uma linha por gravação original usada nos testes, com o
SHA-256 do arquivo, para que qualquer pessoa confira que tem exatamente os mesmos dados.

Uso: python origem_das_gravacoes.py PASTA_ICBHI PASTA_PASCAL_NORMAL PASTA_DADOS
     (PASTA_DADOS é a saída de simular_cadeia.py, onde está refs.json)
"""
import csv, hashlib, json, os, sys, wave

icbhi, pascal, dados = sys.argv[1:4]
refs = json.load(open(os.path.join(dados, "refs.json")))
diag = {}
p = os.path.join(os.path.dirname(os.path.abspath(icbhi)), "patient_diagnosis.csv")
if os.path.exists(p):
    diag = {r["Patient_ID"]: r for r in csv.DictReader(open(p))}

rows = []
for key in sorted(refs):
    tipo, nome = key.split("__", 1)
    path = os.path.join(icbhi if tipo == "pulmao" else pascal, nome + ".wav")
    with wave.open(path) as w:
        fs, bits, dur = w.getframerate(), 8 * w.getsampwidth(), w.getnframes() / w.getframerate()
    r = refs[key]
    suj = nome.split("_")[0] if tipo == "pulmao" else ""
    rows.append({
        "tipo": tipo,
        "arquivo_original": nome + ".wav",
        "sha256": hashlib.sha256(open(path, "rb").read()).hexdigest(),
        "taxa_Hz": fs, "bits": bits, "duracao_s": round(dur, 2),
        "sujeito": suj,
        "diagnostico": diag.get(suj, {}).get("DIAGNOSIS", "") if suj else "rótulo da base: normal",
        "idade_anos": diag.get(suj, {}).get("AGE", "") if suj else "",
        "posicao": r.get("pos", ""),
        "referencia_por_minuto": "" if r["ref"] is None else round(r["ref"], 2),
        "origem_da_referencia": "ciclos anotados na base (arquivo .txt)" if tipo == "pulmao"
        else ("dois métodos automáticos concordantes (simular_cadeia.py)" if r["ref"] else "sem referência: os dois métodos discordaram em mais de 8 %"),
        "entra_na_contagem_de_acertos": "sim" if r["ref"] else "não",
    })
with open("gravacoes_usadas.csv", "w", newline="", encoding="utf8") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0]))
    w.writeheader(); w.writerows(rows)
print(len(rows), "gravações;", sum(r["entra_na_contagem_de_acertos"] == "sim" for r in rows), "com referência")
