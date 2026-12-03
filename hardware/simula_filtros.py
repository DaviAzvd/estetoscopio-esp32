"""Três simulações no ngspice 42, cada uma com seu arquivo .cir independente:
  sim_passa_altas.cir   : só o bloco do U1 (entrada AMP, saída PA)
  sim_passa_baixas.cir  : só o bloco do U2 (entrada PA, saída PB)
  sim_cadeia.cir        : tudo menos o ESP32-C3 (entrada MIC, saída AIN0)
Gera os arquivos, roda o ngspice, grava resultados_filtros.json e a figura simulacoes.png.
As ligações vêm da netlist extraída do cobre; os valores, do guia de soldagem."""
import json, os, subprocess, tempfile
import numpy as np
from netlist import carrega, pino_rede, VAL
from spice_circuito import MODELOS, nd

pr = pino_rede(carrega('atual'))
def linha(r):
    v = VAL[r]
    if r == 'CG1': return f'RCG1 {nd(pr["CG1.1"])} {nd(pr["CG1.2"])} 1m'
    if r == 'RV1': return f'RRV1 {nd(pr["RV1.1"])} {nd(pr["RV1.3"])} 1m'
    if r[0] == 'D': return f'{r} {nd(pr[r + ".2"])} {nd(pr[r + ".1"])} D1N4148'
    return f'{r} {nd(pr[r + ".1"])} {nd(pr[r + ".2"])} {v}'
def amp(u):
    return [f'X{u}{s} {nd(pr[f"{u}.{p}"])} {nd(pr[f"{u}.{n}"])} P12V N12V {nd(pr[f"{u}.{o}"])} LM358M vos=0' for s, (p, n, o) in (('A', (3, 2, 1)), ('B', (5, 6, 7)))]
FONTES = ['VP12 P12V 0 DC 12', 'VN12 N12V 0 DC -12']
B1 = ['RBIAS1', 'C1', 'R3', 'RF1', 'CF1', 'RG1', 'CG1', 'RV1', 'R4', 'CD5', 'CD6']
B2 = ['C11', 'C12', 'R11', 'R12', 'RA1', 'RB1', 'C21', 'C22', 'R21', 'R22', 'RA2', 'RB21', 'RB22', 'RB23', 'RB24', 'CD1', 'CD2']
B3 = ['R31', 'R32', 'C31', 'C32', 'RA3', 'RB3', 'R41', 'R42', 'C41', 'C42', 'RA4', 'RB41', 'RB42', 'RB43', 'RB44', 'CD3', 'CD4']
B4 = ['COUT1', 'RS1', 'RPOL1', 'D1', 'D2', 'R1', 'R2', 'CREF1']
def deck(titulo, pecas, cis, fonte, saida, extra=()):
    ctl = ['.control', 'ac dec 200 1 20k', f'meas ac ganho_banda find vm({saida}) at=200', 'let lim = ganho_banda/sqrt(2)']
    return [f'* {titulo}', '* Gerado por simula_filtros.py. Rodar: ngspice -b <arquivo>', MODELOS] + [linha(r) for r in pecas] + \
           [l for u in cis for l in amp(u)] + FONTES + list(extra) + [fonte] + ctl
CASOS = {
 'passa_altas': dict(arq='sim_passa_altas.cir', ent='AMP', sai='pa', lados=('rise',),
    deck=deck('Passa-altas (U1): entrada na rede AMP, saida na rede PA', B2, ['U1'], 'VIN AMP 0 DC 0 AC 1', 'pa')),
 'passa_baixas': dict(arq='sim_passa_baixas.cir', ent='PA', sai='pb', lados=('fall',),
    deck=deck('Passa-baixas (U2): entrada na rede PA, saida na rede PB', B3, ['U2'], 'VIN PA 0 DC 0 AC 1', 'pb')),
 'cadeia': dict(arq='sim_cadeia.cir', ent='MIC', sai='ain0', lados=('rise', 'fall'),
    deck=deck('Cadeia completa sem o ESP32-C3: entrada na rede MIC, saida na rede AIN0', B1 + B2 + B3 + B4, ['U3', 'U1', 'U2'],
              'VIN MIC 0 DC 2 AC 1', 'ain0', extra=['V3V3 P3V3 0 DC 3.3'])),
}
res, curvas = {'simulador': 'ngspice 42', 'modelo_do_LM358': 'simplificado: 100 dB, ~0,96 MHz, 0,3 V/us, saida limitada'}, {}
for nome, c in CASOS.items():
    d = list(c['deck'])
    for i, lado in enumerate(c['lados']):
        d.append(f'meas ac corte_{lado} when vm({c["sai"]})=lim {lado}=1')
    d += [f'meas ac g10 find vm({c["sai"]}) at=10', f'meas ac g100 find vm({c["sai"]}) at=100', f'meas ac g2000 find vm({c["sai"]}) at=2000',
          f'meas ac g4000 find vm({c["sai"]}) at=4000', f'meas ac gmax max vm({c["sai"]})', f'wrdata CURVA vdb({c["sai"]}) vp({c["sai"]})', '.endc', '.end']
    open(c['arq'], 'w').write('\n'.join(d).replace('wrdata CURVA', f'wrdata curva_{nome}.txt') + '\n')
    with tempfile.TemporaryDirectory() as td:
        t = subprocess.run(['ngspice', '-b', os.path.abspath(c['arq'])], capture_output=True, text=True, cwd=td).stdout
        a = np.loadtxt(os.path.join(td, f'curva_{nome}.txt'))
    m = {}
    for l in t.splitlines():
        p = l.split('=')
        if len(p) >= 2 and p[0].strip() in ('ganho_banda', 'corte_rise', 'corte_fall', 'g10', 'g100', 'g2000', 'g4000', 'gmax'):
            m[p[0].strip()] = float(p[1].split()[0])
    g = m['ganho_banda']
    res[nome] = {'arquivo': c['arq'], 'entrada': c['ent'], 'saida': c['sai'].upper(), 'ganho_na_banda_200Hz': round(g, 3),
                 'ganho_na_banda_dB': round(20 * np.log10(g), 2),
                 'corte_-3dB_Hz': [round(m[k], 2) for k in ('corte_rise', 'corte_fall') if k in m],
                 'relativo_ao_ganho_da_banda_dB': {f'{f} Hz': round(20 * np.log10(m[k] / g), 1) for f, k in ((10, 'g10'), (100, 'g100'), (2000, 'g2000'), (4000, 'g4000'))},
                 'pico_acima_da_banda_dB': round(20 * np.log10(m['gmax'] / g), 3)}
    curvas[nome] = (a[:, 0], a[:, 1] - 20 * np.log10(g), np.degrees(a[:, 3]))
json.dump(res, open('resultados_filtros.json', 'w'), indent=1, ensure_ascii=False)
print(json.dumps(res, indent=1, ensure_ascii=False))
np.savez('curvas_filtros.npz', **{f'{k}_{n}': v for k, c in curvas.items() for n, v in zip(('f', 'db', 'fase'), c)})
