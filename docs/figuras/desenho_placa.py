"""Desenho 2D da placa do estetoscópio (face simples), vista pelo lado dos componentes.

Posições e nomes copiados do mapa do "Guia de soldagem: placa do estetoscópio (face simples)"
(Bruno, 1/12/2026). Unidade: 1 = 10 pixels do mapa do guia. Gera desenho_placa.pdf e .png.
Uso: python3 desenho_placa.py
"""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, Circle, FancyBboxPatch

fig, ax = plt.subplots(figsize=(16.5, 10.4))
ax.set_xlim(0, 165); ax.set_ylim(111, -4); ax.set_aspect("equal"); ax.axis("off")
PAD = "#b3261e"; JP = "#c2185b"

def Y(y):
    """Abre espaço entre os CIs e as fileiras de baixo, e entre as duas faixas da placa."""
    return y if y < 32 else (y + 3 if y < 51 else y + 6)

def T(x, y, s, **k):
    return ax.text(x, Y(y), s, **k)

def R(x, y, w, h, **k):
    ax.add_patch(Rectangle((x, Y(y)), w, Y(y + h) - Y(y), **k))

def C(x, y, r, **k):
    ax.add_patch(Circle((x, Y(y)), r, **k))

def block(x, y, w, h, color, title, top=False):
    R(x, y, w, h, fc=color, ec="#555", lw=1.2, alpha=0.35, zorder=0)
    if top:
        T(x + 0.8, y + 0.7, title, fontsize=11, fontweight="bold", va="top", zorder=5)
    else:
        ax.text(x + 0.8, Y(y + h) - 0.6, title, fontsize=11, fontweight="bold", va="bottom", zorder=5)

def pad(x, y, square=False):
    if square:
        R(x - 0.85, y - 0.85, 1.7, 1.7, fc=PAD, ec="k", lw=0.4, zorder=3)
    else:
        C(x, y, 0.85, fc=PAD, ec="k", lw=0.4, zorder=3)
    C(x, y, 0.33, fc="white", ec="none", zorder=4)

def two(x, y1, y2, ref, val, valside="top", sq=None, mark=None):
    """Peça de dois terminais na vertical: furos em (x, y1) e (x, y2)."""
    R(x - 1.35, y1 + 1.1, 2.7, (y2 - y1) - 2.2, fc="white", ec="k", lw=0.7, zorder=2)
    pad(x, y1, sq == 1); pad(x, y2, sq == 2)
    T(x, (y1 + y2) / 2, ref, fontsize=6.3 if (y2 - y1) > 6 or len(ref) < 5 else 4.6, rotation=90, ha="center", va="center", zorder=5)
    yv = y1 - 1.5 if valside == "top" else y2 + 1.6
    T(x, yv, val, fontsize=6.3, ha="center", va="bottom" if valside == "top" else "top", color="#1a237e")
    if mark:
        T(x - 1.7, y2 if sq == 2 else y1, mark, fontsize=6.5, ha="right", va="center", fontweight="bold")

def ic(x0, ref, nets):
    """LM358 deitado: pinos 1 a 4 embaixo (esquerda para direita), 8 a 5 em cima."""
    xs = [x0, x0 + 2.55, x0 + 5.1, x0 + 7.65]
    R(x0 - 1.4, 23.3, 10.45, 5.4, fc="#e0e0e0", ec="k", lw=0.9, zorder=2)
    C(x0 - 0.4, 27.6, 0.45, fc="k", zorder=3)
    T(x0 + 3.8, 26.0, f"{ref}  LM358", fontsize=7.5, ha="center", va="center", fontweight="bold")
    for i, x in enumerate(xs):
        pad(x, 29.8, i == 0)
        T(x, 31.0, f"{i + 1} {nets[i]}", fontsize=5.4, rotation=90, ha="center", va="top")
        n = 8 - i
        pad(x, 22.2)
        T(x, 21.0, f"{n} {nets[n - 1]}", fontsize=5.6, rotation=90, ha="center", va="bottom")

def tp(x, y, name, side="bottom"):
    pad(x, y)
    C(x, y, 1.35, fc="none", ec="#00695c", lw=1.1, zorder=3)
    T(x, y + 2.0 if side == "bottom" else y - 2.0, name, fontsize=6.6, ha="center",
            va="top" if side == "bottom" else "bottom", color="#00695c", fontweight="bold")

def jp(p, q, name, dx=0, dy=0):
    ax.plot([p[0], q[0]], [Y(p[1]), Y(q[1])], color=JP, lw=1.6, alpha=0.75, zorder=1, solid_capstyle="round")
    ax.text((p[0] + q[0]) / 2 + dx, (Y(p[1]) + Y(q[1])) / 2 + dy, name, fontsize=6.6, color=JP,
            fontweight="bold", ha="center", va="center",
            bbox=dict(fc="white", ec="none", pad=0.4, alpha=0.85), zorder=6)

# ---------------------------------------------------------------- contorno e blocos
ax.add_patch(Rectangle((0, 0), 165, 107, fc="#fffdf5", ec="k", lw=1.5, zorder=-1))
block(1, 1, 50, 50.5, "#90caf9", "1  Amplificação (U3)")
block(51.5, 1, 51, 50.5, "#a5d6a7", "2  Passa-altas 19,4 Hz (U1)")
block(103, 1, 61, 50.5, "#ffcc80", "3  Passa-baixas 993 Hz (U2)")
block(1, 53, 26, 27, "#ce93d8", "Alimentação ±12 V", top=True)
block(29, 65, 35, 35, "#80cbc4", "ESP32-C3 (USB-C para baixo)", top=True)
block(88, 84, 36, 15.5, "#f48fb1", "ADS (J3): não usado")
block(112, 53, 52, 30, "#bcaaa4", "4  Condicionamento", top=True)

# ---------------------------------------------------------------- bloco 1: amplificação
two(17, 9.5, 14.6, "CD5", "100nF")
R(27.2, 9.6, 9.6, 4.8, fc="white", ec="k", lw=0.7, zorder=2)
for x in (29.5, 32, 34.5):
    pad(x, 12)
T(32, 8.4, "RV1: fio nos 3 furos", fontsize=6.3, ha="center", va="bottom", color="#1a237e")
two(41.3, 7, 17, "R4", "10k (opcional)")
ic(20.2, "U3", ["PRE", "IN-A", "IN+A", "-12V", "IN+B", "IN-B", "AMP", "+12V"])
tp(40, 26, "TP2 AMP")
R(2.6, 33.2, 4.8, 9.6, fc="white", ec="k", lw=0.7, zorder=2)
pad(5, 35.4); pad(5, 40.6, True)
T(5, 32.6, "J1 microfone", fontsize=6.6, ha="center", va="bottom", fontweight="bold")
T(2.2, 35.4, "2 GND", fontsize=5.8, ha="right", va="center", rotation=90)
T(2.2, 40.6, "1 MIC+", fontsize=5.8, ha="right", va="center", rotation=90)
tp(11, 30, "TP1 MIC", "top")
two(12.3, 35, 45, "RBIAS1", "2,2k", "bottom")
two(17.8, 37.4, 42.6, "C1", "1µF", "bottom")
two(23.3, 35, 45, "R3", "100k", "bottom")
two(27.9, 35, 45, "RF1", "100k", "bottom")
two(32.5, 37.4, 42.6, "CF1", "470pF", "bottom")
two(37.1, 35, 45, "RG1", "5,1k", "bottom")
two(42.6, 37.4, 42.6, "CG1", "fio", "bottom")
two(48.1, 37.4, 42.6, "CD6", "100nF", "bottom")

# ---------------------------------------------------------------- bloco 2: passa-altas
two(56.3, 9.5, 14.6, "CD1", "100nF")
two(61.2, 9.5, 14.6, "C21", "100nF")
two(66.4, 9.5, 14.6, "C22", "100nF")
for x, r, v in [(71.3, "R21", "82k"), (75.9, "R22", "82k"), (80.5, "RA2", "10k"), (85.1, "RB21", "10k"),
                (89.7, "RB22", "1k"), (94.3, "RB23", "1k"), (98.9, "RB24", "330")]:
    two(x, 7, 17, r, v)
ic(72.2, "U1", ["PA1", "IN-A", "IN+A", "-12V", "IN+B", "IN-B", "PA", "+12V"])
tp(90, 27.5, "TP3 PA1"); tp(98, 27.5, "TP4 PA")
two(56.6, 37.4, 42.6, "C11", "100nF", "bottom")
two(61.8, 37.4, 42.6, "C12", "100nF", "bottom")
for x, r, v in [(66.7, "R11", "82k"), (71.3, "R12", "82k"), (75.9, "RA1", "10k"), (80.5, "RB1", "1,5k")]:
    two(x, 35, 45, r, v, "bottom")
two(85.1, 37.4, 42.6, "CD2", "100nF", "bottom")

# ---------------------------------------------------------------- bloco 3: passa-baixas
two(108.3, 9.5, 14.6, "CD3", "100nF")
two(112.9, 7, 17, "R41", "1,6k"); two(117.5, 7, 17, "R42", "1,6k")
two(122.4, 9.5, 14.6, "C41", "100nF"); two(127.6, 9.5, 14.6, "C42", "100nF")
for x, r, v in [(132.5, "RA4", "10k"), (137.1, "RB41", "10k"), (141.7, "RB42", "1k"),
                (146.3, "RB43", "1k"), (150.9, "RB44", "330")]:
    two(x, 7, 17, r, v)
ic(124.2, "U2", ["PB1", "IN-A", "IN+A", "-12V", "IN+B", "IN-B", "PB", "+12V"])
tp(142, 27.5, "TP5 PB1"); tp(150, 27.5, "TP6 PB")
two(108.3, 35, 45, "R31", "1,6k", "bottom"); two(112.9, 35, 45, "R32", "1,6k", "bottom")
two(117.8, 37.4, 42.6, "C31", "100nF", "bottom"); two(123, 37.4, 42.6, "C32", "100nF", "bottom")
two(127.9, 35, 45, "RA3", "10k", "bottom"); two(132.5, 35, 45, "RB3", "1,5k", "bottom")
two(137.1, 37.4, 42.6, "CD4", "100nF", "bottom")

# ---------------------------------------------------------------- alimentação
R(3.4, 59.5, 5.2, 15, fc="white", ec="k", lw=0.7, zorder=2)
for y, n, sq in [(62, "3  -12V", False), (67, "2  GND", False), (72, "1  +12V", True)]:
    pad(6, y, sq)
    T(9.6, y, n, fontsize=6.8, va="center")
T(6, 77, "J2", fontsize=7.5, ha="center", va="top", fontweight="bold")
tp(19, 60.5, "TP9 GND")

# ---------------------------------------------------------------- ESP32-C3
for i, n in enumerate(["IO0", "IO1", "IO2", "IO3", "IO4", "3V3", "GND", "5V"]):
    y = 72.2 + 2.55 * i
    pad(40, y, i == 7)
    T(38.2, y, f"{8 - i}  {n}", fontsize=6.6, ha="right", va="center",
            fontweight="bold" if n == "IO4" else "normal")
for i, n in enumerate(["IO21", "IO20", "IO10", "IO9", "IO8", "IO7", "IO6", "IO5"]):
    y = 72.2 + 2.55 * i
    pad(55.3, y, i == 7)
    T(57.1, y, f"{n}  {8 - i}", fontsize=6.6, ha="left", va="center")
T(40, 92.6, "J4", fontsize=7.5, ha="center", va="top", fontweight="bold")
T(55.3, 92.6, "J5", fontsize=7.5, ha="center", va="top", fontweight="bold")
T(46.5, 96.3, "furo quadrado = pino 1 (5V no J4, IO5 no J5)", fontsize=5.8, ha="center", va="center")

# ---------------------------------------------------------------- ADS (J3)
for i, n in enumerate(["VDD", "GND", "SCL", "SDA", "ADDR", "ALRT", "A0", "A1", "A2", "A3"]):
    x = 95 + 2.55 * i
    pad(x, 91, i == 0)
    T(x, 89.4, f"{i + 1} {n}", fontsize=5.8, rotation=90, ha="center", va="bottom")
T(92.6, 91, "J3", fontsize=7.5, ha="right", va="center", fontweight="bold")

# ---------------------------------------------------------------- condicionamento
two(120.6, 64.4, 69.6, "CREF1", "1µF", "bottom")
two(125.5, 62, 72, "R2", "10k", "bottom"); two(130.1, 62, 72, "R1", "10k", "bottom")
two(134.7, 62, 72, "RPOL1", "47k", "bottom")
two(139.3, 63.2, 70.8, "D2", "1N4148", "bottom", sq=2, mark="K")
two(143.9, 63.2, 70.8, "D1", "1N4148", "bottom", sq=2, mark="K")
two(148.5, 62, 72, "RS1", "1k", "bottom")
C(157, 67, 2.7, fc="white", ec="k", lw=0.7, zorder=2)
pad(157, 65.6, True); pad(157, 68.4)
T(157, 63.6, "COUT1", fontsize=6.3, ha="center", va="bottom")
T(157, 70.4, "10µF, + embaixo", fontsize=6.3, ha="center", va="top", color="#1a237e")
tp(128, 78.5, "TP8 VREF"); tp(142, 78.5, "TP7 AIN0")
tp(152, 95, "TP10 GND")

# ---------------------------------------------------------------- jumpers (tabela do guia)
jp((108.3, 14.6), (72.2, 22.2), "JP1", dy=-1.2)
jp((56.3, 14.6), (20.2, 22.2), "JP2", dy=-1.2)
jp((20.2, 22.2), (6, 72), "JP3", dx=2.6, dy=8)
jp((56.6, 42.6), (40, 26), "JP5", dx=2.4)
jp((71.3, 45), (61.8, 37.4), "JP6", dx=-2.3, dy=0.3)
jp((85.1, 17), (98, 27.5), "JP7", dx=2.4)
jp((80.5, 17), (98.9, 7), "JP8", dx=2.3, dy=-0.2)
jp((112.9, 35), (123, 42.6), "JP9", dx=-2.6, dy=1.3)
jp((123, 42.6), (129.3, 29.8), "JP10", dx=3.4, dy=1.5)
jp((132.5, 35), (126.75, 29.8), "JP11", dx=4.6, dy=-0.4)
jp((20.2, 29.8), (27.85, 22.2), "JP12", dx=7.2)
# JP4 no estado atual: do RPOL1 direto ao IO4 do ESP (o guia levava ao A0 do J3)
ax.plot([134.7, 100, 62, 40], [Y(72), Y(76.5), Y(61), Y(82.4)], color="#2e7d32", lw=2.0, zorder=1, alpha=0.85)
T(86, 67, "JP4 atual: sinal AIN0 direto ao IO4 do ESP", fontsize=7, color="#2e7d32",
        fontweight="bold", ha="center", bbox=dict(fc="white", ec="none", pad=0.5, alpha=0.9), zorder=6)
ax.plot([134.7, 110.3], [Y(72), Y(91)], color=JP, lw=1.2, ls=":", zorder=1)
T(103, 81, "JP4 do guia (até A0): removido", fontsize=6, color=JP, ha="center",
        bbox=dict(fc="white", ec="none", pad=0.3, alpha=0.9), zorder=6)

ax.text(82, -2, "ESTETOSCÓPIO DIGITAL: Grupo 2, EEE025 UFMG, placa de face simples, vista pelo lado dos componentes",
        fontsize=8.5, ha="center", va="center", fontweight="bold")
ax.text(82, 109, "Furo quadrado = pino 1.  Círculo verde = ponto de teste (TP).  Linha rosa = jumper pelo lado do cobre.  "
        "Azul = valor da peça.", fontsize=7.5, ha="center", va="center")

fig.savefig("desenho_placa.pdf", bbox_inches="tight", pad_inches=0.05)
fig.savefig("desenho_placa.png", dpi=200, bbox_inches="tight", pad_inches=0.05)
