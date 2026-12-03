"""Figura das três simulações do ngspice (resposta em frequência). Lê curvas_filtros.npz e
resultados_filtros.json (gerados por simula_filtros.py) e grava simulacoes.png e simulacoes.pdf."""
import json
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import FixedLocator, FuncFormatter

plt.rcParams.update({'font.size': 9, 'axes.titlesize': 9, 'axes.labelsize': 9, 'xtick.labelsize': 7, 'ytick.labelsize': 7, 'legend.fontsize': 8,
                     'axes.spines.top': False, 'axes.spines.right': False, 'xtick.direction': 'out', 'ytick.direction': 'out',
                     'axes.titleweight': 'regular', 'axes.titlelocation': 'left', 'savefig.dpi': 400, 'pdf.fonttype': 42})
c = np.load('curvas_filtros.npz'); r = json.load(open('resultados_filtros.json'))
COR = '#1a5fb4'; CINZA = '#6b6b6b'
fig, axs = plt.subplots(1, 3, figsize=(7.2, 2.4), sharey=True, gridspec_kw={'wspace': 0.08})
def fmt(v):
    return f'{v:.1f}'.replace('.', ',') if v < 100 else f'{v:.0f}'
casos = [('passa_altas', 'Passa-altas (U1)\ncorta abaixo de ' + fmt(r['passa_altas']['corte_-3dB_Hz'][0]) + ' Hz', 'a'),
         ('passa_baixas', 'Passa-baixas (U2)\ncorta acima de ' + fmt(r['passa_baixas']['corte_-3dB_Hz'][0]) + ' Hz', 'b'),
         ('cadeia', 'Tudo menos o ESP\npassa de ' + fmt(r['cadeia']['corte_-3dB_Hz'][0]) + ' a ' + fmt(r['cadeia']['corte_-3dB_Hz'][1]) + ' Hz', 'c')]
for ax, (k, tit, letra) in zip(axs, casos):
    f, db = c[k + '_f'], c[k + '_db']
    ax.axhline(-3, color=CINZA, lw=0.6, ls=(0, (4, 3)), zorder=1)
    ax.plot(f, db, color=COR, lw=1.6, zorder=3)
    for fc in r[k]['corte_-3dB_Hz']:
        ax.plot([fc], [-3], 'o', ms=4.5, mfc='white', mec=COR, mew=1.2, zorder=4)
    ax.set_xscale('log'); ax.set_xlim(1, 20000); ax.set_ylim(-62, 6)
    ax.xaxis.set_major_locator(FixedLocator([1, 10, 100, 1000, 10000]))
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: {1: '1', 10: '10', 100: '100', 1000: '1 k', 10000: '10 k'}.get(v, '')))
    ax.set_title(tit, pad=6)
    ax.text(-0.04, 1.06, letra, transform=ax.transAxes, fontsize=10, fontweight='bold', ha='right', va='bottom')
    ax.set_xlabel('Frequência (Hz)')
    g = r[k]['ganho_na_banda_200Hz']
    ax.text(0.5, 0.42, f'0 dB = {g:.3g}'.replace('.', ',') + ' vezes', transform=ax.transAxes, fontsize=8, color=CINZA, ha='center', va='center')
axs[0].set_ylabel('Ganho relativo à banda de passagem (dB)')
axs[0].text(1.25, -3 - 1.5, '−3 dB', fontsize=8, color=CINZA, va='top', ha='left')
fig.savefig('simulacoes.png', bbox_inches='tight'); fig.savefig('simulacoes.pdf', bbox_inches='tight')
from PIL import Image
im = Image.open('simulacoes.png'); print('figura salva:', im.size, 'largura em pol.:', round(im.size[0] / 400, 2))
