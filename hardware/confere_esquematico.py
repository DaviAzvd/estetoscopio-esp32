"""Conferência independente do esquemático: lê estetoscopio.kicad_sch com a biblioteca kiutils,
reconstrói a ligação de cada pino pela geometria (pino -> fio -> rótulo) e compara com a netlist."""
import json
from kiutils.schematic import Schematic
s = Schematic.from_file('estetoscopio.kicad_sch')
print('kiutils leu: símbolos', len(s.schematicSymbols), '| rótulos', len(s.labels), '| símbolos de biblioteca', len(s.libSymbols), '| versão', s.version)
usadas = {sy.entryName for sy in s.schematicSymbols}
faltam = usadas - {l.entryName for l in s.libSymbols}
print('símbolos usados sem definição na biblioteca embutida:', sorted(faltam))
pinpos = {(l.entryName, u.unitId, p.number): (p.position.X, p.position.Y) for l in s.libSymbols for u in l.units for p in u.pins}
r2 = lambda v: round(v, 2)
wires = [((r2(w.points[0].X), r2(w.points[0].Y)), (r2(w.points[1].X), r2(w.points[1].Y))) for w in s.graphicalItems if getattr(w, 'type', '') == 'wire']
labs = {(r2(l.position.X), r2(l.position.Y)): l.text for l in s.labels}
nc = {(r2(n.position.X), r2(n.position.Y)) for n in s.noConnects}
rec = {}
for sy in s.schematicSymbols:
    ref = [p.value for p in sy.properties if p.key == 'Reference'][0]
    for (name, unit, num), (px, py) in pinpos.items():
        if name != sy.entryName or unit != sy.unit:
            continue
        x, y = r2(sy.position.X + px), r2(sy.position.Y - py)
        if (x, y) in nc:
            rec[f'{ref}.{num}'] = None
            continue
        ends = [b for a, b in wires if a == (x, y)] + [a for a, b in wires if b == (x, y)]
        assert len(ends) == 1, (ref, num, x, y, ends)
        rec[f'{ref}.{num}'] = labs[ends[0]]
nets = json.load(open('netlist_atual.json'))
orig = {p: (None if n.startswith('NC_') else n) for n, ps in nets.items() for p in ps}
dif = {k: (orig.get(k), rec.get(k)) for k in set(orig) | set(rec) if orig.get(k) != rec.get(k)}
print('pinos no esquemático:', len(rec), '| pinos na netlist:', len(orig), '| diferenças:', dif)
# sobreposição de símbolos ou rótulos na folha
pos = [(r2(sy.position.X), r2(sy.position.Y)) for sy in s.schematicSymbols]
print('símbolos na mesma posição:', len(pos) - len(set(pos)), '| rótulos na mesma posição:', len(s.labels) - len(labs))
xs = [p[0] for p in labs] + [p[0] for p in pos]; ys = [p[1] for p in labs] + [p[1] for p in pos]
print('área ocupada (mm): x', min(xs), 'a', max(xs), '| y', min(ys), 'a', max(ys), '| folha A3 = 420 x 297')
