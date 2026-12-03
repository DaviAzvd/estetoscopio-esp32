"""Desenho legível do esquemático (schemdraw), feito a partir da mesma netlist (netlist.py).
Gera esquematico.pdf e esquematico.png. As ligações desenhadas são conferidas contra a netlist
no fim do script: cada elemento desenhado declara as duas redes entre as quais está."""
import schemdraw, schemdraw.elements as elm
from netlist import carrega, pino_rede, VAL

pr = pino_rede(carrega('atual'))
usados = {}
def chk(ref, a, b):
    """Confere que a peça `ref` liga as redes a e b na netlist (em qualquer ordem)."""
    real = {pr[ref + '.1'], pr[ref + '.2']}
    assert real == {a, b}, (ref, real, (a, b))
    usados[ref] = True
def rot(ref):
    v = VAL[ref].replace('k', ' k').replace('n', ' n').replace('u', ' µ').replace('p', ' p').replace('.', ',')
    return f'{ref}\n{v}'

schemdraw.config(fontsize=10)
d = schemdraw.Drawing(unit=2.5)

def no(xy, nome=None, loc='top'):
    d.add(elm.Dot().at(xy))
    if nome:
        dy = {'top': 0.55, 'bot': -0.75, 'right': -0.1}[loc]
        dx = 0.25 if loc == 'right' else 0.12
        d.add(elm.Label().at((xy[0] + dx, xy[1] + dy)).label(nome, halign='left', color='#00695c', fontsize=9))

def ganho(x, y, u, pm, pn, po, n_out, n_fb, ra, rb, rb_txt=None):
    """Amp-op não inversor em (x, y) = entrada +. Devolve ponto de saída."""
    op = d.add(elm.Opamp(leads=True).flip().anchor('in2').at((x, y)).label(f'{u}\n{pm},{pn},{po}', loc='center', fontsize=8, ofst=(0.25, 0)))
    xo = op.out[0] + 0.8
    d.add(elm.Line().at(op.out).to((xo, op.out[1])))
    nf = (x, op.in1[1] - 1.4)
    d.add(elm.Line().at(op.in1).to(nf)); no(nf)
    d.add(elm.Resistor().at(nf).down().length(2.2).label(rot(ra), loc='bot')); chk(ra, n_fb, 'GND')
    d.add(elm.Ground())
    e = d.add(elm.Resistor().at(nf).to((xo, nf[1])).label(rb_txt or rot(rb), loc='bot'))
    d.add(elm.Line().at((xo, nf[1])).to((xo, op.out[1]))); no((xo, op.out[1]))
    return (xo, op.out[1])

def celula(x, y, tipo, u, pinos, n_in, n_a, n_b, n_fb, n_out, s1, s2, fb, sh, ra, rb, rb_txt=None, rb_refs=None):
    """Célula Sallen-Key. tipo 'PA': capacitores em série; 'PB': resistores em série."""
    S, P = (elm.Capacitor, elm.Resistor) if tipo == 'PA' else (elm.Resistor, elm.Capacitor)
    d.add(S().at((x, y)).right().length(2.6).label(rot(s1))); chk(s1, n_in, n_a)
    A = (x + 2.6, y); no(A)
    d.add(S().at(A).right().length(2.6).label(rot(s2))); chk(s2, n_a, n_b)
    B = (x + 5.2, y); no(B)
    d.add(P().at(B).down().length(2.2).label(rot(sh), loc='bot')); chk(sh, n_b, 'GND')
    d.add(elm.Ground())
    d.add(elm.Line().at(B).to((x + 7.6, y)))
    out = ganho(x + 7.6, y, u, *pinos, n_out, n_fb, ra, rb, rb_txt)
    for r in (rb_refs or [rb]):
        usados[r] = True
    if rb_refs is None:
        chk(rb, n_out, n_fb)
    chk(ra, n_fb, 'GND')
    d.add(elm.Line().at(A).to((A[0], y + 2.6)))
    d.add(P().at((A[0], y + 2.6)).to((out[0], y + 2.6)).label(rot(fb))); chk(fb, n_a, n_out)
    d.add(elm.Line().at((out[0], y + 2.6)).to(out))
    return out

# ------------------------------------------------------------------ linha 1
Y1 = 0
d.add(elm.Label().at((-1.0, Y1 + 4.6)).label('1  Amplificação (U3)', halign='left', fontsize=12, color='#0d47a1'))
d.add(elm.Vdd().at((0, Y1 + 3.2)).label('+3V3'))
d.add(elm.Resistor().at((0, Y1 + 3.2)).down().length(3.2).label(rot('RBIAS1'))); chk('RBIAS1', '+3V3', 'MIC')
no((0, Y1), 'TP1 MIC', 'bot')
d.add(elm.Line().at((0, Y1)).to((-1.6, Y1)))
d.add(elm.Mic().at((-1.6, Y1)).down().label('J1', loc='top'))
d.add(elm.Ground())
d.add(elm.Capacitor().at((0, Y1)).right().length(2.6).label(rot('C1'))); chk('C1', 'MIC', 'U3_INP')
no((2.6, Y1))
d.add(elm.Resistor().at((2.6, Y1)).down().length(2.2).label(rot('R3'), loc='bot')); chk('R3', 'U3_INP', 'GND')
d.add(elm.Ground())
d.add(elm.Line().at((2.6, Y1)).to((5.0, Y1)))
op = d.add(elm.Opamp(leads=True).flip().anchor('in2').at((5.0, Y1)).label('U3\n3,2,1', loc='center', fontsize=8, ofst=(0.25, 0)))
xo = op.out[0] + 0.8
d.add(elm.Line().at(op.out).to((xo, op.out[1])))
nf = (5.0, op.in1[1] - 1.4)
d.add(elm.Line().at(op.in1).to(nf)); no(nf)
d.add(elm.Line().at(nf).to((nf[0], nf[1] - 0.9)))
d.add(elm.Resistor().at((nf[0], nf[1] - 0.9)).down().length(2.2).label('RG1 5,1 k\n(CG1 = fio)', loc='bot')); chk('RG1', 'U3_INN', 'RG_CG'); chk('CG1', 'RG_CG', 'GND')
d.add(elm.Ground())
d.add(elm.Resistor().at(nf).to((xo, nf[1])).label('RF1 100 k\n|| CF1 470 p', loc='bot')); chk('RF1', 'PRE', 'U3_INN')
d.add(elm.Line().at((xo, nf[1])).to((xo, op.out[1]))); no((xo, op.out[1]), 'PRE')
chk('CF1', 'PRE', 'U3_INN')
# seguidor U3B
x2 = xo + 2.2
d.add(elm.Line().at((xo, op.out[1])).to((x2, op.out[1])))
op2 = d.add(elm.Opamp(leads=True).flip().anchor('in2').at((x2, op.out[1])).label('U3\n5,6,7', loc='center', fontsize=8, ofst=(0.25, 0)))
xo2 = op2.out[0] + 0.8
d.add(elm.Line().at(op2.out).to((xo2, op2.out[1])))
nf2 = (x2, op2.in1[1] - 1.4)
d.add(elm.Line().at(op2.in1).to(nf2)); no(nf2)
d.add(elm.Line().at(nf2).to((xo2, nf2[1])).label('RV1 = fio', loc='bot', fontsize=8))
d.add(elm.Line().at((xo2, nf2[1])).to((xo2, op2.out[1])))
d.add(elm.Resistor().at(nf2).down().length(2.2).label('R4\n10 k\n(opcional)', loc='bot')); chk('R4', 'U3B_INN', 'GND')
d.add(elm.Ground())
assert pr['RV1.1'] == pr['RV1.2'] == 'U3B_INN' and pr['RV1.3'] == 'AMP' and pr['U3.6'] == 'U3B_INN' and pr['U3.5'] == 'PRE'
usados['RV1'] = True
AMP = (xo2, op2.out[1]); no(AMP, 'TP2 AMP')

x3 = AMP[0] + 1.6
d.add(elm.Line().at(AMP).to((x3, AMP[1])))
d.add(elm.Label().at((x3, Y1 + 4.6)).label('2  Passa-altas 19,4 Hz (U1)', halign='left', fontsize=12, color='#1b5e20'))
PA1 = celula(x3, AMP[1], 'PA', 'U1', (3, 2, 1), 'AMP', 'HP1_A', 'HP1_B', 'HP1_FB', 'PA1', 'C11', 'C12', 'R11', 'R12', 'RA1', 'RB1')
no(PA1, 'TP3 PA1')
x4 = PA1[0] + 1.6
d.add(elm.Line().at(PA1).to((x4, PA1[1])))
PA = celula(x4, PA1[1], 'PA', 'U1', (5, 6, 7), 'PA1', 'HP2_A', 'HP2_B', 'HP2_FB', 'PA', 'C21', 'C22', 'R21', 'R22', 'RA2', 'RB21',
            rb_txt='RB21 a RB24\n10 k+1 k+1 k+330', rb_refs=['RB21', 'RB22', 'RB23', 'RB24'])
assert pr['RB21.1'] == 'PA' and pr['RB24.2'] == 'HP2_FB' and pr['RB21.2'] == pr['RB22.1'] and pr['RB22.2'] == pr['RB23.1'] and pr['RB23.2'] == pr['RB24.1']
no(PA, 'TP4 PA')

# ------------------------------------------------------------------ linha 2
Y2 = -13.5
d.add(elm.Label().at((-1.0, Y2 + 4.6)).label('3  Passa-baixas 993 Hz (U2)', halign='left', fontsize=12, color='#e65100'))
d.add(elm.Label().at((-1.4, Y2)).label('PA', color='#00695c', fontsize=9))
d.add(elm.Line().at((-1.0, Y2)).to((0, Y2)))
PB1 = celula(0, Y2, 'PB', 'U2', (3, 2, 1), 'PA', 'LP1_A', 'LP1_B', 'LP1_FB', 'PB1', 'R31', 'R32', 'C31', 'C32', 'RA3', 'RB3')
no(PB1, 'TP5 PB1')
x5 = PB1[0] + 1.6
d.add(elm.Line().at(PB1).to((x5, PB1[1])))
PB = celula(x5, PB1[1], 'PB', 'U2', (5, 6, 7), 'PB1', 'LP2_A', 'LP2_B', 'LP2_FB', 'PB', 'R41', 'R42', 'C41', 'C42', 'RA4', 'RB41',
            rb_txt='RB41 a RB44\n10 k+1 k+1 k+330', rb_refs=['RB41', 'RB42', 'RB43', 'RB44'])
assert pr['RB41.1'] == 'PB' and pr['RB44.2'] == 'LP2_FB' and pr['RB41.2'] == pr['RB42.1'] and pr['RB42.2'] == pr['RB43.1'] and pr['RB43.2'] == pr['RB44.1']
no(PB, 'TP6 PB')

x6 = PB[0] + 1.4
d.add(elm.Label().at((x6, Y2 + 4.6)).label('4  Condicionamento', halign='left', fontsize=12, color='#4e342e'))
d.add(elm.Line().at(PB).to((x6, PB[1])))
d.add(elm.Capacitor2(polar=True).at((x6 + 2.6, PB[1])).left().length(2.6).label('COUT1\n10 µ (+ à direita)', loc='bot')); chk('COUT1', 'PB', 'COUT_RS')
assert pr['COUT1.1'] == 'COUT_RS'      # furo de baixo, marcado + no guia, fica do lado do RS1
d.add(elm.Resistor().at((x6 + 2.6, PB[1])).right().length(2.6).label(rot('RS1'))); chk('RS1', 'COUT_RS', 'AIN0')
AIN = (x6 + 5.2, PB[1]); no(AIN, 'TP7 AIN0')
d.add(elm.Diode().at(AIN).up().length(2.6).label('D1', loc='bot')); assert pr['D1.2'] == 'AIN0' and pr['D1.1'] == '+3V3'; usados['D1'] = True
d.add(elm.Vdd().label('+3V3'))
d.add(elm.Diode().at((AIN[0], AIN[1] - 2.6)).up().length(2.6).label('D2', loc='bot')); assert pr['D2.1'] == 'AIN0' and pr['D2.2'] == 'GND'; usados['D2'] = True
d.add(elm.Ground().at((AIN[0], AIN[1] - 2.6)))
d.add(elm.Line().at(AIN).to((AIN[0] + 2.2, AIN[1]))); no((AIN[0] + 2.2, AIN[1]))
d.add(elm.Resistor().at((AIN[0] + 2.2, AIN[1])).down().length(2.6).label(rot('RPOL1'))); chk('RPOL1', 'AIN0', 'VREF')
V = (AIN[0] + 2.2, AIN[1] - 2.6); no(V, 'TP8 VREF', 'right')
d.add(elm.Line().at((AIN[0] + 2.2, AIN[1])).to((AIN[0] + 5.2, AIN[1])))
d.add(elm.Label().at((AIN[0] + 5.3, AIN[1])).label('IO4 do ESP32-C3\n(J4 pino 4, pelo JP4)', halign='left', fontsize=9, color='#b71c1c'))
assert pr['J4.4'] == 'AIN0'
# divisor do VREF
d.add(elm.Line().at(V).to((V[0], V[1] - 0.8)))
xv = V[0]
d.add(elm.Line().at((xv, V[1] - 0.8)).to((xv + 3.0, V[1] - 0.8))); no((xv + 3.0, V[1] - 0.8))
d.add(elm.Resistor().at((xv + 3.0, V[1] - 0.8)).up().length(2.2).label(rot('R1'), loc='bot')); chk('R1', '+3V3', 'VREF')
d.add(elm.Vdd().label('+3V3'))
d.add(elm.Resistor().at((xv + 3.0, V[1] - 0.8)).down().length(2.2).label(rot('R2'), loc='bot')); chk('R2', 'VREF', 'GND')
d.add(elm.Ground())
d.add(elm.Capacitor().at((xv, V[1] - 0.8)).down().length(2.2).label(rot('CREF1'), loc='bot')); chk('CREF1', 'VREF', 'GND')
d.add(elm.Ground())

d.add(elm.Label().at((-1.0, Y2 - 8.0)).label(
    'Alimentação: J2 = +12 V, GND, −12 V. Pino 8 de U1, U2 e U3 em +12 V; pino 4 em −12 V. '
    'Desacoplamento de 100 nF ao GND: CD1, CD3, CD5 (+12 V) e CD2, CD4, CD6 (−12 V).\n'
    'ESP32-C3 (J4, J5): 3V3 alimenta RBIAS1, R1, D1 e o VDD do J3; GND comum; IO4 recebe AIN0. '
    'Trilhas sem uso no estado atual: IO6 a SDA, IO7 a SCL, IO4 a ALRT (J3 vazio); VREF chega ao A1 do J3.',
    halign='left', fontsize=9))
for c in ('CD1', 'CD3', 'CD5'):
    chk(c, '+12V', 'GND')
for c in ('CD2', 'CD4', 'CD6'):
    chk(c, '-12V', 'GND')

# toda peça com valor no guia foi desenhada ou citada?
faltam = sorted(r for r in VAL if r[0] in 'RCD' and r not in usados)
print('peças conferidas contra a netlist:', len(usados), '| não desenhadas:', faltam)
d.save('esquematico.pdf')
d.save('esquematico.png', dpi=110)
