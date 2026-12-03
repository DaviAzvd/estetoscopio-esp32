"""Testes do aparelho sem conversor externo, no simulador de circuitos ngspice (microfone -> U3 -> U1 -> U2 ->
condicionamento -> pino IO4 do ESP32-C3 -> conversor interno de 12 bits a 4000 amostras/s).

Uso:
  python3 simula_spice.py basico                  -> resultados_spice.json (ponto de operação, AC, senoides, saturação, partida)
  python3 simula_spice.py gravacoes ORIG SAIDA    -> passa as gravações públicas pelo circuito e grava os códigos do conversor
Requer ngspice (testado com a versão 42), numpy e scipy.
"""
import json, os, subprocess, sys, tempfile, wave
import numpy as np
from spice_circuito import circuito

AQUI = os.path.dirname(os.path.abspath(__file__))
PONTOS = ['mic', 'pre', 'amp', 'pa1', 'pa', 'pb1', 'pb', 'ain0', 'vref']

def roda(linhas, salvar=None):
    """Executa o ngspice em lote. Se `salvar` for dado, devolve dict vetor -> array (arquivo raw binário)."""
    with tempfile.TemporaryDirectory() as td:
        cir, raw = os.path.join(td, 'c.cir'), os.path.join(td, 'c.raw')
        open(cir, 'w').write('\n'.join(linhas) + '\n')
        cmd = ['ngspice', '-b', cir] + (['-r', raw] if salvar else [])
        r = subprocess.run(cmd, capture_output=True, text=True)
        out = r.stdout + r.stderr
        if not salvar:
            return out
        b = open(raw, 'rb').read()
        i = b.index(b'Binary:\n'); cab = b[:i].decode(errors='replace')
        nv = int([l for l in cab.splitlines() if l.startswith('No. Variables')][0].split(':')[1])
        npt = int([l for l in cab.splitlines() if l.startswith('No. Points')][0].split(':')[1])
        nomes = [l.split()[1].lower() for l in cab.split('Variables:\n')[1].splitlines()[:nv]]
        dados = np.frombuffer(b[i + 8:i + 8 + 8 * nv * npt], '<f8').reshape(npt, nv)
        return {n: dados[:, k] for k, n in enumerate(nomes)}

def mede(texto):
    d = {}
    for l in texto.splitlines():
        p = l.split('=')
        if len(p) >= 2 and p[0].strip() and ' ' not in p[0].strip():
            try:
                d[p[0].strip()] = float(p[1].split()[0])
            except ValueError:
                pass
    return d

def basico():
    res = {'simulador': subprocess.run(['ngspice', '--version'], capture_output=True, text=True).stdout.split('\n')[1].strip(),
           'modelos': 'LM358 simplificado (0,3 V/us, ~0,96 MHz, 100 dB, saída de V- +0,05 V a V+ -1,5 V, 45 nA de polarização); '
                      '1N4148 usual; pino do ESP com 10 pF e diodos genéricos; microfone = fonte ideal'}
    base = circuito()
    # 1. ponto de operação (tensões contínuas), sem offset e com offset de +-3 mV em todos os amp-ops
    for nome, vos in (('sem_offset', {}), ('offset_+3mV', {u + s: 3e-3 for u in ('U1', 'U2', 'U3') for s in 'AB'}),
                      ('offset_-3mV', {u + s: -3e-3 for u in ('U1', 'U2', 'U3') for s in 'AB'})):
        t = roda(circuito(vos) + ['VMIC MIC 0 DC 2', '.control', 'op', 'print ' + ' '.join(f'v({p})' for p in PONTOS), '.endc', '.end'])
        m = mede(t)
        res.setdefault('tensao_continua_V', {})[nome] = {p: round(m[f'v({p})'], 4) for p in PONTOS}
    # 2. resposta em frequência
    t = roda(base + ['VMIC MIC 0 DC 2 AC 1', '.control', 'ac dec 100 1 20k', 'meas ac g200 find vm(ain0) at=200',
                     'let lim = g200/sqrt(2)', 'meas ac flo when vm(ain0)=lim rise=1', 'meas ac fhi when vm(ain0)=lim fall=1',
                     'meas ac g3000 find vm(ain0) at=3000', '.endc', '.end'])
    m = mede(t)
    res['AC'] = {'ganho_200Hz': round(m['g200'], 2), 'corte_inferior_Hz': round(m['flo'], 2), 'corte_superior_Hz': round(m['fhi'], 1),
                 'atenuacao_em_3000Hz_dB': round(20 * np.log10(m['g3000'] / m['g200']), 1)}
    # 3. senoides no tempo (regime permanente): amplitude pico a pico em cada ponto e distorção em AIN0
    def seno(amp_pico, f, t_ini=0.5, n_per=40):
        dur = n_per / f
        v = roda(base + [f'VMIC MIC 0 DC 2 SIN(2 {amp_pico} {f})', '.save ' + ' '.join(f'v({p})' for p in PONTOS),
                         f'.tran {1 / f / 400} {t_ini + dur} {t_ini} {1 / f / 400}', '.end'], salvar=True)
        t = v['time']; tu = np.linspace(t[0], t[0] + dur, 400 * n_per, endpoint=False)
        o = {p: float(np.ptp(v[f'v({p})'])) for p in PONTOS}
        y = np.interp(tu, t, v['v(ain0)']); Y = np.abs(np.fft.rfft(y - y.mean()))
        h1 = Y[n_per]; harm = np.sqrt(sum(Y[n_per * k] ** 2 for k in range(2, 10)))
        o['dht_%'] = float(100 * harm / h1); o['ain0_max'] = float(v['v(ain0)'].max()); o['ain0_min'] = float(v['v(ain0)'].min())
        o['pb_max'] = float(v['v(pb)'].max()); o['pb_min'] = float(v['v(pb)'].min())
        return o
    s = seno(5e-3, 200)
    res['senoide_10mVpp_200Hz'] = {'pico_a_pico_V': {p: round(s[p], 4) for p in PONTOS if p != 'vref'}, 'distorcao_harmonica_em_AIN0_%': round(s['dht_%'], 3),
                                   'AIN0_min_max_V': [round(s['ain0_min'], 3), round(s['ain0_max'], 3)]}
    for f in (30, 100, 500, 900):
        s = seno(5e-3, f)
        res.setdefault('senoide_10mVpp_outras', {})[f'{f}Hz'] = {'AIN0_pp_V': round(s['ain0'], 4), 'dht_%': round(s['dht_%'], 3)}
    # 4. sobrecarga: até onde vai a tensão no pino do ESP
    for mvpp in (20, 40, 100, 400):
        s = seno(mvpp / 2000, 200)
        res.setdefault('sobrecarga_200Hz', {})[f'{mvpp}mVpp'] = {'AIN0_min_V': round(s['ain0_min'], 3), 'AIN0_max_V': round(s['ain0_max'], 3),
                                                                 'PB_min_V': round(s['pb_min'], 2), 'PB_max_V': round(s['pb_max'], 2), 'dht_%': round(s['dht_%'], 1)}
    # 5. partida: fontes sobem em 5 ms; tempo até AIN0 ficar a menos de 20 mV do repouso
    lin = [l for l in base if not l.startswith(('VP12', 'VN12', 'V3V3'))]
    v = roda(lin + ['VP12 P12V 0 PULSE(0 12 1m 5m)', 'VN12 N12V 0 PULSE(0 -12 1m 5m)', 'V3V3 P3V3 0 PULSE(0 3.3 1m 5m)', 'VMIC MIC 0 PULSE(0 2 1m 5m)',
                    '.save v(ain0) v(pb) v(vref)', '.tran 0.2m 6 0 0.2m uic', '.end'], salvar=True)
    t, a = v['time'], v['v(ain0)']
    fora = np.where(np.abs(a - 1.65) > 0.02)[0]
    res['partida'] = {'tempo_ate_AIN0_a_20mV_do_repouso_s': round(float(t[fora[-1]]), 2) if len(fora) else 0.0,
                      'AIN0_min_V': round(float(a.min()), 3), 'AIN0_max_V': round(float(a.max()), 3), 'AIN0_final_V': round(float(a[-1]), 4)}
    json.dump(res, open(os.path.join(AQUI, 'resultados_spice.json'), 'w'), indent=1, ensure_ascii=False)
    print(json.dumps(res, indent=1, ensure_ascii=False))

def le_wav(path):
    with wave.open(path) as w:
        fs, width, ch, raw = w.getframerate(), w.getsampwidth(), w.getnchannels(), w.readframes(w.getnframes())
    if width == 2:
        x = np.frombuffer(raw, '<i2').astype(float) / 32768
    else:
        b = np.frombuffer(raw, np.uint8).reshape(-1, 3).astype(np.int32)
        x = b[:, 0] | (b[:, 1] << 8) | (b[:, 2] << 16)
        x = np.where(x >= 2 ** 23, x - 2 ** 24, x) / 2 ** 23
    if ch > 1:
        x = x.reshape(-1, ch).mean(axis=1)
    return fs, x

def passa_gravacao(path, pico_V, dur, semente):
    """Gravação -> tensão no microfone com o pico dado -> circuito no ngspice -> códigos de 12 bits a 4000 amostras/s."""
    from scipy.signal import resample_poly
    from fractions import Fraction
    fs, x = le_wav(path)
    fr = Fraction(16000, fs).limit_denominator(1000)
    x = resample_poly(x, fr.numerator, fr.denominator)[:int(dur * 16000)]
    x = x - x.mean(); x = x / np.abs(x).max() * pico_V
    with tempfile.TemporaryDirectory() as td:
        arq = os.path.join(td, 's.txt')
        np.savetxt(arq, np.c_[np.arange(len(x)) / 16000, x], fmt='%.7e')
        v = roda(circuito() + ['VDC MICDC 0 DC 2', f'a1 %vd([MIC MICDC]) fonte', f'.model fonte filesource (file="{arq}" amploffset=[0] amplscale=[1])',
                               '.save v(ain0)', f'.tran 62.5u {len(x) / 16000 - 0.001} 0 62.5u', '.end'], salvar=True)
    n = int((len(x) / 16000 - 0.002) * 4000)
    a = np.interp(np.arange(n) / 4000, v['time'], v['v(ain0)'])
    rng = np.random.default_rng(semente)
    cod = np.clip(np.round((a + rng.normal(0, 3 * 2.5 / 4095, n)) / 2.5 * 4095), 0, 4095).astype('<u2')
    return cod, float(a.min()), float(a.max())

def _uma(arg):
    orig, saida, refs, nivel, i, k = arg
    if k.startswith('pulmao__'):
        p, dur = os.path.join(orig, 'pulmao', 'audio_and_txt_files', k[len('pulmao__'):] + '.wav'), 19.6
    else:
        p, dur = os.path.join(orig, 'coracao', 'Heartbeat_Sound', 'normal', k[len('coracao__'):] + '.wav'), min(14.1, refs[k]['dur'] - 0.2)
    cod, mn, mx = passa_gravacao(p, nivel * 1e-3, dur, i)
    cod.tofile(os.path.join(saida, f'{k}__esp{nivel}.u16'))
    return f'{k}__esp{nivel}', {'AIN0_min_V': round(mn, 3), 'AIN0_max_V': round(mx, 3), 'amostras': int(len(cod)),
                               'saturadas_%': round(100 * float(np.mean((cod == 0) | (cod == 4095))), 2)}

def gravacoes(orig, saida):
    """Níveis: pico de 1, 5 e 20 mV no microfone (o pico é o da gravação inteira, antes dos filtros)."""
    from multiprocessing import Pool
    refs = json.load(open(os.path.join(orig, 'refs.json')))
    os.makedirs(saida, exist_ok=True)
    chaves = [k for k in refs if refs[k].get('ref')]
    tarefas = [(orig, saida, refs, nivel, i, k) for nivel in (1, 5, 20) for i, k in enumerate(chaves)]
    with Pool() as pool:
        resumo = dict(pool.imap_unordered(_uma, tarefas))
    json.dump(dict(sorted(resumo.items())), open(os.path.join(saida, 'resumo_esp.json'), 'w'), indent=0)
    print('gravações processadas:', len(resumo))

if __name__ == '__main__':
    if sys.argv[1] == 'basico':
        basico()
    else:
        gravacoes(sys.argv[2], sys.argv[3])
