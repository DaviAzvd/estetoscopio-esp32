"""Gráficos ORIGINAIS do ngspice: quem desenha é o próprio simulador (comando hardcopy), sem
retoque. Este programa só chama o ngspice e converte o PostScript que ele gera em PNG (ghostscript).
Saída: pasta ngspice_original/. Requer ngspice e gs."""
import os, subprocess, tempfile
AQUI = os.path.dirname(os.path.abspath(__file__))
SAI = os.path.join(AQUI, 'ngspice_original')
def corpo(arq):
    """Linhas do arquivo .cir até antes do bloco .control."""
    L = open(os.path.join(AQUI, arq)).read().splitlines()
    return L[:next(i for i, l in enumerate(L) if l.strip() == '.control')]
PRE = ['.control', 'set hcopydevtype=postscript', 'set hcopypscolor=1', 'set hcopypstxcolor=0', 'set hcopywidth=1000', 'set hcopyheight=620', 'set hcopyfontsize=13']
CASOS = [
 ('1_passa_altas_ganho_dB', 'sim_passa_altas.cir', None, ['ac dec 100 1 20k', 'hardcopy SAIDA vdb(pa) title "Passa-altas (U1): ganho em dB, de AMP a PA" xlabel "frequencia (Hz)" ylabel "dB"']),
 ('2_passa_altas_fase_graus', 'sim_passa_altas.cir', None, ['ac dec 100 1 20k', 'set units=degrees', 'hardcopy SAIDA vp(pa) title "Passa-altas (U1): fase em graus" xlabel "frequencia (Hz)" ylabel "graus"']),
 ('3_passa_baixas_ganho_dB', 'sim_passa_baixas.cir', None, ['ac dec 100 1 20k', 'hardcopy SAIDA vdb(pb) title "Passa-baixas (U2): ganho em dB, de PA a PB" xlabel "frequencia (Hz)" ylabel "dB"']),
 ('4_passa_baixas_fase_graus', 'sim_passa_baixas.cir', None, ['ac dec 100 1 20k', 'set units=degrees', 'hardcopy SAIDA vp(pb) title "Passa-baixas (U2): fase em graus" xlabel "frequencia (Hz)" ylabel "graus"']),
 ('5_cadeia_ganho_dB', 'sim_cadeia.cir', None, ['ac dec 100 1 20k', 'hardcopy SAIDA vdb(ain0) title "Tudo menos o ESP: ganho em dB, de MIC a AIN0" xlabel "frequencia (Hz)" ylabel "dB"']),
 ('6_cadeia_no_tempo_10mVpp_200Hz', 'sim_cadeia.cir', 'VIN MIC 0 DC 2 SIN(2 5m 200)',
  ['tran 20u 0.53 0.5 20u', 'hardcopy SAIDA v(amp) v(pa) v(pb) v(ain0) title "Tudo menos o ESP: 10 mV pico a pico, 200 Hz, no microfone" xlabel "tempo (s)" ylabel "V"']),
 ('7_cadeia_no_tempo_1kHz', 'sim_cadeia.cir', 'VIN MIC 0 DC 2 SIN(2 5m 1000)',
  ['tran 5u 0.506 0.5 5u', 'hardcopy SAIDA v(pb) v(ain0) title "Tudo menos o ESP: 10 mV pico a pico, 1 kHz, no microfone" xlabel "tempo (s)" ylabel "V"']),
]
os.makedirs(SAI, exist_ok=True)
for nome, arq, fonte, cmds in CASOS:
    L = corpo(arq)
    if fonte:
        L = [l for l in L if not l.startswith('VIN ')] + [fonte]
    with tempfile.TemporaryDirectory() as td:
        ps = os.path.join(td, 'g.ps')
        deck = L + PRE + [c.replace('SAIDA', ps) for c in cmds] + ['.endc', '.end']
        cir = os.path.join(td, 'c.cir'); open(cir, 'w').write('\n'.join(deck) + '\n')
        r = subprocess.run(['ngspice', '-b', cir], capture_output=True, text=True)
        assert os.path.exists(ps), r.stdout[-800:] + r.stderr[-400:]
        subprocess.run(['gs', '-q', '-dNOPAUSE', '-dBATCH', '-dSAFER', '-sDEVICE=png16m', '-r110', '-dEPSCrop', '-dGraphicsAlphaBits=4', '-dTextAlphaBits=4',
                        f'-sOutputFile={os.path.join(SAI, nome + ".png")}', ps], check=True)
        open(os.path.join(SAI, nome + '.cir'), 'w').write('\n'.join(deck).replace(ps, nome + '.ps') + '\n')
    print('ok', nome)
