"""Extrai a lista de ligações (netlist) da imagem do cobre da placa.

Entrada: imagem do layout de cobre (preto = cobre, branco = isolação) e o mapa do guia de
soldagem (posição e nome de cada ilha). Saída: netlist.json = rede -> lista de pinos.
Método: componentes conexos do cobre; cada ilha recebe o rótulo do cobre em volta do furo;
depois entram os 12 jumpers da tabela do guia.
"""
from PIL import Image
import numpy as np, json
from scipy import ndimage as ndi

P = np.array(json.load(open('guide_pads.json')))
A = np.load('A.npy')
S = 4
cu = Image.open('cu_board.png').convert('L')
big = np.array(cu.resize((cu.size[0] * S, cu.size[1] * S), Image.BICUBIC)).astype(int)
copper = big < 110
lab, n = ndi.label(copper)
sizes = ndi.sum(copper, lab, range(1, n + 1))

def pad_label(gx, gy):
    x, y = A[:, :2] @ np.array([gx, gy]) + A[:, 2]
    X, Y = int(round(x * S)), int(round(y * S))
    votes = {}
    for r in (9, 11, 13):
        for t in np.linspace(0, 2 * np.pi, 36, endpoint=False):
            xx, yy = int(X + r * np.cos(t)), int(Y + r * np.sin(t))
            if 0 <= yy < lab.shape[0] and 0 <= xx < lab.shape[1] and lab[yy, xx]:
                votes[lab[yy, xx]] = votes.get(lab[yy, xx], 0) + 1
    if not votes:
        return 0
    return max(votes, key=votes.get)

def near(x, y, tol=9):
    d = np.hypot(P[:, 0] - x, P[:, 1] - y)
    i = d.argmin()
    assert d[i] < tol, (x, y, d[i])
    return P[i]

pins = {}
H = np.array(json.load(open('cu_holes.json')), float)
semfuro = []
def add(ref, pin, x, y):
    # posição nominal do guia; confere se existe furo no cobre a menos de 2,5 px
    cx, cy = A[:, :2] @ np.array([x, y]) + A[:, 2]
    d = np.hypot(H[:, 0] - cx, H[:, 1] - cy)
    if d.min() < 2.5:
        hx, hy = H[d.argmin()]
        x, y = np.linalg.solve(A[:, :2], np.array([hx, hy]) - A[:, 2])
    else:
        semfuro.append((f'{ref}.{pin}', round(float(d.min()), 1)))
    pins[f'{ref}.{pin}'] = (x, y)

def two(ref, x, ytop, ybot):
    add(ref, 2, x, ytop); add(ref, 1, x, ybot)      # regra do guia: pino 1 = furo de baixo

for ref, x in [('CD5', 170), ('CD1', 563), ('C21', 612), ('C22', 664), ('CD3', 1083), ('C41', 1224), ('C42', 1276)]:
    two(ref, x, 95, 145)
for ref, x in [('R4', 413), ('R21', 713), ('R22', 759), ('RA2', 805), ('RB21', 851), ('RB22', 897), ('RB23', 943),
               ('RB24', 989), ('R41', 1129), ('R42', 1175), ('RA4', 1325), ('RB41', 1371), ('RB42', 1417),
               ('RB43', 1463), ('RB44', 1509)]:
    two(ref, x, 69.2, 170.8)
for ref, x in [('RBIAS1', 123), ('R3', 233), ('RF1', 279), ('RG1', 371), ('R11', 667), ('R12', 713), ('RA1', 759),
               ('RB1', 805), ('R31', 1083), ('R32', 1129), ('RA3', 1280), ('RB3', 1325)]:
    two(ref, x, 349.2, 450.8)
for ref, x in [('CF1', 325), ('CD6', 481), ('C11', 566), ('C12', 618), ('CD2', 851), ('C31', 1178), ('C32', 1230), ('CD4', 1371)]:
    two(ref, x, 375, 425)
for ref, x in [('C1', 178), ('CG1', 426)]:
    two(ref, x, 390, 410)
for i, x in enumerate((294.7, 320, 345.3)):
    add('RV1', i + 1, x, 120)
for ref, x0 in [('U3', 201.8), ('U1', 721.8), ('U2', 1241.9)]:
    for i in range(4):
        add(ref, i + 1, x0 + 25.4 * i, 298.1); add(ref, 8 - i, x0 + 25.4 * i, 222)
add('J1', 2, 50, 354.5); add('J1', 1, 50, 405.4)
for tp, x, y in [('TP1', 110, 310), ('TP2', 400, 260), ('TP3', 900, 260), ('TP4', 980, 260), ('TP5', 1420, 260),
                 ('TP6', 1500, 260), ('TP9', 160, 591.7), ('TP8', 1280, 790), ('TP7', 1420, 790), ('TP10', 1520, 950)]:
    add(tp, 1, x, y)
add('J2', 3, 60, 619.2); add('J2', 2, 60, 670); add('J2', 1, 60, 720.7)
for i in range(8):
    add('J4', 8 - i, 400, 772 + 25.4 * i); add('J5', 8 - i, 552.4, 772.2 + 25.4 * i)
for i in range(10):
    add('J3', i + 1, 950 + 25.4 * i, 890)
two('CREF1', 1206, 645, 695)
for ref, x in [('R2', 1255), ('R1', 1301), ('RPOL1', 1347), ('RS1', 1485)]:
    two(ref, x, 619.2, 720.8)
for ref, x in [('D2', 1393), ('D1', 1439)]:
    add(ref, 2, x, 631.8); add(ref, 1, x, 708.2)     # pino 1 = K (furo quadrado, embaixo)
add('COUT1', 2, 1540, 660); add('COUT1', 1, 1540, 680)   # pino 1 = furo de baixo, marcado + no guia

used = {tuple(v) for v in pins.values()}
print('ilhas nomeadas', len(pins), '| sem furo detectado no cobre:', semfuro)
lbl = {k: pad_label(*v) for k, v in pins.items()}
gnd = int(np.argmax(sizes)) + 1
print('rótulo do plano (maior cobre):', gnd, 'ilhas sem cobre detectado:', [k for k, v in lbl.items() if v == 0])

# união: cobre + jumpers do guia
parent = {}
def find(a):
    parent.setdefault(a, a)
    while parent[a] != a:
        parent[a] = parent[parent[a]]; a = parent[a]
    return a
def union(a, b):
    parent[find(a)] = find(b)
for k, v in lbl.items():
    union(k, ('cu', v) if v else ('solta', k))
JP = {'JP1': ('CD3.1', 'U1.8'), 'JP2': ('CD1.1', 'U3.8'), 'JP3': ('U3.8', 'J2.1'), 'JP4': ('RPOL1.1', 'J3.7'),
      'JP5': ('C11.1', 'TP2.1'), 'JP6': ('R12.1', 'C12.2'), 'JP7': ('RB21.1', 'TP4.1'), 'JP8': ('RA2.1', 'RB24.2'),
      'JP9': ('R32.2', 'C32.1'), 'JP10': ('C32.1', 'U2.3'), 'JP11': ('RB3.2', 'U2.2'), 'JP12': ('U3.1', 'U3.5')}
import sys
semjp = '--sem-jumpers' in sys.argv
if not semjp:
    for a, b in JP.values():
        union(a, b)
nets = {}
for k in pins:
    nets.setdefault(find(k), []).append(k)
out = sorted(nets.values(), key=lambda v: (-len(v), v))
json.dump({'nets': out, 'gnd_label': gnd, 'labels': {k: int(v) for k, v in lbl.items()}}, open('netlist_bruto.json', 'w'), indent=1)
json.dump({k: [round(float(v[0]), 1), round(float(v[1]), 1)] for k, v in pins.items()}, open('ilhas_posicao_no_guia.json', 'w'), indent=0)
for v in out:
    print(len(v), ' '.join(sorted(v)))
