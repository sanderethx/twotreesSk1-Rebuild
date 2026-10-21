#!/usr/bin/env python3
"""Esboços da tela nova da SK1 (TJC4827X243_011C, 480x272), tema escuro.

Gera, para cada cor de destaque, as páginas Início, Imprimindo e Arquivos em
tamanho real (480x272) e uma prancha ampliada para comparação.

Uso: esboco.py PASTA_FONTES_INTER PASTA_SAIDA
"""
import math
import os
import sys

from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H, S = 480, 272, 3          # desenha em 3x e reduz (antialias)
FONTS = sys.argv[1] if len(sys.argv) > 1 else "fonts"
OUT = sys.argv[2] if len(sys.argv) > 2 else "esbocos"

BG = (14, 16, 20)
PANEL = (26, 29, 35)
PANEL2 = (34, 38, 46)
LINE = (48, 53, 62)
TEXT = (232, 235, 239)
MUTED = (139, 148, 160)
HOT = (255, 107, 74)
COLD = (92, 170, 255)
DANGER = (229, 72, 77)
OK = (61, 214, 140)

ACCENTS = {
    "ciano": (34, 199, 184),
    "laranja": (255, 138, 61),
}


def font(weight, size):
    name = {"r": "Regular", "m": "Medium", "s": "SemiBold", "b": "Bold"}[weight]
    for root, _, files in os.walk(FONTS):
        if f"Inter-{name}.ttf" in files:
            return ImageFont.truetype(os.path.join(root, f"Inter-{name}.ttf"), size * S)
    raise SystemExit(f"Inter-{name}.ttf não encontrada em {FONTS}")


class Page:
    def __init__(self, accent):
        self.im = Image.new("RGB", (W * S, H * S), BG)
        self.d = ImageDraw.Draw(self.im)
        self.a = accent

    # coordenadas sempre em pixels da tela (1x)
    def box(self, x, y, w, h, fill=PANEL, r=10, outline=None):
        self.d.rounded_rectangle([x * S, y * S, (x + w) * S, (y + h) * S], r * S,
                                 fill=fill, outline=outline, width=S)

    def text(self, x, y, s, f, fill=TEXT, anchor="la"):
        self.d.text((x * S, y * S), s, font=f, fill=fill, anchor=anchor)

    def line(self, pts, fill, w=2):
        self.d.line([(px * S, py * S) for px, py in pts], fill=fill, width=int(w * S),
                    joint="curve")

    def circle(self, cx, cy, r, fill=None, outline=None, w=2):
        self.d.ellipse([(cx - r) * S, (cy - r) * S, (cx + r) * S, (cy + r) * S],
                       fill=fill, outline=outline, width=int(w * S))

    def arc(self, cx, cy, r, a0, a1, fill, w=2):
        self.d.arc([(cx - r) * S, (cy - r) * S, (cx + r) * S, (cy + r) * S], a0, a1,
                   fill=fill, width=int(w * S))

    def poly(self, pts, fill):
        self.d.polygon([(px * S, py * S) for px, py in pts], fill=fill)

    def bar(self, x, y, w, h, frac, color):
        self.box(x, y, w, h, fill=PANEL2, r=h / 2)
        if frac > 0:
            self.box(x, y, max(h, w * frac), h, fill=color, r=h / 2)

    def save(self, path):
        self.im.resize((W, H), Image.LANCZOS).save(path)
        return path

    # ---- ícones simples (cx, cy = centro; t = tamanho) ----
    def ic_nozzle(self, cx, cy, t, c):
        self.box(cx - t * .45, cy - t * .5, t * .9, t * .45, fill=c, r=2)
        self.poly([(cx - t * .3, cy - t * .05), (cx + t * .3, cy - t * .05),
                   (cx + t * .08, cy + t * .35), (cx - t * .08, cy + t * .35)], c)
        self.box(cx - t * .06, cy + t * .35, t * .12, t * .12, fill=c, r=1)

    def ic_bed(self, cx, cy, t, c):
        self.box(cx - t * .5, cy + t * .15, t, t * .2, fill=c, r=2)
        for dx in (-.28, 0, .28):
            x = cx + dx * t
            self.line([(x, cy + t * .02), (x - t * .07, cy - t * .14), (x, cy - t * .3),
                       (x - t * .07, cy - t * .46)], c, w=1.6)

    def ic_clock(self, cx, cy, t, c):
        self.circle(cx, cy, t * .45, outline=c, w=1.8)
        self.line([(cx, cy - t * .26), (cx, cy), (cx + t * .2, cy + t * .1)], c, w=1.8)

    def ic_layers(self, cx, cy, t, c):
        for k, dy in enumerate((.22, 0, -.22)):
            y = cy + dy * t
            col = c if k == 2 else tuple(int(v * .6 + 20) for v in c)
            self.poly([(cx - t * .48, y), (cx, y - t * .18), (cx + t * .48, y), (cx, y + t * .18)], col)

    def ic_speed(self, cx, cy, t, c):
        self.arc(cx, cy + t * .12, t * .45, 180, 360, c, w=1.8)
        a = math.radians(-50)
        self.line([(cx, cy + t * .12), (cx + math.cos(a) * t * .36, cy + t * .12 + math.sin(a) * t * .36)], c, w=1.8)
        self.circle(cx, cy + t * .12, t * .07, fill=c)

    def ic_wifi(self, cx, cy, t, c):
        for r in (.18, .34, .5):
            self.arc(cx, cy + t * .3, r * t, 225, 315, c, w=1.6)
        self.circle(cx, cy + t * .3, t * .06, fill=c)

    def ic_play(self, cx, cy, t, c):
        self.poly([(cx - t * .28, cy - t * .4), (cx + t * .42, cy), (cx - t * .28, cy + t * .4)], c)

    def ic_pause(self, cx, cy, t, c):
        self.box(cx - t * .32, cy - t * .4, t * .22, t * .8, fill=c, r=2)
        self.box(cx + t * .1, cy - t * .4, t * .22, t * .8, fill=c, r=2)

    def ic_stop(self, cx, cy, t, c):
        self.box(cx - t * .36, cy - t * .36, t * .72, t * .72, fill=c, r=3)

    def ic_move(self, cx, cy, t, c):
        self.line([(cx - t * .48, cy), (cx + t * .48, cy)], c, w=1.8)
        self.line([(cx, cy - t * .48), (cx, cy + t * .48)], c, w=1.8)
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            tx, ty = cx + dx * t * .5, cy + dy * t * .5
            px, py = -dy, dx
            self.poly([(tx, ty), (tx - dx * t * .2 + px * t * .14, ty - dy * t * .2 + py * t * .14),
                       (tx - dx * t * .2 - px * t * .14, ty - dy * t * .2 - py * t * .14)], c)

    def ic_thermo(self, cx, cy, t, c):
        self.box(cx - t * .1, cy - t * .5, t * .2, t * .65, fill=None, r=t * .1, outline=c)
        self.circle(cx, cy + t * .3, t * .18, fill=c)
        self.box(cx - t * .04, cy - t * .1, t * .08, t * .35, fill=c, r=1)

    def ic_menu(self, cx, cy, t, c):
        for dx in (-.25, .25):
            for dy in (-.25, .25):
                self.box(cx + dx * t - t * .16, cy + dy * t - t * .16, t * .32, t * .32, fill=c, r=2)

    def ic_tune(self, cx, cy, t, c):
        for k, (dy, kx) in enumerate(((-.3, .2), (0, -.2), (.3, .1))):
            y = cy + dy * t
            self.line([(cx - t * .45, y), (cx + t * .45, y)], MUTED, w=1.5)
            self.circle(cx + kx * t, y, t * .1, fill=c)

    def ic_light(self, cx, cy, t, c):
        self.circle(cx, cy - t * .08, t * .3, outline=c, w=1.8)
        self.box(cx - t * .14, cy + t * .26, t * .28, t * .14, fill=c, r=2)

    def ic_back(self, cx, cy, t, c):
        self.line([(cx + t * .2, cy - t * .4), (cx - t * .2, cy), (cx + t * .2, cy + t * .4)], c, w=2.2)

    def ic_chev(self, cx, cy, t, c):
        self.line([(cx - t * .15, cy - t * .3), (cx + t * .15, cy), (cx - t * .15, cy + t * .3)], c, w=1.8)

    def ic_spool(self, cx, cy, t, c):
        self.circle(cx, cy, t * .46, outline=c, w=2)
        self.circle(cx, cy, t * .3, outline=c, w=1.5)
        self.circle(cx, cy, t * .1, fill=c)
        self.line([(cx + t * .46, cy), (cx + t * .62, cy + t * .4)], c, w=1.6)

    def ic_level(self, cx, cy, t, c):
        self.circle(cx, cy, t * .42, outline=c, w=1.8)
        self.circle(cx, cy, t * .14, fill=c)
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            self.line([(cx + dx * t * .3, cy + dy * t * .3), (cx + dx * t * .55, cy + dy * t * .55)], c, w=1.6)

    def ic_fan(self, cx, cy, t, c):
        for k in range(3):
            a = math.radians(k * 120 - 90)
            px, py = cx + math.cos(a) * t * .26, cy + math.sin(a) * t * .26
            self.circle(px, py, t * .18, fill=c)
        self.circle(cx, cy, t * .1, fill=BG)
        self.circle(cx, cy, t * .48, outline=MUTED, w=1.2)

    def ic_gear(self, cx, cy, t, c):
        for k in range(8):
            a = math.radians(k * 45)
            self.line([(cx + math.cos(a) * t * .26, cy + math.sin(a) * t * .26),
                       (cx + math.cos(a) * t * .48, cy + math.sin(a) * t * .48)], c, w=3)
        self.circle(cx, cy, t * .3, fill=c)
        self.circle(cx, cy, t * .13, fill=PANEL)

    def ic_bolt(self, cx, cy, t, c):
        self.poly([(cx + t * .08, cy - t * .5), (cx - t * .3, cy + t * .06), (cx - t * .02, cy + t * .06),
                   (cx - t * .1, cy + t * .5), (cx + t * .3, cy - t * .08), (cx + t * .02, cy - t * .08)], c)

    def ic_power(self, cx, cy, t, c):
        self.arc(cx, cy + t * .04, t * .4, 300, 600 - 360 + 360 - 60, c, w=2)
        self.line([(cx, cy - t * .5), (cx, cy - t * .05)], c, w=2)

    def ic_nozzle_z(self, cx, cy, t, c):
        self.ic_nozzle(cx, cy, t, c)
        for sx in (-1, 1):
            x = cx + sx * t * .72
            self.line([(x, cy - t * .4), (x, cy + t * .4)], c, w=1.6)
            self.poly([(x, cy - t * .5), (x - t * .12, cy - t * .3), (x + t * .12, cy - t * .3)], c)
            self.poly([(x, cy + t * .5), (x - t * .12, cy + t * .3), (x + t * .12, cy + t * .3)], c)

    def ic_minus(self, cx, cy, t, c):
        self.box(cx - t * .4, cy - t * .07, t * .8, t * .14, fill=c, r=1)

    def ic_plus(self, cx, cy, t, c):
        self.ic_minus(cx, cy, t, c)
        self.box(cx - t * .07, cy - t * .4, t * .14, t * .8, fill=c, r=1)

    def thumb(self, x, y, size, hue):
        """Miniatura fictícia: peça isométrica sobre a mesa."""
        self.box(x, y, size, size, fill=(20, 22, 27), r=8)
        cx, cy, k = x + size / 2, y + size * .56, size * .3
        top = [(cx, cy - k), (cx + k, cy - k / 2), (cx, cy), (cx - k, cy - k / 2)]
        left = [(cx - k, cy - k / 2), (cx, cy), (cx, cy + k * .9), (cx - k, cy + k * .4)]
        right = [(cx, cy), (cx + k, cy - k / 2), (cx + k, cy + k * .4), (cx, cy + k * .9)]
        self.poly(top, tuple(min(255, int(v * 1.0)) for v in hue))
        self.poly(left, tuple(int(v * .62) for v in hue))
        self.poly(right, tuple(int(v * .8) for v in hue))

    # ---- blocos reutilizados ----
    def statusbar(self, chip, chip_color):
        self.text(10, 7, "SK1", font("b", 12))
        cw = font("s", 10).getlength(chip) / S + 16
        self.box(42, 5, cw, 17, fill=tuple(int(v * .22) for v in chip_color), r=8.5)
        self.circle(50, 13.5, 3, fill=chip_color)
        self.text(57, 8.5, chip, font("s", 10), fill=chip_color)
        self.ic_wifi(352, 9, 14, MUTED)
        self.text(364, 8, "192.168.1.100", font("m", 10), fill=MUTED)
        self.text(470, 8, "14:32", font("s", 10), fill=TEXT, anchor="ra")

    def button(self, x, y, w, h, icon, label, color=None, fill=PANEL):
        self.box(x, y, w, h, fill=fill)
        getattr(self, "ic_" + icon)(x + w / 2, y + h * .4, 20, color or self.a)
        self.text(x + w / 2, y + h - 18, label, font("m", 11), fill=TEXT, anchor="ma")


def page_inicio(a):
    p = Page(a)
    p.statusbar("Pronta", OK)
    for x, icon, label, cur, tgt, col in ((8, "nozzle", "Bico", "215", "215", HOT),
                                          (244, "bed", "Mesa", "60", "60", HOT)):
        p.box(x, 30, 228, 118)
        getattr(p, "ic_" + icon)(x + 22, 52, 20, col)
        p.text(x + 40, 45, label, font("m", 12), fill=MUTED)
        p.text(x + 14, 70, f"{cur}°", font("b", 44))
        p.text(x + 214, 82, f"alvo {tgt}°", font("m", 11), fill=MUTED, anchor="ra")
        p.bar(x + 14, 128, 200, 6, 1.0, col)
    labels = (("play", "Imprimir"), ("move", "Mover"), ("thermo", "Temperatura"), ("menu", "Menu"))
    bw = (W - 16 - 3 * 8) / 4
    for k, (icon, label) in enumerate(labels):
        p.button(8 + k * (bw + 8), 156, bw, 108, icon, label)
    return p


def page_imprimindo(a):
    p = Page(a)
    p.statusbar("Imprimindo", a)
    p.thumb(8, 30, 116, a)
    x0 = 132
    p.text(x0, 31, "Suporte_celular_PETG.gcode", font("s", 12))
    p.text(472, 51, "62%", font("b", 22), fill=a, anchor="ra")
    p.bar(x0, 60, 280, 8, .62, a)
    cells = (("clock", "Restante", "1h 24m", "fim 15:56"), ("layers", "Camada", "45/210", "Z 9,00 mm"),
             ("speed", "Velocidade", "100%", "180 mm/s"))
    cw = (W - x0 - 8 - 2 * 6) / 3
    for k, (icon, label, val, sub) in enumerate(cells):
        x = x0 + k * (cw + 6)
        p.box(x, 76, cw, 70)
        getattr(p, "ic_" + icon)(x + 15, 92, 14, MUTED)
        p.text(x + 27, 86, label, font("m", 10), fill=MUTED)
        p.text(x + 10, 102, val, font("b", 19))
        p.text(x + 10, 128, sub, font("m", 10), fill=MUTED)
    for x, icon, label, cur, tgt in ((8, "nozzle", "Bico", "215°", "/215°"),
                                     (244, "bed", "Mesa", "60°", "/60°")):
        p.box(x, 154, 228, 50)
        getattr(p, "ic_" + icon)(x + 22, 179, 20, HOT)
        p.text(x + 40, 162, label, font("m", 10), fill=MUTED)
        p.text(x + 40, 173, cur, font("b", 22))
        p.text(x + 40 + font("b", 22).getlength(cur) / S + 3, 182, tgt, font("m", 12), fill=MUTED)
        p.text(x + 214, 175, "vent. 100%" if icon == "nozzle" else "aquecida", font("m", 11),
               fill=MUTED, anchor="ra")
    btns = (("pause", "Pausar", a, PANEL), ("tune", "Ajustes", a, PANEL),
            ("light", "Luz", a, PANEL), ("stop", "Cancelar", DANGER, (52, 24, 27)))
    bw = (W - 16 - 3 * 8) / 4
    for k, (icon, label, col, fill) in enumerate(btns):
        p.box(8 + k * (bw + 8), 212, bw, 52, fill=fill)
        getattr(p, "ic_" + icon)(8 + k * (bw + 8) + 22, 238, 16, col)
        p.text(8 + k * (bw + 8) + 38, 231, label, font("s", 12),
               fill=col if col == DANGER else TEXT)
    return p


def page_arquivos(a):
    p = Page(a)
    p.ic_back(18, 15, 14, TEXT)
    p.text(32, 7, "Arquivos", font("b", 13))
    p.text(470, 8, "43 arquivos", font("m", 10), fill=MUTED, anchor="ra")
    rows = (("Suporte_celular_PETG", "1h 24m", "PETG", "4,2 m", (34, 199, 184)),
            ("LeafLampv2_PETG", "2h 46m", "PETG", "9,8 m", (180, 120, 255)),
            ("Manto_PLA", "6h 45m", "PLA", "21,3 m", (255, 138, 61)),
            ("Cube_PLA", "10m 12s", "PLA", "0,6 m", (92, 170, 255)))
    for k, (name, t, mat, fil, hue) in enumerate(rows):
        y = 30 + k * 60
        p.box(8, y, 452, 54, fill=PANEL if k else PANEL2, outline=a if k == 0 else None)
        p.thumb(13, y + 4, 46, hue)
        p.text(68, y + 10, name, font("s", 13))
        p.text(68, y + 31, f"{t}  ·  {mat}  ·  {fil}", font("m", 10), fill=MUTED)
        p.ic_chev(446, y + 27, 18, MUTED)
    p.box(466, 30, 6, 234, fill=PANEL, r=3)
    p.box(466, 30, 6, 60, fill=MUTED, r=3)
    return p


def topbar(p, title, right=None):
    p.ic_back(18, 15, 14, TEXT)
    p.text(32, 7, title, font("b", 13))
    if right:
        p.text(470, 8, right, font("m", 10), fill=MUTED, anchor="ra")


def page_menu(a):
    p = Page(a)
    topbar(p, "Menu", "Pronta  ·  192.168.1.100")
    tiles = (("spool", "Filamento", "carregar / descarregar"),
             ("level", "Calibração", "Z-tilt, malha, z-offset"),
             ("fan", "Ventoinhas", "peça, lateral, filtro"),
             ("light", "Luz", "ligada"),
             ("wifi", "Rede", "IoT  ·  sinal bom"),
             ("bolt", "Macros", "CLEAN_NOZZLE, ..."),
             ("power", "Motores", "desligar motores"),
             ("gear", "Sistema", "versões, reiniciar"))
    tw, th = (W - 16 - 3 * 8) / 4, 112
    for k, (icon, label, sub) in enumerate(tiles):
        x, y = 8 + (k % 4) * (tw + 8), 30 + (k // 4) * (th + 8)
        p.box(x, y, tw, th)
        getattr(p, "ic_" + icon)(x + tw / 2, y + 38, 24, a)
        p.text(x + tw / 2, y + 66, label, font("s", 12), anchor="ma")
        p.text(x + tw / 2, y + 86, sub, font("r", 8.5), fill=MUTED, anchor="ma")
    return p


def page_ajustes(a):
    p = Page(a)
    topbar(p, "Ajustes", "Imprimindo  ·  camada 45/210")
    # --- altura do bico (z-offset), em destaque ---
    p.box(8, 30, 248, 234, outline=a)
    p.ic_nozzle_z(30, 52, 18, a)
    p.text(50, 40, "Altura do bico", font("s", 13))
    p.text(50, 57, "z-offset ao vivo", font("r", 9.5), fill=MUTED)
    p.text(132, 82, "+0,050", font("b", 34), anchor="ma")
    p.text(132, 124, "mm  (salvo: 1,094)", font("m", 10), fill=MUTED, anchor="ma")
    for x, icon, label in ((18, "minus", "Baixar"), (140, "plus", "Subir")):
        p.box(x, 146, 106, 56, fill=PANEL2)
        getattr(p, "ic_" + icon)(x + 30, 174, 22, a)
        p.text(x + 52, 166, label, font("s", 12))
    p.text(18, 213, "Passo", font("m", 10), fill=MUTED)
    steps = ("0,01", "0,025", "0,05", "0,1")
    sw = (228 - 3 * 6) / 4
    for k, s in enumerate(steps):
        x = 18 + k * (sw + 6)
        sel = k == 1
        p.box(x, 228, sw, 26, fill=a if sel else PANEL2, r=8)
        p.text(x + sw / 2, 234, s, font("s", 11), fill=BG if sel else TEXT, anchor="ma")
    # --- demais ajustes ---
    rows = (("speed", "Velocidade", "100%"), ("spool", "Fluxo", "100%"), ("fan", "Ventoinha", "100%"))
    for k, (icon, label, val) in enumerate(rows):
        y = 30 + k * 64
        p.box(264, y, 208, 58)
        getattr(p, "ic_" + icon)(282, y + 29, 16, a)
        p.text(296, y + 12, label, font("m", 10), fill=MUTED)
        p.text(296, y + 26, val, font("b", 18))
        for bx, icon2 in ((374, "minus"), (422, "plus")):
            p.box(bx, y + 9, 42, 40, fill=PANEL2, r=8)
            getattr(p, "ic_" + icon2)(bx + 21, y + 29, 16, TEXT)
    p.box(264, 222, 208, 42, fill=(20, 46, 44))
    p.text(368, 230, "Salvar altura", font("s", 12), fill=a, anchor="ma")
    p.text(368, 246, "disponível ao fim da impressão", font("r", 8.5), fill=MUTED, anchor="ma")
    return p


def main():
    os.makedirs(OUT, exist_ok=True)
    a = ACCENTS["ciano"]
    shots = [Image.open(page_menu(a).save(os.path.join(OUT, "ciano-menu.png"))),
             Image.open(page_ajustes(a).save(os.path.join(OUT, "ciano-ajustes.png")))]
    scale, pad = 2, 24
    sheet = Image.new("RGB", (2 * W * scale + 3 * pad, H * scale + 2 * pad + 30), (40, 42, 48))
    d = ImageDraw.Draw(sheet)
    for k, im in enumerate(shots):
        x = pad + k * (W * scale + pad)
        sheet.paste(im.resize((W * scale, H * scale), Image.LANCZOS), (x, pad + 30))
        d.text((x, pad - 4), ("Menu (ociosa)", "Ajustes (imprimindo)")[k], font=font("s", 6), fill=TEXT)
    sheet.save(os.path.join(OUT, "prancha-ciano-menu-ajustes.png"))
    print(os.path.join(OUT, "prancha-ciano-menu-ajustes.png"))


def main_v1():
    os.makedirs(OUT, exist_ok=True)
    pages = (("inicio", page_inicio), ("imprimindo", page_imprimindo), ("arquivos", page_arquivos))
    for name, color in ACCENTS.items():
        shots = []
        for pname, fn in pages:
            shots.append(Image.open(fn(color).save(os.path.join(OUT, f"{name}-{pname}.png"))))
        # prancha: 3 páginas lado a lado, ampliadas 2x, com moldura
        scale, pad = 2, 24
        sheet = Image.new("RGB", (3 * W * scale + 4 * pad, H * scale + 2 * pad + 30), (40, 42, 48))
        d = ImageDraw.Draw(sheet)
        for k, im in enumerate(shots):
            x = pad + k * (W * scale + pad)
            sheet.paste(im.resize((W * scale, H * scale), Image.LANCZOS), (x, pad + 30))
            d.text((x, pad - 4), ("Início", "Imprimindo", "Arquivos")[k], font=font("s", 6), fill=TEXT)
        sheet.save(os.path.join(OUT, f"prancha-{name}.png"))
        print(os.path.join(OUT, f"prancha-{name}.png"))


if __name__ == "__main__":
    main()
