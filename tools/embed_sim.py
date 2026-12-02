#!/usr/bin/env python3
"""Gera sim-data.js a partir das duas gravações de teste (WAV PCM 16 bits, mono).

Uso (na raiz do repositório):
    python tools/embed_sim.py sim/lung_normal_20rpm.wav sim/heart_normal_61bpm.wav

O arquivo gerado embute os sons em base64; o app os usa no botão "Som de teste"
mesmo offline ou aberto direto do disco (file://). Só biblioteca padrão.
"""
import base64, json, sys, wave, pathlib

META = {
    "lung": {
        "desc": "gravação real de pulmão saudável, frente esquerda, cerca de 20 respirações por minuto",
        "credit": "pulmão, ICBHI 2017 Respiratory Sound Database, registro 152_1b1_Al_sc_Meditron (Rocha et al., Physiol. Meas. 40, 2019)",
    },
    "heart": {
        "desc": "gravação real de coração normal, cerca de 61 batimentos por minuto",
        "credit": "coração, PASCAL Classifying Heart Sounds Challenge, conjunto B, registro normal__150_1306776340746_C (Bentley et al., 2011)",
    },
}

def load(path):
    with wave.open(str(path), "rb") as w:
        if w.getnchannels() != 1 or w.getsampwidth() != 2:
            sys.exit(f"{path}: precisa ser WAV PCM 16 bits mono (tem {w.getnchannels()} canal(is), {8*w.getsampwidth()} bits)")
        fs, raw = w.getframerate(), w.readframes(w.getnframes())
    if fs > 8000:
        sys.exit(f"{path}: {fs} Hz — reamostre para 4000 Hz antes de embutir (arquivo ficaria grande demais)")
    return fs, raw  # WAV já é little-endian

def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    out = {}
    for key, p in zip(("lung", "heart"), sys.argv[1:]):
        fs, raw = load(pathlib.Path(p))
        out[key] = {"fs": fs, "b64": base64.b64encode(raw).decode(), **META[key]}
        print(f"{key}: {p}  {fs} Hz  {len(raw)/2/fs:.1f} s")
    dst = pathlib.Path(__file__).resolve().parent.parent / "sim-data.js"
    dst.write_text("/* Gerado por tools/embed_sim.py — não editar à mão */\nwindow.SIM_DATA=" + json.dumps(out, ensure_ascii=False) + ";\n", encoding="utf-8")
    print(f"escrito {dst} ({dst.stat().st_size/1024:.0f} kB)")

if __name__ == "__main__":
    main()
