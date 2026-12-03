"""Netlist do estetoscópio, com nomes de rede e valores, e verificações elétricas (ERC).

Origem das ligações: netlist_bruto.json, extraído da imagem do cobre por
extrai_netlist_do_cobre.py (componentes conexos do cobre + 12 jumpers do guia de soldagem).
Origem dos valores: guia de soldagem (Bruno, 1/12/2026).
Estado representado: sem conversor externo; o ESP32-C3 lê o sinal no IO4 (J4 pino 4), aonde chega o JP4.
"""
import json, os
AQUI = os.path.dirname(os.path.abspath(__file__))
bruto = json.load(open(os.path.join(AQUI, 'netlist_bruto.json')))['nets']

VAL = {'RBIAS1': '2.2k', 'R3': '100k', 'RF1': '100k', 'RG1': '5.1k', 'R4': '10k', 'CF1': '470p', 'C1': '1u',
       'CG1': 'fio', 'RV1': 'fio', 'CD1': '100n', 'CD2': '100n', 'CD3': '100n', 'CD4': '100n', 'CD5': '100n',
       'CD6': '100n', 'C11': '100n', 'C12': '100n', 'C21': '100n', 'C22': '100n', 'R11': '82k', 'R12': '82k',
       'R21': '82k', 'R22': '82k', 'RA1': '10k', 'RB1': '1.5k', 'RA2': '10k', 'RB21': '10k', 'RB22': '1k',
       'RB23': '1k', 'RB24': '330', 'R31': '1.6k', 'R32': '1.6k', 'R41': '1.6k', 'R42': '1.6k', 'C31': '100n',
       'C32': '100n', 'C41': '100n', 'C42': '100n', 'RA3': '10k', 'RB3': '1.5k', 'RA4': '10k', 'RB41': '10k',
       'RB42': '1k', 'RB43': '1k', 'RB44': '330', 'CREF1': '1u', 'R1': '10k', 'R2': '10k', 'RPOL1': '47k',
       'RS1': '1k', 'COUT1': '10u', 'D1': '1N4148', 'D2': '1N4148', 'U1': 'LM358', 'U2': 'LM358', 'U3': 'LM358',
       'J1': 'Microfone', 'J2': 'Fonte +-12V', 'J3': 'sem uso', 'J4': 'ESP32-C3 esq', 'J5': 'ESP32-C3 dir'}

# nome de cada rede: escolhido por um pino que só ela contém
NOME = {'J2.2': 'GND', 'J2.1': '+12V', 'J2.3': '-12V', 'J4.3': '+3V3', 'J1.1': 'MIC', 'U3.3': 'U3_INP',
        'U3.2': 'U3_INN', 'U3.1': 'PRE', 'CG1.1': 'RG_CG', 'U3.7': 'AMP', 'U3.6': 'U3B_INN', 'C12.1': 'HP1_A',
        'U1.3': 'HP1_B', 'U1.2': 'HP1_FB', 'U1.1': 'PA1', 'C22.1': 'HP2_A', 'U1.5': 'HP2_B', 'U1.6': 'HP2_FB',
        'U1.7': 'PA', 'RB22.1': 'RB2_1', 'RB23.1': 'RB2_2', 'RB24.1': 'RB2_3', 'R32.1': 'LP1_A', 'U2.3': 'LP1_B',
        'U2.2': 'LP1_FB', 'U2.1': 'PB1', 'R42.1': 'LP2_A', 'U2.5': 'LP2_B', 'U2.6': 'LP2_FB', 'U2.7': 'PB',
        'RB42.1': 'RB4_1', 'RB43.1': 'RB4_2', 'RB44.1': 'RB4_3', 'COUT1.1': 'COUT_RS', 'TP7.1': 'AIN0',
        'TP8.1': 'VREF', 'J4.4': 'IO4', 'J5.2': 'IO6', 'J5.3': 'IO7'}

def carrega(estado='atual'):
    """estado='guia': JP4 até o pino 7 do J3 (como no guia de soldagem). estado='atual': JP4 até o IO4."""
    nets = {}
    for pinos in bruto:
        nome = next((NOME[p] for p in pinos if p in NOME), None)
        if nome is None:
            assert len(pinos) == 1, pinos
            nome = 'NC_' + pinos[0].replace('.', '_')
        nets[nome] = sorted(pinos)
    if estado == 'atual':
        nets['AIN0'].remove('J3.7'); nets['NC_J3_7'] = ['J3.7']
        nets['AIN0'] = sorted(nets['AIN0'] + nets.pop('IO4'))
    return nets

def pino_rede(nets):
    return {p: n for n, ps in nets.items() for p in ps}

def erc(nets):
    """Verificações de regra elétrica sobre a netlist. Devolve lista de (nível, mensagem)."""
    out = []
    pr = pino_rede(nets)
    refs = sorted({p.split('.')[0] for p in pr})
    # 1. todo componente do guia está na netlist, com todos os pinos
    npin = {'U': 8, 'J1': 2, 'J2': 3, 'J3': 10, 'J4': 8, 'J5': 8, 'RV1': 3, 'TP': 1}
    for r in sorted(set(VAL) | set(refs)):
        if r.startswith('TP'):
            n = 1
        else:
            n = npin.get(r, npin.get(r[0], 2) if r[0] == 'U' else 2)
        falt = [f'{r}.{i}' for i in range(1, n + 1) if f'{r}.{i}' not in pr]
        if falt:
            out.append(('ERRO', f'pinos sem ilha na netlist: {falt}'))
    # 2. peça de dois terminais com os dois pinos na mesma rede
    for r in refs:
        if f'{r}.2' in pr and f'{r}.3' not in pr and pr[f'{r}.1'] == pr[f'{r}.2']:
            out.append(('ERRO', f'{r} com os dois terminais na mesma rede ({pr[r + ".1"]})'))
    # 3. redes com um único pino
    perm = {'J3', 'J4', 'J5'}
    for n, ps in nets.items():
        if len(ps) == 1:
            r = ps[0].split('.')[0]
            out.append(('INFO' if r in perm else 'ERRO', f'pino sem ligação: {ps[0]}'))
    # 4. alimentação dos amp-ops
    for u in ('U1', 'U2', 'U3'):
        if pr[u + '.8'] != '+12V' or pr[u + '.4'] != '-12V':
            out.append(('ERRO', f'{u}: alimentação errada (pino 8 em {pr[u + ".8"]}, pino 4 em {pr[u + ".4"]})'))
        else:
            cds = [r for r in refs if r.startswith('CD') and pr[r + '.2'] == 'GND']
            if not any(pr[c + '.1'] == '+12V' for c in cds) or not any(pr[c + '.1'] == '-12V' for c in cds):
                out.append(('AVISO', f'{u}: sem capacitor de desacoplamento'))
    # 5. saídas de amp-op em curto entre si ou com alimentação
    saidas = {}
    for u in ('U1', 'U2', 'U3'):
        for p in ('1', '7'):
            saidas.setdefault(pr[f'{u}.{p}'], []).append(f'{u}.{p}')
    for n, ps in saidas.items():
        if len(ps) > 1 or n in ('GND', '+12V', '-12V', '+3V3'):
            out.append(('ERRO', f'saídas de amp-op em conflito na rede {n}: {ps}'))
    # 6. cada entrada de amp-op tem caminho de corrente contínua (resistor, fio, diodo ou saída)
    viz = {}
    for r in refs:
        if r[0] in 'RD' or VAL.get(r) == 'fio':
            ps = [p for p in pr if p.split('.')[0] == r]
            for a in ps:
                for b in ps:
                    if a != b:
                        viz.setdefault(pr[a], set()).add(pr[b])
    fontes = {'GND', '+12V', '-12V', '+3V3'} | set(saidas)
    def tem_dc(n):
        vis, fila = {n}, [n]
        while fila:
            x = fila.pop()
            if x in fontes:
                return True
            for y in viz.get(x, ()):
                if y not in vis:
                    vis.add(y); fila.append(y)
        return False
    for u in ('U1', 'U2', 'U3'):
        for p in ('2', '3', '5', '6'):
            if not tem_dc(pr[f'{u}.{p}']):
                out.append(('ERRO', f'{u}.{p} ({pr[u + "." + p]}) sem caminho de corrente contínua'))
    # 7. polaridade do eletrolítico e dos diodos
    if 'COUT1.1' in pr:
        out.append(('INFO', f'COUT1: furo de baixo (+) na rede {pr["COUT1.1"]}, furo de cima na rede {pr["COUT1.2"]}'))
    for d in ('D1', 'D2'):
        out.append(('INFO', f'{d}: catodo (furo quadrado) em {pr[d + ".1"]}, anodo em {pr[d + ".2"]}'))
    return out

if __name__ == '__main__':
    for est in ('guia', 'atual'):
        nets = carrega(est)
        json.dump(nets, open(os.path.join(AQUI, f'netlist_{est}.json'), 'w'), indent=1, ensure_ascii=False)
        print(f'== estado {est}: {len(nets)} redes, {sum(len(v) for v in nets.values())} pinos')
        for nivel, msg in erc(nets):
            print(f'  {nivel}: {msg}')
    nets = carrega('atual')
    for n, ps in sorted(nets.items(), key=lambda kv: (kv[0].startswith('NC_'), kv[0])):
        if not n.startswith('NC_'):
            print(f'{n:9s} {" ".join(ps)}')
