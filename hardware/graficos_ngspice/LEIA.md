# Gráficos originais do ngspice

Gráficos gerados pelo próprio ngspice 42 (comando `hardcopy`), sem retoque. Para refazer: `ngspice -b ARQUIVO_plot.cir`, que grava os arquivos `.ps`; a conversão para PNG foi feita com o Ghostscript.

| Arquivo | O que mostra |
|---|---|
| `sim_passa_altas_ganho.png`, `_fase.png` | só o passa-altas (U1), da rede AMP à rede PA |
| `sim_passa_baixas_ganho.png`, `_fase.png` | só o passa-baixas (U2), da rede PA à rede PB |
| `sim_cadeia_ganho.png`, `_fase.png` | tudo menos o ESP32-C3, do microfone à rede AIN0 |
| `completo_ganho.png` | circuito completo com o pino do ESP: ganho em AMP, PA, PB e AIN0 |
| `completo_tempo.png` | circuito completo no tempo: 10 mV pico a pico, 200 Hz, no microfone |
