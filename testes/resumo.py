#!/usr/bin/env python3
"""Resume resultados.json: acertos e erros por conversor simulado.

Erro de cada gravação = |leitura do app - referência| / referência.
"dentro de 10 %" é contado sobre TODAS as gravações com referência; as que ficaram
sem leitura contam como erro. O intervalo é o de Wilson (95 %) para essa proporção.
Uso: python resumo.py   (lê resultados.json, grava resumo_por_conversor.json)
"""
import json, math, statistics as st

NOMES = {
    "860": "ADS1115 (860 amostras/s, 15 bits)",
    "3300": "ADS1015 (3300 amostras/s, 11 bits)",
    "4000": "referência (4000 amostras/s, 16 bits)",
}
NIVEL = {"": "pico em 50 % da escala", "_fraco": "pico em 5 % da escala", "_muito_fraco": "pico em 1 % da escala"}


def wilson(k, n, z=1.96):
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return round(100 * (c - h)), round(100 * (c + h))


def linha(rows):
    n = len(rows)
    lidas = [r for r in rows if r["app"]]
    err = [abs(r["app"] - r["ref"]) / r["ref"] * 100 for r in lidas]
    absu = [abs(r["app"] - r["ref"]) for r in lidas]
    sig = [(r["app"] - r["ref"]) / r["ref"] * 100 for r in lidas]
    k10 = sum(e <= 10 for e in err)
    return {
        "gravacoes_com_referencia": n,
        "sem_leitura": n - len(lidas),
        "dentro_de_5": sum(e <= 5 for e in err),
        "dentro_de_10": k10,
        "dentro_de_20": sum(e <= 20 for e in err),
        "ic95_dentro_de_10": wilson(k10, n),
        "erro_mediano_pct": round(st.median(err), 1),
        "erro_mediano_unidades": round(st.median(absu), 1),
        "erro_maximo_pct": round(max(err), 1),
        "vies_mediano_pct": round(st.median(sig), 1),
    }


res = json.load(open("resultados.json"))
out = {}
for key, rows in res.items():
    tipo, resto = key.split("_", 1)
    taxa, _, nivel = resto.partition("_")
    nivel = "_" + nivel if nivel else ""
    out[key] = {"tipo": tipo, "conversor": NOMES[taxa], "nivel": NIVEL[nivel], **linha(rows)}
    if tipo == "pulmao":
        out[key]["por_posicao"] = {p: linha([r for r in rows if r["pos"] == p]) for p in sorted({r["pos"] for r in rows})}
json.dump(out, open("resumo_por_conversor.json", "w"), ensure_ascii=False, indent=1)
for k, v in out.items():
    print(f'{k:28s} n={v["gravacoes_com_referencia"]:2d} sem={v["sem_leitura"]} <=5:{v["dentro_de_5"]:2d} <=10:{v["dentro_de_10"]:2d} '
          f'IC{v["ic95_dentro_de_10"]} <=20:{v["dentro_de_20"]:2d} med={v["erro_mediano_pct"]}% ({v["erro_mediano_unidades"]}) máx={v["erro_maximo_pct"]}% viés={v["vies_mediano_pct"]}%')
for k in ("pulmao_860", "pulmao_3300"):
    for p, v in out[k]["por_posicao"].items():
        print(f'  {k} {p}: n={v["gravacoes_com_referencia"]} <=10:{v["dentro_de_10"]} med={v["erro_mediano_pct"]}% máx={v["erro_maximo_pct"]}%')
