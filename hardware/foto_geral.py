"""Imagem geral do aparelho: foto da placa montada (lado dos componentes) com os blocos marcados.
Uso: python3 foto_geral.py FOTO.jpg   -> foto_geral.jpg"""
import sys
from PIL import Image, ImageDraw, ImageFont
a = Image.open(sys.argv[1]).convert('RGB')
d = ImageDraw.Draw(a, 'RGBA')
f = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 40)
fs = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', 32)
def bloco(box, cor, num, titulo, sub, tx, ty):
    d.rectangle(box, outline=cor + (255,), width=8); d.rectangle(box, fill=cor + (38,))
    w = max(d.textlength(f'{num}  {titulo}', font=f), d.textlength(sub, font=fs)) + 28
    d.rectangle([tx, ty, tx + w, ty + 96], fill=(255, 255, 255, 240), outline=cor + (255,), width=4)
    d.text((tx + 14, ty + 8), f'{num}  {titulo}', fill=cor + (255,), font=f); d.text((tx + 14, ty + 54), sub, fill=(30, 30, 30, 255), font=fs)
bloco([300, 1500, 800, 1960], (21, 101, 192), '1', 'Amplificação (U3)', 'ganho de 20,6 vezes', 830, 1680)
bloco([300, 900, 800, 1490], (27, 125, 50), '2', 'Passa-altas (U1)', 'corta abaixo de 19,4 Hz', 830, 1080)
bloco([300, 345, 800, 890], (230, 100, 0), '3', 'Passa-baixas (U2)', 'corta acima de 993 Hz', 300, 235)
bloco([890, 205, 1110, 700], (110, 70, 50), '4', 'Condicionamento', 'repouso em 1,65 V', 1125, 215)
bloco([1070, 1335, 1370, 1620], (0, 121, 107), '5', 'ESP32-C3 Super Mini', 'lê o sinal no pino IO4', 880, 1225)
d.rectangle([1195, 630, 1270, 970], outline=(120, 120, 120, 255), width=6)
d.rectangle([1100, 985, 1390, 1035], fill=(255, 255, 255, 240)); d.text((1110, 990), 'J3: sem uso', fill=(90, 90, 90, 255), font=fs)
d.rectangle([600, 2040, 1130, 2090], fill=(255, 255, 255, 240)); d.text((610, 2045), 'J1 microfone      J2 fonte ±12 V', fill=(30, 30, 30, 255), font=fs)
a.crop((180, 150, 1659, 2130)).save('foto_geral.jpg', quality=88)
