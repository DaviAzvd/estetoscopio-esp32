#!/usr/bin/env python3
"""Prepara as gravações de teste e mede o efeito do ADS1115 (860 amostras/s).

Para cada gravação original (pulmão: ICBHI 2017; coração: PASCAL), o programa:
  1. aplica um modelo do condicionamento analógico do aparelho
     (passa-altas de 20 Hz e passa-baixas Butterworth de 4ª ordem);
  2. amostra o resultado a 860 amostras/s SEM nenhum filtro adicional (pior caso para
     o aliasing), a 3300 amostras/s (ADS1015) e a 4000 amostras/s, e grava os arquivos
     que o app vai receber;
  3. mede quanto da energia do sinal cabe abaixo de 387 Hz e o erro de aliasing dentro
     da banda, com o passa-baixas em 1 kHz e em 350 Hz;
  4. calcula a frequência de referência de cada gravação:
       pulmão  -> ciclos respiratórios anotados por especialistas (arquivos .txt da base);
       coração -> dois métodos independentes; só vale quando concordam em até 8 %.

Uso:  python simular_cadeia.py PASTA_ICBHI PASTA_PASCAL_NORMAL PASTA_SAIDA
Requer numpy e scipy.
"""
import glob, json, os, sys, wave
from fractions import Fraction

import numpy as np
from scipy.io import wavfile
from scipy.signal import butter, find_peaks, hilbert, resample_poly, sosfilt, sosfiltfilt, welch

HI = 17200          # taxa interna da simulação (20 x 860): representa o sinal "contínuo"
FS_ADC = 860        # ADS1115
BAND_TOP = 0.45 * FS_ADC   # 387 Hz: limite superior usado pelo app


def load(path):
    """Lê WAV PCM de 16 ou 24 bits, mono, e devolve (taxa, sinal entre -1 e 1)."""
    with wave.open(path) as w:
        fs, width, raw = w.getframerate(), w.getsampwidth(), w.readframes(w.getnframes())
    if width == 2:
        x = np.frombuffer(raw, "<i2").astype(float) / 32768
    else:
        b = np.frombuffer(raw, np.uint8).reshape(-1, 3).astype(np.int32)
        x = b[:, 0] | (b[:, 1] << 8) | (b[:, 2] << 16)
        x = np.where(x >= 2**23, x - 2**24, x) / 2**23
    return fs, x - x.mean()


def to_hi(fs, x):
    f = Fraction(HI, fs).limit_denominator(2000)
    return resample_poly(x, f.numerator, f.denominator)


def analog(x, lp):
    """Condicionamento analógico: passa-altas 20 Hz + passa-baixas lp (Butterworth 4ª ordem, causal)."""
    y = sosfilt(butter(4, 20, "hp", fs=HI, output="sos"), x)
    return sosfilt(butter(4, lp, "lp", fs=HI, output="sos"), y)


def sample(x, fs):
    """Amostragem instantânea, sem filtro do conversor."""
    t = np.arange(0, (x.size - 1) / HI, 1 / fs)
    return np.interp(t, np.arange(x.size) / HI, x)


def ideal(x, fs):
    """Referência sem aliasing: filtra idealmente antes de amostrar."""
    return sample(sosfiltfilt(butter(10, 0.47 * fs, "lp", fs=HI, output="sos"), x), fs)


def band(x, lo, hi, fs):
    return sosfiltfilt(butter(4, [lo, hi], "bp", fs=fs, output="sos"), x)


def save(path, x, fs):
    x = x / np.max(np.abs(x)) * 0.8
    wavfile.write(path, int(fs), (x * 32767).astype("<i2"))


def heart_envelope(x, fs):
    e = np.abs(hilbert(band(x, 25, 400, fs)))
    return np.maximum(sosfiltfilt(butter(2, 12, "lp", fs=fs, output="sos"), e), 0)


def heart_rate_events(x, fs):
    """Referência A: picos do envelope; um ciclo = soma de dois intervalos consecutivos (B1-B2 + B2-B1)."""
    e = heart_envelope(x, fs)
    pk, _ = find_peaks(e, height=0.25 * np.percentile(e, 99.5), distance=int(0.12 * fs))
    if len(pk) < 6:
        return None
    iv = np.diff(pk) / fs
    return 60 / np.median(iv[:-1] + iv[1:])


def heart_rate_harmonics(x, fs):
    """Referência B: frequência fundamental que maximiza a soma de 4 harmônicos do espectro do log do envelope."""
    e = heart_envelope(x, fs)[:: int(fs / 50)]
    z = np.log(e + 0.05 * np.median(e))
    n = 16384
    spec = np.abs(np.fft.rfft((z - z.mean()) * np.hanning(len(z)), n))
    cand = np.arange(40, 181) / 60
    score = [sum(spec[int(round(h * f0 / (50 / n)))] for h in (1, 2, 3, 4)) for f0 in cand]
    return 60 * cand[int(np.argmax(score))]


def main(icbhi, pascal, out):
    os.makedirs(out, exist_ok=True)
    refs, stats = {}, []
    lung = sorted(glob.glob(os.path.join(icbhi, "*.wav")))
    heart = [f for f in sorted(glob.glob(os.path.join(pascal, "*.wav"))) if (lambda q: q[1].size / q[0])(load(f)) >= 10]

    for kind, files, lo, top in (("pulmao", lung, 100, 1000), ("coracao", heart, 25, 400)):
        for f in files:
            fs, x = load(f)
            name = os.path.basename(f)[:-4]
            xh = to_hi(fs, x)
            a1000, a350 = analog(xh, 1000), analog(xh, 350)
            save(f"{out}/{kind}__{name}__860.wav", sample(a1000, FS_ADC), FS_ADC)
            save(f"{out}/{kind}__{name}__3300.wav", sample(a1000, 3300), 3300)   # ADS1015
            save(f"{out}/{kind}__{name}__4000.wav", sample(sosfiltfilt(butter(8, 1800, "lp", fs=HI, output="sos"), a1000), 4000), 4000)

            fr, p = welch(a1000, HI, nperseg=4096)
            row = {"tipo": kind, "arq": name, "fracao_ate_387": p[(fr >= lo) & (fr <= BAND_TOP)].sum() / p[(fr >= lo) & (fr <= top)].sum()}
            for label, a in (("lp1000", a1000), ("lp350", a350)):
                s, i = sample(a, FS_ADC), ideal(a, FS_ADC)
                n = min(s.size, i.size)
                err, sig = band(s[:n] - i[:n], lo, BAND_TOP, FS_ADC), band(i[:n], lo, BAND_TOP, FS_ADC)
                row["alias_dB_" + label] = 10 * np.log10((err**2).sum() / (sig**2).sum())
            stats.append(row)

            if kind == "pulmao":
                ann = np.loadtxt(f[:-4] + ".txt", ndmin=2)[:, :2]
                dur = ann[:, 1] - ann[:, 0]
                dur = dur[1:-1] if len(dur) > 4 else dur          # descarta o primeiro e o último ciclo (cortados)
                refs[f"{kind}__{name}"] = {"ref": 60 / float(np.median(dur)), "pos": name.split("_")[2]}
            else:
                a, b = heart_rate_events(x, fs), heart_rate_harmonics(x, fs)
                ok = a is not None and abs(a - b) / b < 0.08
                refs[f"{kind}__{name}"] = {"ref": (a + b) / 2 if ok else None, "dur": x.size / fs}

    json.dump(refs, open(f"{out}/refs.json", "w"))
    json.dump(stats, open(f"{out}/banda_e_aliasing.json", "w"), indent=1)   # um registro por gravação
    for kind in ("pulmao", "coracao"):
        rows = [r for r in stats if r["tipo"] == kind]
        print(f"{kind}: {len(rows)} gravações; com referência: {sum(1 for k, v in refs.items() if k.startswith(kind) and v['ref'])}")
        for key in ("fracao_ate_387", "alias_dB_lp1000", "alias_dB_lp350"):
            v = np.array([r[key] for r in rows])
            print(f"   {key:16s} mediana {np.median(v):7.2f}   mín {v.min():7.2f}   máx {v.max():7.2f}")


if __name__ == "__main__":
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    main(*sys.argv[1:])
