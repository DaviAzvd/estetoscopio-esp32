"""Gera estetoscopio.kicad_sch (formato do KiCad 7) e estetoscopio.cir (SPICE) a partir da netlist.

O esquemático usa o estilo "por rótulos": cada pino recebe um pedaço de fio e um rótulo com o nome
da rede; pinos com o mesmo rótulo estão ligados. Os símbolos ficam embutidos no próprio arquivo.
Os 12 jumpers do guia não aparecem como peças: cada um é simplesmente a mesma rede.
"""
import json, os, uuid
from netlist import carrega, VAL, pino_rede

AQUI = os.path.dirname(os.path.abspath(__file__))
nets = carrega('atual'); pr = pino_rede(nets)
RAIZ = str(uuid.uuid5(uuid.NAMESPACE_DNS, 'estetoscopio-esp32.raiz'))
_n = [0]
def uid():
    _n[0] += 1
    return str(uuid.uuid5(uuid.NAMESPACE_DNS, f'estetoscopio-esp32.{_n[0]}'))

F = '(effects (font (size 1.27 1.27)))'
FH = '(effects (font (size 1.27 1.27)) hide)'
def pin(tipo, x, y, ang, nome, num, comp=2.54):
    return (f'(pin {tipo} line (at {x} {y} {ang}) (length {comp}) (name "{nome}" {F}) (number "{num}" {F}))')
def props(ref, val):
    return (f'(property "Reference" "{ref}" (at 2.54 1.27 0) {F}) (property "Value" "{val}" (at 2.54 -1.27 0) {F}) '
            f'(property "Footprint" "" (at 0 0 0) {FH}) (property "Datasheet" "" (at 0 0 0) {FH})')
ST = '(stroke (width 0.254) (type default))'
def lib2(nome, ref, desenho, n1='~', n2='~'):
    return (f'(symbol "est:{nome}" (pin_numbers hide) (pin_names (offset 0.254) hide) (in_bom yes) (on_board yes) {props(ref, nome)} '
            f'(symbol "{nome}_0_1" {desenho}) (symbol "{nome}_1_1" {pin("passive", 0, 5.08, 270, n1, 1)} {pin("passive", 0, -5.08, 90, n2, 2)}))')
LIB = {}
LIB['R'] = lib2('R', 'R', f'(rectangle (start -1.016 -2.54) (end 1.016 2.54) {ST} (fill (type none)))')
LIB['C'] = lib2('C', 'C', f'(polyline (pts (xy -2.032 0.635) (xy 2.032 0.635)) {ST} (fill (type none))) '
                          f'(polyline (pts (xy -2.032 -0.635) (xy 2.032 -0.635)) {ST} (fill (type none))) '
                          f'(polyline (pts (xy 0 2.54) (xy 0 0.635)) {ST} (fill (type none))) (polyline (pts (xy 0 -2.54) (xy 0 -0.635)) {ST} (fill (type none)))')
LIB['CP'] = lib2('CP', 'C', f'(rectangle (start -2.032 0.381) (end 2.032 1.016) {ST} (fill (type none))) '
                            f'(rectangle (start -2.032 -1.016) (end 2.032 -0.381) {ST} (fill (type outline))) '
                            f'(polyline (pts (xy -2.54 2.032) (xy -1.524 2.032)) {ST} (fill (type none))) (polyline (pts (xy -2.032 2.54) (xy -2.032 1.524)) {ST} (fill (type none))) '
                            f'(polyline (pts (xy 0 2.54) (xy 0 1.016)) {ST} (fill (type none))) (polyline (pts (xy 0 -2.54) (xy 0 -1.016)) {ST} (fill (type none)))', '+', '-')
LIB['D'] = lib2('D', 'D', f'(polyline (pts (xy -1.27 1.27) (xy 1.27 1.27)) {ST} (fill (type none))) '
                          f'(polyline (pts (xy -1.27 -1.27) (xy 1.27 -1.27) (xy 0 1.27) (xy -1.27 -1.27)) {ST} (fill (type none))) '
                          f'(polyline (pts (xy 0 2.54) (xy 0 1.27)) {ST} (fill (type none))) (polyline (pts (xy 0 -2.54) (xy 0 -1.27)) {ST} (fill (type none)))', 'K', 'A')
LIB['FIO'] = lib2('FIO', 'W', f'(polyline (pts (xy 0 2.54) (xy 0 -2.54)) {ST} (fill (type none)))')
LIB['FIO3'] = (f'(symbol "est:FIO3" (pin_names (offset 0.254) hide) (in_bom yes) (on_board yes) {props("RV", "FIO3")} '
               f'(symbol "FIO3_0_1" (polyline (pts (xy 0 2.54) (xy 0 -2.54)) {ST} (fill (type none))) (polyline (pts (xy 0 0) (xy 2.54 0)) {ST} (fill (type none)))) '
               f'(symbol "FIO3_1_1" {pin("passive", 0, 5.08, 270, "1", 1)} {pin("passive", 5.08, 0, 180, "2", 2)} {pin("passive", 0, -5.08, 90, "3", 3)}))')
LIB['TP'] = (f'(symbol "est:TP" (pin_numbers hide) (pin_names (offset 0.254) hide) (in_bom yes) (on_board yes) {props("TP", "TP")} '
             f'(symbol "TP_0_1" (circle (center 0 1.27) (radius 1.27) {ST} (fill (type none)))) '
             f'(symbol "TP_1_1" {pin("passive", 0, -2.54, 90, "1", 1)}))')
tri = f'(polyline (pts (xy -5.08 5.08) (xy 5.08 0) (xy -5.08 -5.08) (xy -5.08 5.08)) {ST} (fill (type background)))'
LIB['LM358'] = (f'(symbol "est:LM358" (pin_names (offset 0.127)) (in_bom yes) (on_board yes) {props("U", "LM358")} '
                f'(symbol "LM358_1_1" {tri} {pin("input", -7.62, 2.54, 0, "+", 3)} {pin("input", -7.62, -2.54, 0, "-", 2)} {pin("output", 7.62, 0, 180, "~", 1)}) '
                f'(symbol "LM358_2_1" {tri} {pin("input", -7.62, 2.54, 0, "+", 5)} {pin("input", -7.62, -2.54, 0, "-", 6)} {pin("output", 7.62, 0, 180, "~", 7)}) '
                f'(symbol "LM358_3_1" (rectangle (start -2.54 2.54) (end 2.54 -2.54) {ST} (fill (type none))) '
                f'{pin("passive", 0, 5.08, 270, "V+", 8)} {pin("passive", 0, -5.08, 90, "V-", 4)}))')
def conn(n, nomes):
    h = 2.54 * n
    ps = ' '.join(pin('passive', -7.62, h / 2 - 1.27 - 2.54 * i, 0, nomes[i], i + 1, 3.81) for i in range(n))
    return (f'(symbol "est:CON{n}" (pin_names (offset 0.508)) (in_bom yes) (on_board yes) {props("J", f"CON{n}")} '
            f'(symbol "CON{n}_0_1" (rectangle (start -3.81 {h / 2}) (end 8.89 {-h / 2}) {ST} (fill (type background)))) (symbol "CON{n}_1_1" {ps}))')
CONS = {'J1': ['MIC+', 'GND'], 'J2': ['+12V', 'GND', '-12V'],
        'J3': ['VDD', 'GND', 'SCL', 'SDA', 'ADDR', 'ALRT', 'A0', 'A1', 'A2', 'A3'],
        'J4': ['5V', 'GND', '3V3', 'IO4', 'IO3', 'IO2', 'IO1', 'IO0'], 'J5': ['IO5', 'IO6', 'IO7', 'IO8', 'IO9', 'IO10', 'IO20', 'IO21']}
# cada conector tem nomes de pino próprios: um símbolo por conector
for j, nomes in CONS.items():
    LIB[j] = conn(len(nomes), nomes).replace(f'CON{len(nomes)}', j)

# posição dos pinos de cada símbolo, em coordenadas do símbolo (x, y para cima) e direção para fora
PINOS = {'R': {1: (0, 5.08, 'N'), 2: (0, -5.08, 'S')}, 'FIO3': {1: (0, 5.08, 'N'), 2: (5.08, 0, 'E'), 3: (0, -5.08, 'S')},
         'TP': {1: (0, -2.54, 'S')},
         'LM358.1': {3: (-7.62, 2.54, 'W'), 2: (-7.62, -2.54, 'W'), 1: (7.62, 0, 'E')},
         'LM358.2': {5: (-7.62, 2.54, 'W'), 6: (-7.62, -2.54, 'W'), 7: (7.62, 0, 'E')},
         'LM358.3': {8: (0, 5.08, 'N'), 4: (0, -5.08, 'S')}}
for k in ('C', 'CP', 'D', 'FIO'):
    PINOS[k] = PINOS['R']
for j, nomes in CONS.items():
    n = len(nomes)
    PINOS[j] = {i + 1: (-7.62, 2.54 * n / 2 - 1.27 - 2.54 * i, 'W') for i in range(n)}

corpo, ligacoes = [], []          # ligacoes: (ref.pino, rede) lidas de volta para conferência
def rot(nome, x, y, ang=0, just='left bottom'):
    return f'(label "{nome}" (at {x:.2f} {y:.2f} {ang}) (effects (font (size 1.27 1.27)) (justify {just})) (uuid {uid()}))'
def fio(x1, y1, x2, y2):
    return f'(wire (pts (xy {x1:.2f} {y1:.2f}) (xy {x2:.2f} {y2:.2f})) (stroke (width 0) (type default)) (uuid {uid()}))'
def poe(sim, ref, val, X, Y, unit=1, pinset=None):
    pk = pinset or sim
    ps = PINOS[pk]
    corpo.append(f'(symbol (lib_id "est:{sim}") (at {X:.2f} {Y:.2f} 0) (unit {unit}) (in_bom yes) (on_board yes) (dnp no) (uuid {uid()}) '
                 f'(property "Reference" "{ref}" (at {X + 3.0:.2f} {Y - 1.0:.2f} 0) (effects (font (size 1.27 1.27)) (justify left))) '
                 f'(property "Value" "{val}" (at {X + 3.0:.2f} {Y + 1.4:.2f} 0) (effects (font (size 1.27 1.27)) (justify left))) '
                 f'(property "Footprint" "" (at {X:.2f} {Y:.2f} 0) {FH}) (property "Datasheet" "" (at {X:.2f} {Y:.2f} 0) {FH}) '
                 + ' '.join(f'(pin "{p}" (uuid {uid()}))' for p in ps) +
                 f' (instances (project "estetoscopio" (path "/{RAIZ}" (reference "{ref}") (unit {unit})))))')
    for p, (px, py, d) in ps.items():
        x, y = X + px, Y - py
        dx, dy = {'N': (0, -2.54), 'S': (0, 2.54), 'E': (2.54, 0), 'W': (-2.54, 0)}[d]
        rede = pr[f'{ref}.{p}']
        if rede.startswith('NC_'):
            corpo.append(f'(no_connect (at {x:.2f} {y:.2f}) (uuid {uid()}))')
            continue
        corpo.append(fio(x, y, x + dx, y + dy))
        if d == 'W':
            corpo.append(rot(rede, x + dx, y + dy, 0, 'right bottom'))
        else:
            corpo.append(rot(rede, x + dx, y + dy, 0, 'left bottom'))
        ligacoes.append((f'{ref}.{p}', rede))

def texto(s, x, y, tam=2.5):
    corpo.append(f'(text "{s}" (at {x} {y} 0) (effects (font (size {tam} {tam}) (thickness 0.4) bold) (justify left bottom)) (uuid {uid()}))')

def simbolo(ref):
    if ref[0] == 'R' and VAL[ref] != 'fio': return 'R'
    if ref == 'RV1': return 'FIO3'
    if ref == 'CG1': return 'FIO'
    if ref == 'COUT1': return 'CP'
    if ref[0] == 'C': return 'C'
    if ref[0] == 'D': return 'D'
    raise KeyError(ref)

def fileira(refs, x0, y, passo=17.78):
    for i, r in enumerate(refs):
        poe(simbolo(r), r, VAL[r], x0 + passo * i, y)

def ampop(u, unit, x, y):
    poe('LM358', u, 'LM358', x, y, unit, f'LM358.{unit}')

# ------------------------------------------------------------------ folha A3: 4 blocos
texto('1 Amplificacao (U3): ganho 20,6', 20, 22)
ampop('U3', 1, 40, 40); ampop('U3', 2, 80, 40); ampop('U3', 3, 115, 40)
fileira(['RBIAS1', 'C1', 'R3', 'RF1', 'CF1', 'RG1', 'CG1', 'RV1', 'R4', 'CD5', 'CD6'], 25, 70)
poe('J1', 'J1', VAL['J1'], 150, 38); poe('TP', 'TP1', 'MIC', 175, 36); poe('TP', 'TP2', 'AMP', 190, 36)

texto('2 Passa-altas 19,4 Hz (U1): Sallen-Key, Butterworth de 4a ordem', 20, 97)
ampop('U1', 1, 40, 115); ampop('U1', 2, 80, 115); ampop('U1', 3, 115, 115)
fileira(['C11', 'C12', 'R11', 'R12', 'RA1', 'RB1', 'CD1', 'CD2'], 25, 145)
fileira(['C21', 'C22', 'R21', 'R22', 'RA2', 'RB21', 'RB22', 'RB23', 'RB24'], 25, 170)
poe('TP', 'TP3', 'PA1', 150, 111); poe('TP', 'TP4', 'PA', 165, 111)

texto('3 Passa-baixas 993 Hz (U2): Sallen-Key, Butterworth de 4a ordem', 215, 22)
ampop('U2', 1, 235, 40); ampop('U2', 2, 275, 40); ampop('U2', 3, 310, 40)
fileira(['R31', 'R32', 'C31', 'C32', 'RA3', 'RB3', 'CD3', 'CD4'], 220, 70)
fileira(['R41', 'R42', 'C41', 'C42', 'RA4', 'RB41', 'RB42', 'RB43', 'RB44'], 220, 95)
poe('TP', 'TP5', 'PB1', 345, 36); poe('TP', 'TP6', 'PB', 360, 36)

texto('4 Condicionamento: acoplamento, polarizacao em 1,65 V e grampo', 215, 122)
fileira(['COUT1', 'RS1', 'RPOL1', 'D1', 'D2', 'R1', 'R2', 'CREF1'], 220, 145)
poe('TP', 'TP7', 'AIN0', 370, 141); poe('TP', 'TP8', 'VREF', 385, 141)

texto('5 Conectores: fonte, ESP32-C3 Super Mini e soquete do ADS (vazio)', 215, 177)
poe('J2', 'J2', VAL['J2'], 235, 200); poe('TP', 'TP9', 'GND', 262, 196); poe('TP', 'TP10', 'GND', 277, 196)
poe('J4', 'J4', VAL['J4'], 305, 205); poe('J5', 'J5', VAL['J5'], 345, 205); poe('J3', 'J3', VAL['J3'], 385, 207)

texto('Estado: conversor interno do ESP32-C3. O sinal AIN0 chega ao IO4 (J4 pino 4) pelo jumper JP4.', 20, 205, 1.8)
texto('Ligacoes extraidas da imagem do cobre e dos 12 jumpers do guia de soldagem; valores do guia.', 20, 211, 1.8)
texto('Pinos com o mesmo rotulo estao ligados. Jumpers JP1 a JP12 nao sao pecas: unem pontos da mesma rede.', 20, 217, 1.8)
texto('Pino 1 das pecas de dois terminais = furo de baixo no desenho do guia (D: catodo; COUT1: +).', 20, 223, 1.8)

usados = sorted({l.split('"')[1].split(':')[1] for l in corpo if l.startswith('(symbol (lib_id')})
sch = (f'(kicad_sch (version 20230121) (generator eeschema)\n  (uuid {RAIZ})\n  (paper "A3")\n'
       f'  (title_block (title "Estetoscopio digital: circuito analogico e ESP32-C3") (date "2026-12-03") (rev "conversor interno") '
       f'(company "Grupo 2, EEE025, UFMG"))\n  (lib_symbols\n    ' + '\n    '.join(LIB[k] for k in usados) + '\n  )\n  '
       + '\n  '.join(corpo) + '\n  (sheet_instances (path "/" (page "1")))\n)\n')
open(os.path.join(AQUI, 'estetoscopio.kicad_sch'), 'w', encoding='utf8').write(sch)
json.dump(ligacoes, open(os.path.join(AQUI, 'ligacoes_do_esquematico.json'), 'w'))

# ------------------------------------------------------------------ SPICE
L = ['* Estetoscopio digital: circuito analogico (gerado por gera_kicad.py a partir da netlist do cobre)',
     '* Uso: ngspice estetoscopio.cir   (analise AC de 1 Hz a 20 kHz; saida em v(ain0))',
     '.subckt LM358X inp inn out', 'Rin inp inn 10Meg', 'E1 x 0 inp inn 100k', 'Rp x y 1k', 'Cp y 0 15.9u', 'E2 out 0 y 0 1', '.ends',
     '* polo em 10 Hz com ganho de 100 dB: produto ganho-banda de 1 MHz']
def nd(n):
    return '0' if n == 'GND' else n.replace('+', 'P').replace('-', 'N')
refs = sorted({p.split('.')[0] for p in pr})
for r in refs:
    v = VAL.get(r)
    if r[0] == 'R' and v != 'fio':
        L.append(f'{r} {nd(pr[r + ".1"])} {nd(pr[r + ".2"])} {v}')
    elif r[0] == 'C' and v != 'fio':
        L.append(f'{r} {nd(pr[r + ".1"])} {nd(pr[r + ".2"])} {v}')
    elif r == 'CG1':
        L.append(f'RCG1 {nd(pr["CG1.1"])} {nd(pr["CG1.2"])} 1m')
    elif r == 'RV1':
        L.append(f'RRV1a {nd(pr["RV1.1"])} {nd(pr["RV1.3"])} 1m')
    elif r[0] == 'D':
        L.append(f'{r} {nd(pr[r + ".2"])} {nd(pr[r + ".1"])} D1N4148')
for u in ('U1', 'U2', 'U3'):
    L.append(f'X{u}A {nd(pr[u + ".3"])} {nd(pr[u + ".2"])} {nd(pr[u + ".1"])} LM358X')
    L.append(f'X{u}B {nd(pr[u + ".5"])} {nd(pr[u + ".6"])} {nd(pr[u + ".7"])} LM358X')
L += ['.model D1N4148 D(Is=2.52n Rs=0.568 N=1.752 Cjo=4p M=0.4 tt=20n)', 'V3V3 P3V3 0 DC 3.3', 'VP12 P12V 0 DC 12', 'VN12 N12V 0 DC -12',
      'VMIC MIC 0 DC 0 AC 1', '.ac dec 50 1 20k', '.control', 'run', 'print vdb(ain0)', '.endc', '.end']
open(os.path.join(AQUI, 'estetoscopio.cir'), 'w').write('\n'.join(L) + '\n')
print('símbolos', sum(1 for l in corpo if l.startswith('(symbol')), 'rótulos', sum(1 for l in corpo if l.startswith('(label')),
      'sem ligação', sum(1 for l in corpo if l.startswith('(no_connect')), 'bytes', len(sch))
