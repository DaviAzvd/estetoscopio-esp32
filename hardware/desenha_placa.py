"""Diagrama completo da placa, na orientação das fotos (bornes embaixo), visto pelo lado dos
componentes. Cada ilha recebe o nome da rede vindo da netlist extraída do cobre; valores do guia;
tensões esperadas da simulação (resultados_simulacao.json). Gera placa.pdf e placa.png.
O desenho é esquemático: as distâncias foram esticadas para caber os nomes; a ordem e a
vizinhança das peças são as da placa."""
import json
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, Circle
import numpy as np
from netlist import carrega, pino_rede, VAL

pos = {k: (v[0] / 10, v[1] / 10) for k, v in json.load(open('ilhas_posicao_no_guia.json')).items()}
pr = pino_rede(carrega('atual'))
sim = json.load(open('resultados_simulacao.json'))
assert set(pos) == set(pr) and len(pos) == 172

XS = [(0, 2), (6.9, 17), (17.1, 31), (22.2, 51), (29.8, 64), (34.9, 82), (45.1, 96), (51, 104), (101, 159)]
def fx(yg):
    return float(np.interp(yg, [a for a, _ in XS], [b for _, b in XS]))
def fy(xg):
    return (165.5 - xg) * 1.15 + 3
P = {k: (fx(y), fy(x)) for k, (x, y) in pos.items()}

fig, ax = plt.subplots(figsize=(7.6, 9.45))
ax.set_xlim(-1, 173); ax.set_ylim(210, -3); ax.axis('off')
ax.add_patch(Rectangle((0, 0), 172, 205, fc='#fffdf5', ec='k', lw=1.2, zorder=-2))
COR = {'GND': '#616161', '+12V': '#c62828', '-12V': '#1565c0', '+3V3': '#ef6c00'}
def cor(n):
    return COR.get(n, '#004d40')
def nome(n):
    return {'NC': 'livre'}.get(n, n) if not n.startswith('NC_') else 'livre'
rotulados = set()
def ilha(k, quad=False):
    x, y = P[k]
    if quad:
        ax.add_patch(Rectangle((x - 0.9, y - 0.9), 1.8, 1.8, fc='#b3261e', ec='k', lw=0.3, zorder=3))
    else:
        ax.add_patch(Circle((x, y), 0.9, fc='#b3261e', ec='k', lw=0.3, zorder=3))
    ax.add_patch(Circle((x, y), 0.32, fc='white', ec='none', zorder=4))
def rede(k, lado, extra='', fs=4.4, dy=0, dx=0):
    x, y = P[k]; x += dx; n = nome(pr[k]); t = (extra + ' ' + n).strip()
    kw = dict(fontsize=fs, color=cor(pr[k]), va='center', zorder=5)
    if lado == 'E':
        ax.text(x - 1.4, y + dy, t, ha='right', **kw)
    elif lado == 'D':
        ax.text(x + 1.4, y + dy, t, ha='left', **kw)
    elif lado == 'C':
        ax.text(x, y - 1.5, t, ha='center', va='bottom', rotation=90, fontsize=fs, color=cor(pr[k]), zorder=5)
    else:
        ax.text(x, y + 1.5, t, ha='center', va='top', rotation=90, fontsize=fs, color=cor(pr[k]), zorder=5)
    rotulados.add(k)

def v(s):
    return s.replace('k', ' k').replace('n', ' n').replace('u', ' µ').replace('p', ' p').replace('.', ',')

# ---------------------------------------------------------------- peças de dois terminais
quad1 = {'D1', 'D2'}                      # furo quadrado no pino 1 (catodo)
for r in sorted({k.split('.')[0] for k in P}):
    if r[0] not in 'RCD' or r == 'RV1':
        continue
    (x1, y1), (x2, y2) = P[r + '.2'], P[r + '.1']          # pino 2 à esquerda, pino 1 à direita
    assert abs(y1 - y2) < 0.3 and x1 < x2, r
    if r == 'COUT1':
        ax.add_patch(Circle(((x1 + x2) / 2, y1), 3.0, fc='white', ec='k', lw=0.6, zorder=2))
        ax.text((x1 + x2) / 2, y1 - 3.4, 'COUT1 10 µ', fontsize=5, ha='center', va='bottom', zorder=5)
    else:
        w = x2 - x1
        ax.add_patch(Rectangle((x1 + 1.1, y1 - 1.05), w - 2.2, 2.1, fc='white', ec='k', lw=0.6, zorder=2))
        txt = f'{r} {v(VAL[r])}'
        if len(txt) * 0.95 < w - 2.6:
            ax.text((x1 + x2) / 2, y1, txt, fontsize=5, ha='center', va='center', zorder=5)
        else:
            ax.text((x1 + x2) / 2, y1 - 1.35, txt, fontsize=4.7, ha='center', va='bottom', zorder=5)
        if r in quad1:
            ax.plot([x2 - 2.0, x2 - 2.0], [y1 - 1.05, y1 + 1.05], color='k', lw=1.6, zorder=3)
    ilha(r + '.2'); ilha(r + '.1', r in quad1 or r == 'COUT1')
    if r == 'COUT1':
        ax.text(x1 - 3.4, y1, pr[r + '.2'], fontsize=4.4, ha='right', va='center', color=cor(pr[r + '.2']))
        ax.text(x2 + 3.4, y1, '+ ' + pr[r + '.1'], fontsize=4.4, ha='left', va='center', color=cor(pr[r + '.1']))
        rotulados.update({r + '.1', r + '.2'})
    else:
        rede(r + '.2', 'E'); rede(r + '.1', 'D', 'K' if r in quad1 else '')

# RV1: três furos unidos por fio
ys = [P[f'RV1.{i}'][1] for i in (1, 2, 3)]; xr = P['RV1.1'][0]
ax.add_patch(Rectangle((xr - 1.6, min(ys) - 1.6), 3.2, max(ys) - min(ys) + 3.2, fc='white', ec='k', lw=0.6, zorder=2))
for i in (1, 2, 3):
    ilha(f'RV1.{i}'); rede(f'RV1.{i}', 'E')
ax.text(xr + 2.1, sum(ys) / 3, 'RV1 = fio\nnos 3 furos', fontsize=4.7, ha='left', va='center')

# ---------------------------------------------------------------- CIs
FUN = {1: 'saída A', 2: 'ent. − A', 3: 'ent. + A', 4: 'V−', 5: 'ent. + B', 6: 'ent. − B', 7: 'saída B', 8: 'V+'}
for u, tit in (('U3', 'U3\nLM358'), ('U1', 'U1\nLM358'), ('U2', 'U2\nLM358')):
    xs = [P[f'{u}.{i}'][0] for i in range(1, 9)]; ys = [P[f'{u}.{i}'][1] for i in range(1, 9)]
    ax.add_patch(Rectangle((min(xs) + 1.4, min(ys) - 1.5), max(xs) - min(xs) - 2.8, max(ys) - min(ys) + 3.0, fc='#e0e0e0', ec='k', lw=0.8, zorder=2))
    ax.text((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2, tit, fontsize=5.2, ha='center', va='center', fontweight='bold', zorder=5)
    ax.add_patch(Circle(((min(xs) + max(xs)) / 2, max(ys) + 0.6), 0.5, fc='k', zorder=5))
    for i in range(1, 9):
        ilha(f'{u}.{i}', i == 1)
        rede(f'{u}.{i}', 'D' if i <= 4 else 'E', f'{i}')

# ---------------------------------------------------------------- pontos de teste, com valores esperados
g = sim['mVpp_para_10mVpp_em_200Hz']
def mv(x):
    return (f'{x / 1000:.2f} V'.replace('.', ',') if x >= 1000 else f'{x:.0f} mV')
TPS = {'TP1': ('MIC', 'cerca de 2 V', '10 mV (entrada)'), 'TP2': ('AMP', '0 V', mv(g['AMP'])), 'TP3': ('PA1', '0 V', mv(g['PA1'])),
       'TP4': ('PA', '0 V', mv(g['PA'])), 'TP5': ('PB1', '0 V', mv(g['PB1'])), 'TP6': ('PB', '0 V', mv(g['PB'])),
       'TP7': ('AIN0', '1,65 V', mv(g['AIN0'])), 'TP8': ('VREF', '1,65 V', 'sem sinal'), 'TP9': ('GND', '0 V', ''), 'TP10': ('GND', '0 V', '')}
for t, (n, dc, ac) in TPS.items():
    x, y = P[t + '.1']
    ilha(t + '.1'); ax.add_patch(Circle((x, y), 1.5, fc='none', ec='#00695c', lw=1.0, zorder=3))
    assert pr[t + '.1'] == n, (t, pr[t + '.1'])
    txt = f'{t} {n}\nCC: {dc}' + (f'\nCA: {ac}' if ac else '')
    lado = {'TP1': (-2.2, 0, 'right'), 'TP9': (0, -6.4, 'center'), 'TP10': (0, 2.2, 'center')}.get(t, (2.2, 0, 'left'))
    ax.text(x + lado[0], y + lado[1], txt, fontsize=4.9, ha=lado[2], va='top' if lado[1] else 'center', color='#00695c', fontweight='bold',
            bbox=dict(fc='white', ec='#00695c', lw=0.4, pad=0.8, alpha=0.95), zorder=6)
    rotulados.add(t + '.1')

# ---------------------------------------------------------------- conectores
def caixa(keys, titulo, tx, ty, ha='center', va='center'):
    xs = [P[k][0] for k in keys]; ys = [P[k][1] for k in keys]
    ax.add_patch(Rectangle((min(xs) - 1.6, min(ys) - 1.6), max(xs) - min(xs) + 3.2, max(ys) - min(ys) + 3.2, fc='white', ec='k', lw=0.7, zorder=2))
    ax.text(tx, ty, titulo, fontsize=5.6, ha=ha, va=va, fontweight='bold', zorder=5)
caixa(['J1.1', 'J1.2'], 'J1 microfone', (P['J1.1'][0] + P['J1.2'][0]) / 2, P['J1.1'][1] - 2.4, va='bottom')
ilha('J1.1', True); ilha('J1.2'); rede('J1.1', 'B', '1 MIC+ ='); rede('J1.2', 'B', '2')
assert pr['J1.1'] == 'MIC' and pr['J1.2'] == 'GND'
caixa(['J2.1', 'J2.2', 'J2.3'], 'J2 fonte', P['J2.2'][0], P['J2.2'][1] + 2.4, va='top')
for i, t in ((1, '1'), (2, '2'), (3, '3')):
    ilha(f'J2.{i}', i == 1); rede(f'J2.{i}', 'C', t)
N4 = ['5V', 'GND', '3V3', 'IO4', 'IO3', 'IO2', 'IO1', 'IO0']; N5 = ['IO5', 'IO6', 'IO7', 'IO8', 'IO9', 'IO10', 'IO20', 'IO21']
for j, nomes, lado in (('J4', N4, 'B'), ('J5', N5, 'C')):
    for i in range(1, 9):
        k = f'{j}.{i}'; ilha(k, i == 1)
        n = pr[k]; extra = f'{i} {nomes[i - 1]}'
        x, y = P[k]
        t = extra if n.startswith('NC_') or n in ('GND',) and nomes[i - 1] == 'GND' else f'{extra} = {n}'
        if n == '+3V3': t = extra
        kw = dict(fontsize=4.6, rotation=90, ha='center', zorder=5, color='#b71c1c' if n == 'AIN0' else ('k' if not n.startswith('NC_') else '#9e9e9e'),
                  fontweight='bold' if n == 'AIN0' else 'normal')
        ax.text(x, y + (1.5 if lado == 'B' else -1.5), t, va='top' if lado == 'B' else 'bottom', **kw)
        rotulados.add(k)
x4 = [P[f'J4.{i}'][0] for i in range(1, 9)]; y4 = P['J4.1'][1]; y5 = P['J5.1'][1]
ax.add_patch(Rectangle((min(x4) - 2, y5 - 1.6), max(x4) - min(x4) + 6.5, y4 - y5 + 3.2, fc='#e0f2f1', ec='k', lw=0.7, zorder=1))
ax.text((min(x4) + max(x4)) / 2, (y4 + y5) / 2, 'ESP32-C3\nSuper Mini\nUSB-C à direita', fontsize=5.2, ha='center', va='center', fontweight='bold')
N3 = ['VDD', 'GND', 'SCL', 'SDA', 'ADDR', 'ALRT', 'A0', 'A1', 'A2', 'A3']
ks = [f'J3.{i}' for i in range(1, 11)]
caixa(ks, '', 0, 0)
ax.text(P['J3.1'][0] - 2.6, (P['J3.1'][1] + P['J3.10'][1]) / 2, 'J3: soquete do ADS (vazio)', fontsize=5.6, rotation=90, ha='right', va='center', fontweight='bold')
for i in range(1, 11):
    ilha(f'J3.{i}', i == 1); rede(f'J3.{i}', 'D', f'{i} {N3[i - 1]} =', dx=1.0)
xj, yj = P['J3.1']
ax.text(xj - 1.0, yj + 3.0, 'nas fotos há solda espalhada nesta\nponta do J3: conferir pino 1 contra 2', fontsize=4.6, ha='center', va='top', color='#b71c1c')

# ---------------------------------------------------------------- jumpers
JP = {'JP1': ('CD3.1', 'U1.8'), 'JP2': ('CD1.1', 'U3.8'), 'JP3': ('U3.8', 'J2.1'), 'JP5': ('C11.1', 'TP2.1'), 'JP6': ('R12.1', 'C12.2'),
      'JP7': ('RB21.1', 'TP4.1'), 'JP8': ('RA2.1', 'RB24.2'), 'JP9': ('R32.2', 'C32.1'), 'JP10': ('C32.1', 'U2.3'),
      'JP11': ('RB3.2', 'U2.2'), 'JP12': ('U3.1', 'U3.5')}
for n, (a, b) in JP.items():
    assert pr[a] == pr[b], n                      # as duas pontas do jumper estão na mesma rede
    (xa, ya), (xb, yb) = P[a], P[b]
    ax.plot([xa, xb], [ya, yb], color='#00e600', lw=2.2, alpha=0.9, zorder=1, solid_capstyle='round')
    t = {'JP3': 0.75, 'JP1': 0.6, 'JP2': 0.6, 'JP8': 0.375, 'JP6': 0.26, 'JP9': 0.25, 'JP12': 0.12, 'JP10': 0.3, 'JP11': 0.25}.get(n, 0.5)
    ax.text(xa + (xb - xa) * t, ya + (yb - ya) * t, n, fontsize=5.4, color='#007a00', fontweight='bold', ha='center', va='center',
            bbox=dict(fc='white', ec='none', pad=0.3, alpha=0.85), zorder=6)
(xa, ya), (xb, yb) = P['RPOL1.1'], P['J4.4']
assert pr['RPOL1.1'] == pr['J4.4'] == 'AIN0'
ax.plot([xa, xb], [ya, yb], color='#00e600', lw=2.6, alpha=0.9, zorder=1, solid_capstyle='round')
ax.text(106, (ya + yb) / 2 + 12, 'JP4 (fio vermelho\nnas fotos): sinal\nAIN0 direto ao IO4.\nNo guia ia ao pino 7\n(A0) do J3.', fontsize=5, color='#007a00', fontweight='bold',
        ha='left', va='center', bbox=dict(fc='white', ec='none', pad=0.5, alpha=0.9), zorder=6)

# ---------------------------------------------------------------- títulos dos blocos
def faixa(y0, y1, x0, x1, c, t):
    ax.add_patch(Rectangle((x0, y0), x1 - x0, y1 - y0, fc=c, ec='#777', lw=0.6, alpha=0.28, zorder=-1))
    ax.text(x0 + 0.8, y0 + 0.6, t, fontsize=6.4, fontweight='bold', va='top', ha='left', zorder=5)
faixa(fy(165) - 2, fy(103.5), 1, 106, '#ffcc80', '3 Passa-baixas 993 Hz')
faixa(fy(103.5), fy(51.5), 1, 106, '#a5d6a7', '2 Passa-altas 19,4 Hz')
faixa(fy(51.5), fy(0) + 3.0, 1, 106, '#90caf9', '1 Amplificação')
faixa(fy(162), fy(116), 107.5, 171, '#bcaaa4', '4 Condicionamento')
ax.text(86, -1.4, 'Placa vista pelo lado dos componentes, na posição das fotos (bornes embaixo). Desenho fora de escala.', fontsize=6, ha='center', va='center')
ax.text(86, 207.6, 'Vermelho-escuro = ilha (quadrada = pino 1). Texto ao lado da ilha = rede. Círculo verde = ponto de teste (CC: tensão contínua; CA: pico a pico\n'
        'com 10 mV pico a pico, 200 Hz, no TP1). Linha VERDE = jumper pelo lado do cobre (JP1 a JP12). K = catodo. Cinza GND, vermelho +12 V, azul −12 V, laranja +3,3 V.',
        fontsize=5.2, ha='center', va='center')

faltam = sorted(set(P) - rotulados)
assert not faltam, faltam
print('ilhas desenhadas e nomeadas:', len(rotulados), 'de', len(P))
fig.savefig('placa.pdf', bbox_inches='tight', pad_inches=0.03)
fig.savefig('placa.png', dpi=230, bbox_inches='tight', pad_inches=0.03)
