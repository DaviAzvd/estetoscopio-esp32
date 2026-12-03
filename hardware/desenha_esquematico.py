"""Esquemático no padrão de desenho elétrico (folha com colunas numeradas, fios em vermelho,
símbolos e textos em azul, jumpers em verde vivo), gerado com schemdraw a partir da netlist.

Teste embutido: cada peça desenhada declara as duas redes entre as quais está, e o programa
falha se isso divergir da netlist extraída do cobre. Cada jumper desenhado é conferido contra
os grupos de cobre: suas duas pontas têm de estar em cobres diferentes e na mesma rede final.
Gera esquematico.pdf e esquematico.png."""
import json
import schemdraw, schemdraw.elements as elm
from matplotlib.patches import Rectangle
from netlist import carrega, pino_rede, VAL

pr = pino_rede(carrega('atual'))
sim = json.load(open('resultados_simulacao.json'))['mVpp_para_10mVpp_em_200Hz']
AZ, VM, VD = '#1414d2', '#e00000', '#00e600'
usados, jps = {}, {}

def chk(ref, a, b):
    real = {pr[ref + '.1'], pr[ref + '.2']}
    assert real == {a, b}, (ref, real, (a, b))
    usados[ref] = True
def rot(ref):
    v = VAL[ref].replace('k', ' k').replace('n', ' n').replace('u', ' µ').replace('p', ' p').replace('.', ',')
    return f'{ref}\n{v}'
def mv(x):
    return f'{x / 1000:.2f} V'.replace('.', ',') if x >= 1000 else f'{x:.0f} mV'
ESP = {'TP1 MIC': '≈2 V | 10 mV', 'PRE': '0 V | ' + mv(sim['PRE']), 'TP2 AMP': '0 V | ' + mv(sim['AMP']),
       'TP3 PA1': '0 V | ' + mv(sim['PA1']), 'TP4 PA': '0 V | ' + mv(sim['PA']), 'TP5 PB1': '0 V | ' + mv(sim['PB1']),
       'TP6 PB': '0 V | ' + mv(sim['PB']), 'TP7 AIN0': '1,65 V | ' + mv(sim['AIN0']), 'TP8 VREF': '1,65 V'}

schemdraw.config(fontsize=13, color=AZ)
d = schemdraw.Drawing(unit=2.5)

def W(a, b):
    """Fio (vermelho)."""
    d.add(elm.Line().at(a).to(b).color(VM))
def J(a, b, nome, loc='top'):
    """Jumper (verde vivo, grosso), com o nome."""
    d.add(elm.Line().at(a).to(b).color(VD).linewidth(6))
    m = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
    dx, dy = {'top': (0, 0.5), 'bot': (0, -0.5), 'right': (0.75, 0), 'left': (-0.75, 0)}[loc]
    d.add(elm.Label().at((m[0] + dx, m[1] + dy)).label(nome, color='#009a00', fontsize=14))
    jps[nome] = True
def no(xy, nome=None, loc='top', ofst=None):
    d.add(elm.Dot().at(xy).color(VM))
    if nome:
        if nome in ESP:
            nome = nome + '\n' + ESP[nome]
        dy = {'top': 0.8, 'bot': -0.95, 'right': -0.1}[loc]
        dx = 0.25 if loc == 'right' else 0.12
        if ofst:
            dx, dy = ofst
        d.add(elm.Label().at((xy[0] + dx, xy[1] + dy)).label(nome, halign='left', color='#7b1fa2', fontsize=11.5))

def ganho(x, y, u, pinos, n_out, n_fb, ra, rb, rb_txt=None, jp_in=None, jp_fb=None):
    """Amp-op não inversor com a entrada + em (x, y). Devolve o ponto da saída."""
    op = d.add(elm.Opamp(leads=True).flip().anchor('in2').at((x, y)).label(f'{u}\n{pinos[0]},{pinos[1]},{pinos[2]}', loc='center', fontsize=10, ofst=(0.25, 0)))
    xo = op.out[0] + 0.8
    W(op.out, (xo, op.out[1]))
    nf = (x, op.in1[1] - 1.4)
    if jp_in:
        J(op.in1, nf, jp_in, 'left')
    else:
        W(op.in1, nf)
    no(nf)
    d.add(elm.Resistor().at(nf).down().length(2.2).label(rot(ra), loc='bot')); chk(ra, n_fb, 'GND')
    d.add(elm.Ground())
    ini = nf
    if jp_fb:
        ini = (nf[0] + 1.3, nf[1]); J(nf, ini, jp_fb, 'bot')
    d.add(elm.Resistor().at(ini).to((xo, nf[1])).label(rb_txt or rot(rb).replace('\n', ' '), loc='top', fontsize=11))
    W((xo, nf[1]), (xo, op.out[1])); no((xo, op.out[1]))
    return (xo, op.out[1])

def celula(x, y, tipo, u, pinos, n_in, n_a, n_b, n_fb, n_out, s1, s2, fb, sh, ra, rb, rb_txt=None, rb_refs=None,
           jp_s2=None, jp_sh=None, jp_b=None, jp_in=None, jp_fb=None):
    """Célula Sallen-Key. 'PA': capacitores em série; 'PB': resistores em série."""
    S, P = (elm.Capacitor, elm.Resistor) if tipo == 'PA' else (elm.Resistor, elm.Capacitor)
    d.add(S().at((x, y)).right().length(2.6).label(rot(s1))); chk(s1, n_in, n_a)
    A = (x + 2.6, y); no(A)
    d.add(S().at(A).right().length(2.6).label(rot(s2))); chk(s2, n_a, n_b)
    B = (x + 5.2, y)
    if jp_s2:
        J(B, (B[0] + 1.4, y), jp_s2); B = (B[0] + 1.4, y)
    no(B)
    topo = B
    if jp_sh:
        topo = (B[0], y - 1.3); J(B, topo, jp_sh, 'right')
    d.add(P().at(topo).down().length(2.2).label(rot(sh), loc='bot')); chk(sh, n_b, 'GND')
    d.add(elm.Ground())
    xop = B[0] + 2.4
    if jp_b:
        J(B, (xop, y), jp_b)
    else:
        W(B, (xop, y))
    out = ganho(xop, y, u, pinos, n_out, n_fb, ra, rb, rb_txt, jp_in, jp_fb)
    for r in (rb_refs or [rb]):
        usados[r] = True
    if rb_refs is None:
        chk(rb, n_out, n_fb)
    W(A, (A[0], y + 2.6))
    d.add(P().at((A[0], y + 2.6)).to((out[0], y + 2.6)).label(rot(fb))); chk(fb, n_a, n_out)
    W((out[0], y + 2.6), out)
    return out

def titulo(xy, t):
    d.add(elm.Label().at(xy).label(t, halign='left', fontsize=15))

# ================================================================== linha 1: amplificação e passa-altas
Y1 = 0
titulo((-1.6, Y1 + 4.9), '1  AMPLIFICAÇÃO (U3)')
d.add(elm.Vdd().at((0, Y1 + 3.2)).label('+3V3'))
d.add(elm.Resistor().at((0, Y1 + 3.2)).down().length(3.2).label(rot('RBIAS1'))); chk('RBIAS1', '+3V3', 'MIC')
no((0, Y1), 'TP1 MIC', ofst=(-2.9, -1.1))
W((0, Y1), (-1.6, Y1))
d.add(elm.Mic().at((-1.6, Y1)).down().label('J1', loc='top'))
d.add(elm.Ground())
d.add(elm.Capacitor().at((0, Y1)).right().length(2.6).label(rot('C1'))); chk('C1', 'MIC', 'U3_INP')
no((2.6, Y1))
d.add(elm.Resistor().at((2.6, Y1)).down().length(2.2).label(rot('R3'), loc='bot')); chk('R3', 'U3_INP', 'GND')
d.add(elm.Ground())
W((2.6, Y1), (5.0, Y1))
op = d.add(elm.Opamp(leads=True).flip().anchor('in2').at((5.0, Y1)).label('U3\n3,2,1', loc='center', fontsize=10, ofst=(0.25, 0)))
xo = op.out[0] + 0.8
W(op.out, (xo, op.out[1]))
nf = (5.0, op.in1[1] - 1.4)
W(op.in1, nf); no(nf)
W(nf, (nf[0], nf[1] - 0.9))
d.add(elm.Resistor().at((nf[0], nf[1] - 0.9)).down().length(2.2).label('RG1 5,1 k\n(CG1 = fio)', loc='bot')); chk('RG1', 'U3_INN', 'RG_CG'); chk('CG1', 'RG_CG', 'GND')
d.add(elm.Ground())
d.add(elm.Resistor().at(nf).to((xo, nf[1])).label('RF1 100 k || CF1 470 p', loc='bot', fontsize=11)); chk('RF1', 'PRE', 'U3_INN'); chk('CF1', 'PRE', 'U3_INN')
W((xo, nf[1]), (xo, op.out[1])); no((xo, op.out[1]), 'PRE')
x2 = xo + 2.6
J((xo, op.out[1]), (x2, op.out[1]), 'JP12', 'bot')                    # U3 pino 1 -> U3 pino 5
op2 = d.add(elm.Opamp(leads=True).flip().anchor('in2').at((x2, op.out[1])).label('U3\n5,6,7', loc='center', fontsize=10, ofst=(0.25, 0)))
xo2 = op2.out[0] + 0.8
W(op2.out, (xo2, op2.out[1]))
nf2 = (x2, op2.in1[1] - 1.4)
W(op2.in1, nf2); no(nf2)
d.add(elm.Line().at(nf2).to((xo2, nf2[1])).color(VM).label('RV1 = fio', loc='bot', fontsize=11))
W((xo2, nf2[1]), (xo2, op2.out[1]))
d.add(elm.Resistor().at(nf2).down().length(2.2).label('R4\n10 k\n(opcional)', loc='bot')); chk('R4', 'U3B_INN', 'GND')
d.add(elm.Ground())
assert pr['RV1.1'] == pr['RV1.2'] == 'U3B_INN' and pr['RV1.3'] == 'AMP' and pr['U3.6'] == 'U3B_INN' and pr['U3.5'] == 'PRE'
usados['RV1'] = True
AMP = (xo2, op2.out[1]); no(AMP, 'TP2 AMP')

x3 = AMP[0] + 3.2
J(AMP, (x3, AMP[1]), 'JP5', 'bot')                                    # TP2 -> C11
titulo((x3, Y1 + 4.9), '2  PASSA-ALTAS 19,4 Hz (U1)')
PA1 = celula(x3, AMP[1], 'PA', 'U1', (3, 2, 1), 'AMP', 'HP1_A', 'HP1_B', 'HP1_FB', 'PA1', 'C11', 'C12', 'R11', 'R12', 'RA1', 'RB1', jp_sh='JP6')
no(PA1, 'TP3 PA1')
x4 = PA1[0] + 3.2
W(PA1, (x4, PA1[1]))
PAo = celula(x4, PA1[1], 'PA', 'U1', (5, 6, 7), 'PA1', 'HP2_A', 'HP2_B', 'HP2_FB', 'PA', 'C21', 'C22', 'R21', 'R22', 'RA2', 'RB21',
             rb_txt='RB21 a RB24 (12,33 k)', rb_refs=['RB21', 'RB22', 'RB23', 'RB24'], jp_fb='JP8')
assert pr['RB21.1'] == 'PA' and pr['RB24.2'] == 'HP2_FB' and pr['RB21.2'] == pr['RB22.1'] and pr['RB22.2'] == pr['RB23.1'] and pr['RB23.2'] == pr['RB24.1']
PA = (PAo[0] + 2.0, PAo[1])
J(PAo, PA, 'JP7', 'bot')                                              # U1 pino 7 -> TP4
no(PA, 'TP4 PA')
d.add(elm.Line().at(PA).to((PA[0] + 1.0, PA[1])).color(VM))
d.add(elm.Label().at((PA[0] + 1.15, PA[1])).label('→ PA\n(linha de baixo)', halign='left', fontsize=11))

# ================================================================== linha 2: passa-baixas e condicionamento
Y2 = -13.0
titulo((-1.6, Y2 + 4.9), '3  PASSA-BAIXAS 993 Hz (U2)')
d.add(elm.Label().at((-2.0, Y2)).label('PA →', fontsize=12))
W((-1.2, Y2), (0, Y2))
PB1 = celula(0, Y2, 'PB', 'U2', (3, 2, 1), 'PA', 'LP1_A', 'LP1_B', 'LP1_FB', 'PB1', 'R31', 'R32', 'C31', 'C32', 'RA3', 'RB3',
             jp_s2='JP9', jp_b='JP10', jp_in='JP11')
no(PB1, 'TP5 PB1')
x5 = PB1[0] + 3.2
W(PB1, (x5, PB1[1]))
PB = celula(x5, PB1[1], 'PB', 'U2', (5, 6, 7), 'PB1', 'LP2_A', 'LP2_B', 'LP2_FB', 'PB', 'R41', 'R42', 'C41', 'C42', 'RA4', 'RB41',
            rb_txt='RB41 a RB44 (12,33 k)', rb_refs=['RB41', 'RB42', 'RB43', 'RB44'])
assert pr['RB41.1'] == 'PB' and pr['RB44.2'] == 'LP2_FB' and pr['RB41.2'] == pr['RB42.1'] and pr['RB42.2'] == pr['RB43.1'] and pr['RB43.2'] == pr['RB44.1']
no(PB, 'TP6 PB')

x6 = PB[0] + 2.8
titulo((x6, Y2 + 4.9), '4  CONDICIONAMENTO E ESP32-C3')
W(PB, (x6, PB[1]))
d.add(elm.Capacitor2(polar=True).at((x6 + 2.6, PB[1])).left().length(2.6).label('COUT1\n10 µ (+ à direita)', loc='bot')); chk('COUT1', 'PB', 'COUT_RS')
assert pr['COUT1.1'] == 'COUT_RS'
d.add(elm.Resistor().at((x6 + 2.6, PB[1])).right().length(2.6).label(rot('RS1'))); chk('RS1', 'COUT_RS', 'AIN0')
AIN = (x6 + 5.2, PB[1]); no(AIN, 'TP7 AIN0', ofst=(0.75, 1.5))
d.add(elm.Diode().at(AIN).up().length(2.6).label('D1', loc='bot')); assert pr['D1.2'] == 'AIN0' and pr['D1.1'] == '+3V3'; usados['D1'] = True
d.add(elm.Vdd().label('+3V3'))
d.add(elm.Diode().at((AIN[0], AIN[1] - 2.6)).up().length(2.6).label('D2', loc='bot')); assert pr['D2.1'] == 'AIN0' and pr['D2.2'] == 'GND'; usados['D2'] = True
d.add(elm.Ground().at((AIN[0], AIN[1] - 2.6)))
W(AIN, (AIN[0] + 2.2, AIN[1])); no((AIN[0] + 2.2, AIN[1]))
d.add(elm.Resistor().at((AIN[0] + 2.2, AIN[1])).down().length(2.6).label(rot('RPOL1'), loc='bot')); chk('RPOL1', 'AIN0', 'VREF')
V = (AIN[0] + 2.2, AIN[1] - 2.6); no(V, 'TP8 VREF', 'right')
J((AIN[0] + 2.2, AIN[1]), (AIN[0] + 7.4, AIN[1]), 'JP4')               # RPOL1 pino 1 -> IO4
esp = d.add(elm.Ic(pins=[elm.IcPin(name='IO4 (ADC)', side='left', pin='J4.4'), elm.IcPin(name='3V3', side='left', pin='J4.3'),
                         elm.IcPin(name='GND', side='left', pin='J4.2'), elm.IcPin(name='USB-C', side='right'), elm.IcPin(name='Bluetooth', side='right')],
                   size=(5.2, 4.6), pinspacing=1.3, leadlen=0.9).anchor('inL1').at((AIN[0] + 7.4, AIN[1])).label('ESP32-C3\nSuper Mini', loc='top', fontsize=13))
d.add(elm.Label().at((esp.inL2[0] - 0.15, esp.inL2[1])).label('+3V3', halign='right', fontsize=11))
d.add(elm.Label().at((esp.inL3[0] - 0.15, esp.inL3[1])).label('GND', halign='right', fontsize=11))
d.add(elm.Label().at((esp.inR1[0] + 0.2, esp.inR1[1])).label('→ computador', halign='left', fontsize=11))
d.add(elm.Label().at((esp.inR2[0] + 0.2, esp.inR2[1])).label('→ celular', halign='left', fontsize=11))
assert pr['J4.4'] == 'AIN0' and pr['RPOL1.1'] == 'AIN0'
W(V, (V[0], V[1] - 0.8))
xv = V[0]
W((xv, V[1] - 0.8), (xv + 3.0, V[1] - 0.8)); no((xv + 3.0, V[1] - 0.8))
d.add(elm.Resistor().at((xv + 3.0, V[1] - 0.8)).up().length(2.2).label(rot('R1'), loc='bot')); chk('R1', '+3V3', 'VREF')
d.add(elm.Vdd().label('+3V3'))
d.add(elm.Resistor().at((xv + 3.0, V[1] - 0.8)).down().length(2.2).label(rot('R2'), loc='bot')); chk('R2', 'VREF', 'GND')
d.add(elm.Ground())
d.add(elm.Capacitor().at((xv, V[1] - 0.8)).down().length(2.2).label(rot('CREF1'), loc='bot')); chk('CREF1', 'VREF', 'GND')
d.add(elm.Ground())

# ================================================================== linha 3: alimentação
Y3 = Y2 - 11.2
titulo((-1.6, Y3 + 2.4), '5  ALIMENTAÇÃO ±12 V (J2) E DESACOPLAMENTO')
yp, yg, yn = Y3, Y3 - 2.6, Y3 - 5.2
for y, t in ((yp, 'J2 pino 1\n+12 V'), (yg, 'J2 pino 2\nGND'), (yn, 'J2 pino 3\n−12 V')):
    d.add(elm.Dot(open=True).at((0, y)).color(AZ))
    d.add(elm.Label().at((-0.3, y)).label(t, halign='right', fontsize=11.5))
xs = [4.5, 12.5, 20.5]
J((0.15, yp), (xs[0], yp), 'JP3')                                      # J2 pino 1 -> U3 pino 8
J((xs[0], yp), (xs[1], yp), 'JP2')                                     # U3 pino 8 -> CD1 pino 1 (U1 pino 8)
J((xs[1], yp), (xs[2], yp), 'JP1')                                     # U1 pino 8 -> CD3 pino 1 (U2 pino 8)
W((0.15, yg), (xs[2] + 3.4, yg)); W((0.15, yn), (xs[2] + 3.4, yn))
for x, u, cp, cn in ((xs[0], 'U3', 'CD5', 'CD6'), (xs[1], 'U1', 'CD1', 'CD2'), (xs[2], 'U2', 'CD3', 'CD4')):
    no((x, yp)); no((x, yg)); no((x + 2.4, yg)); no((x + 2.4, yn))
    d.add(elm.Capacitor().at((x, yp)).to((x, yg)).label(rot(cp), loc='bot')); chk(cp, '+12V', 'GND')
    d.add(elm.Capacitor().at((x + 2.4, yg)).to((x + 2.4, yn)).label(rot(cn), loc='bot')); chk(cn, '-12V', 'GND')
    assert pr[u + '.8'] == '+12V' and pr[u + '.4'] == '-12V'
    d.add(elm.Label().at((x + 0.2, yp + 0.75)).label(f'{u} pino 8', halign='left', fontsize=11.5))
    d.add(elm.Label().at((x + 2.6, yn - 0.75)).label(f'{u} pino 4', halign='left', fontsize=11.5))
d.add(elm.Ground().at((xs[2] + 3.4, yg)).right())
d.add(elm.Label().at((27.0, Y3 + 1.2)).label(
    'ESP32-C3 Super Mini (J4, J5): mede o sinal AIN0 direto no IO4 (J4 pino 4), com o conversor interno\n'
    'de 12 bits, a 4000 amostras por segundo. Não há conversor externo.\n'
    'O 3V3 do ESP (J4 pino 3) alimenta RBIAS1, R1 e D1; GND = J4 pino 2; o 5V não é usado pela placa.\n'
    'LM358: 1 saída A, 2 entrada − A, 3 entrada + A, 4 −12 V, 5 entrada + B, 6 entrada − B, 7 saída B, 8 +12 V.\n'
    'Em roxo, em cada ponto de teste: tensão contínua esperada | tensão alternada pico a pico\n'
    'com 10 mV pico a pico, 200 Hz, aplicados no TP1 (valores da simulação do projeto).\n'
    'VERDE = jumper (fio encapado pelo lado do cobre), JP1 a JP12.', halign='left', valign='top', fontsize=11.5))

# ------------------------------------------------------------------ conferências
faltam = sorted(r for r in VAL if r[0] in 'RCD' and r not in usados)
assert not faltam, faltam
JPS = {'JP1': ('CD3.1', 'U1.8'), 'JP2': ('CD1.1', 'U3.8'), 'JP3': ('U3.8', 'J2.1'), 'JP4': ('RPOL1.1', 'J4.4'), 'JP5': ('C11.1', 'TP2.1'),
       'JP6': ('R12.1', 'C12.2'), 'JP7': ('RB21.1', 'TP4.1'), 'JP8': ('RA2.1', 'RB24.2'), 'JP9': ('R32.2', 'C32.1'),
       'JP10': ('C32.1', 'U2.3'), 'JP11': ('RB3.2', 'U2.2'), 'JP12': ('U3.1', 'U3.5')}
cobre = json.load(open('netlist_bruto.json'))['labels']          # rótulo do cobre de cada ilha (antes dos jumpers)
for n, (a, b) in JPS.items():
    assert n in jps, f'{n} não foi desenhado'
    assert pr[a] == pr[b], n
    assert cobre[a] != cobre[b], f'{n}: as duas pontas já estão no mesmo cobre'
print('peças conferidas contra a netlist:', len(usados), '| jumpers desenhados e conferidos:', len(jps), 'de 12')

# ------------------------------------------------------------------ folha com colunas numeradas e legenda
fig = d.draw(show=False)
ax = fig.ax
x0, x1 = ax.get_xlim(); y0, y1 = ax.get_ylim()
x0 -= 0.6; x1 += 2.6; y0 -= 2.4; y1 += 1.6
ax.set_xlim(x0 - 0.2, x1 + 0.2); ax.set_ylim(y0 - 0.2, y1 + 0.2)
ax.add_patch(Rectangle((x0, y0), x1 - x0, y1 - y0, fc='none', ec='k', lw=1.3, zorder=10))
ax.add_patch(Rectangle((x0, y1 - 0.9), x1 - x0, 0.9, fc='#f2f2f2', ec='k', lw=0.8, zorder=9))
n = 15
for i in range(n):
    xa = x0 + (x1 - x0) * i / n
    ax.plot([xa, xa], [y1 - 0.9, y1], color='k', lw=0.6, zorder=10)
    ax.text(xa + (x1 - x0) / n / 2, y1 - 0.45, str(i), ha='center', va='center', fontsize=12, zorder=11)
tw = 21
ax.add_patch(Rectangle((x1 - tw, y0), tw, 1.9, fc='white', ec='k', lw=0.9, zorder=10))
ax.plot([x1 - tw, x1], [y0 + 0.95, y0 + 0.95], color='k', lw=0.5, zorder=11)
ax.text(x1 - tw + 0.3, y0 + 1.42, 'ESTETOSCÓPIO DIGITAL: circuito analógico até o ESP32-C3', fontsize=12.5, fontweight='bold', va='center', zorder=11)
ax.text(x1 - tw + 0.3, y0 + 0.47, 'Grupo 2, EEE025 UFMG  |  esquemático  |  3/12/2026  |  rev.: ESP32-C3 direto, sem conversor externo', fontsize=11, va='center', zorder=11)
fig.fig.set_size_inches((x1 - x0) * 0.42, (y1 - y0) * 0.42)
fig.fig.savefig('esquematico.pdf', bbox_inches='tight', pad_inches=0.05)
fig.fig.savefig('esquematico.png', dpi=110, bbox_inches='tight', pad_inches=0.05)
print('tamanho do desenho (unidades):', round(x1 - x0, 1), 'x', round(y1 - y0, 1))
