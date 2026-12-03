"""Simulação em pequenos sinais (análise nodal modificada) do circuito analógico do estetoscópio.

Usa a netlist extraída do cobre (netlist.py) e os valores do guia. Não é o circuito montado:
é o projeto. Modelo do LM358: ganho de malha aberta 100 dB e produto ganho-banda de 1 MHz
(valor típico de folha de dados; a peça real varia). Diodos considerados cortados (sinal
pequeno). Saída: resultados_simulacao.json e um resumo na tela.
"""
import json, os, math
import numpy as np
from netlist import carrega, VAL, pino_rede

AQUI = os.path.dirname(os.path.abspath(__file__))
MULT = {'k': 1e3, 'n': 1e-9, 'p': 1e-12, 'u': 1e-6}
def valor(s):
    return float(s[:-1]) * MULT[s[-1]] if s[-1] in MULT else float(s)

nets = carrega('atual')
pr = pino_rede(nets)
REFS = sorted({p.split('.')[0] for p in pr})
RS = [r for r in REFS if r[0] == 'R' and VAL.get(r) != 'fio']
CS = [r for r in REFS if r[0] == 'C' and VAL.get(r) != 'fio']
FIOS = [r for r in REFS if VAL.get(r) == 'fio']

def monta(vals, fonte, gbw=1e6, a0=1e5, ideal=False):
    """Devolve função H(f) -> dict rede -> tensão complexa, com 1 V na rede `fonte`."""
    # fios (RV1, CG1) unem redes
    rep = {}
    def find(n):
        while rep.get(n, n) != n:
            n = rep[n]
        return n
    for r in FIOS:
        ps = [pr[p] for p in pr if p.split('.')[0] == r]
        for a in ps[1:]:
            ra, rb = find(a), find(ps[0])
            if ra != rb:
                rep[ra] = rb
    fixas = {'GND': 0, '+12V': 0, '-12V': 0, '+3V3': 0}
    fixas[fonte] = 1
    nos = sorted({find(n) for n in nets if not n.startswith('NC_')} - set(fixas))
    idx = {n: i for i, n in enumerate(nos)}
    amps = [(u, a, b, o) for u in ('U1', 'U2', 'U3') for a, b, o in (('3', '2', '1'), ('5', '6', '7'))]
    N = len(nos) + len(amps)

    def H(f):
        s = 2j * math.pi * f
        G = np.zeros((N, N), complex); I = np.zeros(N, complex)
        for i in range(len(nos)):
            G[i, i] += 1e-12                   # condutância mínima: redes só de conector não ficam flutuando
        def adm(a, b, y):
            a, b = find(a), find(b)
            for x, z in ((a, b), (b, a)):
                if x in idx:
                    G[idx[x], idx[x]] += y
                    if z in idx:
                        G[idx[x], idx[z]] -= y
                    else:
                        I[idx[x]] += y * fixas[z]
        for r in RS:
            adm(pr[r + '.1'], pr[r + '.2'], 1 / vals[r])
        for c in CS:
            adm(pr[c + '.1'], pr[c + '.2'], s * vals[c])
        for k, (u, p, n, o) in enumerate(amps):
            j = len(nos) + k
            out, inp, inn = find(pr[f'{u}.{o}']), find(pr[f'{u}.{p}']), find(pr[f'{u}.{n}'])
            G[idx[out], j] += 1                      # corrente da saída do amp-op
            A = 1e9 if ideal else a0 / (1 + s * a0 / (2 * math.pi * gbw))
            # equação: Vout - A (V+ - V-) = 0
            G[j, idx[out]] += 1
            for nn, sg in ((inp, -A), (inn, A)):
                if nn in idx:
                    G[j, idx[nn]] += sg
                else:
                    I[j] -= sg * fixas[nn]
        v = np.linalg.solve(G, I)
        res = {n: v[i] for n, i in idx.items()}
        res.update(fixas)
        return {n: res[find(n)] for n in nets if not n.startswith('NC_')}
    return H

nom = {r: valor(VAL[r]) for r in RS + CS}
H = monta(nom, 'MIC')
PONTOS = ['MIC', 'PRE', 'AMP', 'PA1', 'PA', 'PB1', 'PB', 'AIN0']
res = {'modelo': 'LM358: A0 = 100 dB, GBW = 1 MHz; diodos cortados; microfone substituído por fonte ideal na rede MIC'}

v = H(200)
res['ganho_200Hz'] = {p: round(abs(v[p]), 3) for p in PONTOS}
res['mVpp_para_10mVpp_em_200Hz'] = {p: round(10 * abs(v[p]), 1) for p in PONTOS}

fs = np.logspace(0, 4.5, 600)
def corte(Hx, num, den, ref_f, lado):
    """Frequência em que |num/den| cai 3 dB em relação ao valor em ref_f."""
    g = np.array([abs(Hx(f)[num] / Hx(f)[den]) for f in fs])
    alvo = abs(Hx(ref_f)[num] / Hx(ref_f)[den]) / math.sqrt(2)
    i = np.where((g[:-1] - alvo) * (g[1:] - alvo) < 0)[0]
    i = i[0] if lado == 'baixo' else i[-1]
    t = (math.log(alvo) - math.log(g[i])) / (math.log(g[i + 1]) - math.log(g[i]))
    return float(math.exp(math.log(fs[i]) + t * (math.log(fs[i + 1]) - math.log(fs[i]))))
res['corte_-3dB_Hz'] = {'passa_altas (PA/AMP)': round(corte(H, 'PA', 'AMP', 200, 'baixo'), 2),
                        'passa_baixas (PB/PA)': round(corte(H, 'PB', 'PA', 200, 'alto'), 1),
                        'cadeia inteira, inferior (AIN0/MIC)': round(corte(H, 'AIN0', 'MIC', 200, 'baixo'), 2),
                        'cadeia inteira, superior (AIN0/MIC)': round(corte(H, 'AIN0', 'MIC', 200, 'alto'), 1)}
g200 = abs(H(200)['AIN0'])
res['resposta_AIN0_relativa_a_200Hz'] = {str(f): round(abs(H(f)['AIN0']) / g200, 4)
                                         for f in (5, 10, 19.4, 30, 50, 100, 200, 500, 800, 993, 1500, 2000, 3000, 4000)}
# pico da resposta na banda de passagem (ondulação)
gb = np.array([abs(H(f)['AIN0']) for f in fs]) / g200
res['maximo_relativo_na_banda'] = {'valor': round(float(gb.max()), 4), 'em_Hz': round(float(fs[gb.argmax()]), 1)}

# efeito do amp-op real: comparar com amp-op ideal
Hi = monta(nom, 'MIC', ideal=True)
res['efeito_do_GBW_do_LM358'] = {str(f): round(abs(H(f)['AIN0']) / abs(Hi(f)['AIN0']), 4) for f in (200, 500, 993, 2000)}

# tolerância: R 5 %, C 10 %, distribuição uniforme, 300 montagens
rng = np.random.default_rng(1)
gan, fh, fl = [], [], []
for _ in range(300):
    vals = {r: nom[r] * (1 + rng.uniform(-0.05, 0.05)) for r in RS}
    vals.update({c: nom[c] * (1 + rng.uniform(-0.10, 0.10)) for c in CS})
    Hm = monta(vals, 'MIC')
    gan.append(abs(Hm(200)['AIN0']))
    fh.append(corte(Hm, 'PA', 'AMP', 200, 'baixo')); fl.append(corte(Hm, 'PB', 'PA', 200, 'alto'))
def faixa(x):
    x = np.array(x)
    return {'p5': round(float(np.percentile(x, 5)), 2), 'mediana': round(float(np.median(x)), 2), 'p95': round(float(np.percentile(x, 95)), 2)}
res['tolerancia_R5_C10_300_montagens'] = {'ganho_total_200Hz': faixa(gan), 'corte_passa_altas_Hz': faixa(fh), 'corte_passa_baixas_Hz': faixa(fl)}

# sensibilidade ao ruído do 3,3 V: 1 V na rede +3V3, microfone como circuito aberto (pior caso)
h33 = monta(nom, '+3V3')
res['ruido_do_3V3_ate_AIN0'] = {str(f): round(abs(h33(f)['AIN0']), 2) for f in (10, 50, 100, 200, 500, 1000, 2000)}
res['ruido_do_3V3_ate_VREF'] = {str(f): round(abs(h33(f)['VREF']), 4) for f in (10, 50, 200, 1000)}

# ponto de operação em corrente contínua (diodos cortados, amp-ops sem offset)
res['DC'] = {'VREF_V': round(3.3 * nom['R2'] / (nom['R1'] + nom['R2']), 3), 'AIN0_V': round(3.3 * nom['R2'] / (nom['R1'] + nom['R2']), 3),
             'saidas_dos_amp_ops_V': 0.0}
# limite de entrada antes de saturar o conversor interno (0 a ~2,5 V) e antes dos diodos
res['limites'] = {'excursao_positiva_ate_2.5V_V': round(2.5 - res['DC']['AIN0_V'], 3),
                  'entrada_maxima_mVpp_sem_saturar_ADC': round(2 * (2.5 - res['DC']['AIN0_V']) / g200 * 1000, 1),
                  'entrada_maxima_mVpp_ate_0V_ou_3.3V': round(2 * 1.65 / g200 * 1000, 1),
                  'tensao_no_pino_quando_D1_conduz_V': 3.3 + 0.6, 'tensao_no_pino_quando_D2_conduz_V': -0.6,
                  'limite_absoluto_do_pino_do_ESP32C3_V': '-0.3 a 3.6'}
# atenuação nas frequências que dobram sobre a banda (amostragem a 4000 Hz)
res['aliasing_fs_4000Hz'] = {f'{f} Hz aparece em {4000 - f} Hz': round(20 * math.log10(abs(H(f)['AIN0']) / g200), 1) for f in (3000, 3500, 3900)}
json.dump(res, open(os.path.join(AQUI, 'resultados_simulacao.json'), 'w'), indent=1, ensure_ascii=False)
print(json.dumps(res, indent=1, ensure_ascii=False))
