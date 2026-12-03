"""Netlist SPICE completa do aparelho (sem conversor externo): microfone -> amplificação -> filtros ->
condicionamento -> pino IO4 do ESP32-C3. Gerada da netlist extraída do cobre (netlist.py).

Modelos (simplificados e declarados):
  LM358M   : estágio de transcondutância com saturação (taxa de subida 0,3 V/µs, produto
             ganho-banda ~0,96 MHz, ganho CC 100 dB), saída limitada entre V- + 0,05 V e V+ - 1,5 V,
             corrente de polarização de 45 nA saindo das entradas, offset ajustável.
  1N4148   : modelo usual de diodo de sinal.
  Pino IO4 : 10 pF e dois diodos de proteção genéricos (para 3,3 V e para o GND).
  Microfone: fonte de tensão ideal na rede MIC (2 V contínuos + sinal). O microfone real não é modelado.
"""
from netlist import carrega, pino_rede, VAL

pr = pino_rede(carrega('atual'))
def nd(n):
    return '0' if n == 'GND' else n.replace('+', 'P').replace('-', 'N')

MODELOS = r'''
.subckt LM358M inp inn vp vn out params: vos=0
Rin inp inn 2Meg
Ibp 0 inp 45n
Ibn 0 inn 45n
B1 0 y I = 40u*tanh((v(inp)-v(inn)+{vos})/50m)
Ro y 0 125Meg
Cc y 0 133p
Vhi hi vp DC -1.5
Vlo lo vn DC 0.05
Dh y hi DCL
Dl lo y DCL
Eo o 0 y 0 1
Rout o out 100
.ends
.model DCL D(Is=1e-12 N=0.05)
.model D1N4148 D(Is=2.52n Rs=0.568 N=1.752 Cjo=4p M=0.4 tt=20n)
.model DESD D(Is=1e-14 N=1 Rs=50)
'''

def circuito(vos=None):
    """Linhas da netlist (sem fontes de sinal nem análise). vos: dict U?A/U?B -> offset em volts."""
    vos = vos or {}
    L = ['* Estetoscopio (ESP32-C3 direto, sem conversor externo): gerado por spice_circuito.py a partir da netlist do cobre', MODELOS]
    refs = sorted({p.split('.')[0] for p in pr})
    for r in refs:
        v = VAL.get(r)
        if r[0] == 'R' and v != 'fio':
            L.append(f'{r} {nd(pr[r + ".1"])} {nd(pr[r + ".2"])} {v}')
        elif r == 'COUT1':
            L.append(f'COUT1 {nd(pr["COUT1.1"])} {nd(pr["COUT1.2"])} 10u')
        elif r[0] == 'C' and v != 'fio':
            L.append(f'{r} {nd(pr[r + ".1"])} {nd(pr[r + ".2"])} {v}')
        elif r == 'CG1':
            L.append(f'RCG1 {nd(pr["CG1.1"])} {nd(pr["CG1.2"])} 1m')
        elif r == 'RV1':
            L.append(f'RRV1 {nd(pr["RV1.1"])} {nd(pr["RV1.3"])} 1m')
        elif r[0] == 'D':
            L.append(f'{r} {nd(pr[r + ".2"])} {nd(pr[r + ".1"])} D1N4148')
    for u in ('U1', 'U2', 'U3'):
        for s, (p, n, o) in (('A', (3, 2, 1)), ('B', (5, 6, 7))):
            L.append(f'X{u}{s} {nd(pr[f"{u}.{p}"])} {nd(pr[f"{u}.{n}"])} {nd(pr[u + ".8"])} {nd(pr[u + ".4"])} {nd(pr[f"{u}.{o}"])} LM358M vos={vos.get(u + s, 0)}')
    L += ['VP12 P12V 0 DC 12', 'VN12 N12V 0 DC -12', 'V3V3 P3V3 0 DC 3.3',
          '* pino IO4 do ESP32-C3 (rede AIN0): capacitancia e diodos de protecao genericos',
          'CPIN AIN0 0 10p', 'DESD1 AIN0 P3V3 DESD', 'DESD2 0 AIN0 DESD']
    return L

if __name__ == '__main__':
    print('\n'.join(circuito()))
