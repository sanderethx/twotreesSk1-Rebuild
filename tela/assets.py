#!/usr/bin/env python3
"""Imagens finais da tela nova e o layout usado pelo cliente Python.

A tela só guarda imagens e fontes. O cliente desenha tudo que muda pela serial:
  - fundo da página:    pic 0,0,<imagem fundo>
  - textos:             xstr (sta=0 recorta o fundo, então o texto não deixa rastro)
  - botão pressionado ou selecionado: xpic recortando a mesma área da imagem "press"
  - barras:             fill (trilho e progresso)
  - toque:              sendxy=1 -> 0x67 x y estado; o cliente decide qual botão foi
Não há componentes no editor; só imagens (na ordem dos números) e 4 fontes.

Saída em PASTA_SAIDA:
  NN-<pagina>-fundo.png / NN-<pagina>-press.png   imagens, NN = id na tela
  NN-extras.png                                    variações de botões (ex.: Retomar)
  previa/<pagina>.png e previa/prancha.png         conferência com textos de exemplo
  layout.json                                      posições de tudo, para o cliente
  fonteN-caracteres.txt                            caracteres de cada fonte

Uso: assets.py PASTA_FONTES_INTER PASTA_SAIDA
"""
import json
import math
import os
import sys

from PIL import Image

import esboco as e
from esboco import BG, DANGER, HOT, LINE, MUTED, OK, PANEL, PANEL2, TEXT, H, W, Page

e.FONTS = sys.argv[1] if len(sys.argv) > 1 else "fontes"
OUT = sys.argv[2] if len(sys.argv) > 2 else "build/imagens"
A = e.ACCENTS["ciano"]
AMARELO = (255, 196, 61)
VERMELHO_ESCURO = (52, 24, 27)
CIANO_ESCURO = (20, 46, 44)

BASE = (" !\"#$%&'()*+,-./0123456789:;<=>?@ABCDEFGHIJKLMNOPQRSTUVWXYZ[\\]^_`"
        "abcdefghijklmnopqrstuvwxyz{|}~ÁÀÂÃÉÊÍÓÔÕÚÜÇáàâãéêíóôõúüç°●•·…×–—")
NUMEROS = "0123456789-+.,:%° /"

# Fontes geradas no editor (altura em pixels). O gerador da TJC desenha a fonte
# com a altura da célula = ascendente + descendente; no Inter isso é 1,21 em.
FONTES = {
    0: dict(nome="Inter Medium", altura=16, peso="m", arquivo="inter16", chars=BASE,
            uso="textos pequenos"),
    1: dict(nome="Inter + 加粗", altura=56, peso="b", arquivo="inter56", chars=NUMEROS,
            uso="temperaturas do Início"),
    2: dict(nome="Inter + 加粗", altura=24, peso="b", arquivo="inter24", chars=BASE,
            uso="valores e nomes"),
    3: dict(nome="Inter + 加粗", altura=40, peso="b", arquivo="inter40", chars=NUMEROS,
            uso="temperaturas e altura do bico"),
}
EM = 1.21
MINUSCULAS = []          # textos fixos que começam com minúscula (o gerador avisa)


def rgb565(c):
    r, g, b = c
    return ((r >> 3) << 11) | ((g >> 2) << 5) | (b >> 3)


def mix(c1, c2, k):
    return tuple(int(a + (b - a) * k) for a, b in zip(c1, c2))


def tela_font(fid):
    f = FONTES[fid]
    return e.font(f["peso"], f["altura"] / EM)


def largura(fid, txt):
    return tela_font(fid).getlength(txt) / e.S


def cor_press(fill):
    """Estado pressionado/selecionado: preenchimento e borda."""
    if fill == A:
        return mix(A, (255, 255, 255), .3), (255, 255, 255)
    if fill in (VERMELHO_ESCURO, DANGER):
        return mix(VERMELHO_ESCURO, DANGER, .45), DANGER
    return mix(fill if fill != BG else PANEL, A, .22), A


class P(Page):
    """Página que desenha a parte fixa e registra o que o cliente desenha."""

    def __init__(self, nome, press=False):
        super().__init__(A)
        self.nome, self.press = nome, press
        self.textos, self.botoes, self.barras, self.minis, self.sinais = [], [], [], [], []

    # ---- partes dinâmicas ----
    def t(self, n, x, y, w, h, f, cor, al, ex):
        self.textos.append(dict(n=n, x=round(x), y=round(y), w=round(w), h=h, f=f, cor=cor, al=al, ex=ex))

    def b(self, n, x, y, w, h, fill=PANEL, r=10, outline=None, sel=False):
        """Botão: desenha o fundo (normal ou pressionado); o conteúdo vem depois."""
        if self.press:
            pf, po = cor_press(fill)
            self.box(x, y, w, h, fill=pf, r=r, outline=po)
        else:
            self.box(x, y, w, h, fill=fill, r=r, outline=outline)
        # área que o xpic recorta: cobre todo o desenho (coordenadas fracionárias e a
        # borda de 1 px em x+w e y+h), senão a borda do selecionado sai cortada
        x0, y0 = math.floor(x), math.floor(y)
        self.botoes.append(dict(n=n, x=x0, y=y0, w=math.ceil(x + w) + 1 - x0, h=math.ceil(y + h) + 1 - y0, sel=sel))

    def barra(self, n, x, y, w, h, cor, frac):
        self.barras.append(dict(n=n, x=round(x), y=round(y), w=round(w), h=round(h), cor=cor, fundo=PANEL2,
                                frac=frac))

    def mini(self, n, x, y, lado, comp):
        """Miniatura do arquivo: o espaço fica com um cubo genérico até o cliente desenhar."""
        self.box(x, y, lado, lado, fill=(20, 22, 27), r=8)
        self.thumb(x + lado * .1, y + lado * .1, lado * .8, LINE)
        # o decodificador JPG da TJC só funciona com lados múltiplos de 16 (46 e 116 saíam
        # listrados; 176 ok): o componente usa o múltiplo de 16 mais próximo, centrado no slot
        cl = int(round(lado / 16) * 16)
        cx, cy = round(x + (lado - cl) / 2), round(y + (lado - cl) / 2)
        self.minis.append(dict(n=n, x=round(x), y=round(y), w=round(lado), h=round(lado), comp=comp,
                               cx=cx, cy=cy, cl=cl))

    def sinal(self, n, x, y):
        self.sinais.append(dict(n=n, x=round(x), y=round(y)))

    def label(self, x, y, s, peso, tam, fill=TEXT, anchor="la"):
        if s[:1].islower():
            MINUSCULAS.append(f"{self.nome}: '{s}'")
        self.text(x, y, s, e.font(peso, tam), fill=fill, anchor=anchor)

    # ---- blocos ----
    def statusbar(self):
        f = e.font("b", 12)
        self.text(10, 14, "SanderEthx SK1", f, anchor="lm")
        px = round(10 + f.getlength("SanderEthx SK1") / e.S + 8)
        self.box(px, 4, 112, 20, fill=PANEL2, r=10)
        self.box(290, 4, 136, 20, fill=PANEL2, r=10)
        self.ic_wifi(305, 14 - .08 * 16, 16, MUTED)
        self.t("status", px, 6, 112, 16, 0, OK, "centro", "● Pronta")
        self.t("ip", 316, 6, 106, 16, 0, MUTED, "esq", "192.168.1.100")
        self.t("hora", 432, 6, 40, 16, 0, TEXT, "dir", "14:32")

    def topo(self, titulo, info=None, titulo_dinamico=False):
        """Topo das páginas internas: botão voltar + título + informação à direita."""
        f = e.font("b", 13)
        tw = 200 if titulo_dinamico else f.getlength(titulo) / e.S
        self.b("voltar", 2, 2, 38 + tw, 24, fill=BG, r=12)
        self.ic_back(18, 14, 14, TEXT)
        if titulo_dinamico:
            self.t("titulo", 32, 6, tw, 16, 0, TEXT, "esq", titulo)
        else:
            self.text(32, 14, titulo, f, anchor="lm")
        if info:
            self.t("info", 250, 6, 222, 16, 0, MUTED, "dir", info)

    def icone(self, nome, cx, cy, t, c):
        getattr(self, "ic_" + nome)(cx, cy, t, c)

    def menos_mais(self, prefixo, xs, y, w, h, cor=TEXT, fill=PANEL2, t=16):
        for bx, ic in zip(xs, ("minus", "plus")):
            self.b(f"{prefixo}_{'menos' if ic == 'minus' else 'mais'}", bx, y, w, h, fill=fill, r=8)
            self.icone(ic, bx + w / 2, y + h / 2, t, cor)

    def chips(self, prefixo, x, y, w, itens, sel, h=28):
        cw = (w - (len(itens) - 1) * 6) / len(itens)
        for k, s in enumerate(itens):
            cx = x + k * (cw + 6)
            self.b(f"{prefixo}{k}", cx, y, cw, h, fill=PANEL2, r=8, sel=k == sel)
            self.label(cx + cw / 2, y + h / 2, s, "s", 10.5, anchor="mm")


# ---------------------------------------------------------------- páginas

def inicio(p):
    p.statusbar()
    for x, icon, label, n in ((8, "nozzle", "Bico", "bico"), (244, "bed", "Mesa", "mesa")):
        p.b("card_" + n, x, 30, 228, 118)
        p.icone(icon, x + 22, 52, 20, HOT)
        p.label(x + 40, 45, label, "m", 12, fill=MUTED)
        p.t(n, x + 14, 64, 116, 56, 1, TEXT, "esq", "215°" if n == "bico" else "60°")
        p.t(n + "_alvo", x + 132, 98, 82, 16, 0, MUTED, "dir", "Alvo 215°" if n == "bico" else "Alvo 60°")
        p.barra(n + "_barra", x + 14, 128, 200, 6, HOT, 1.0)
    bw = (W - 16 - 3 * 8) / 4
    for k, (n, icon, label) in enumerate((("imprimir", "play", "Imprimir"), ("mover", "move", "Mover"),
                                          ("temperatura", "thermo", "Temperatura"), ("menu", "menu", "Menu"))):
        x = 8 + k * (bw + 8)
        p.b(n, x, 156, bw, 108)
        p.icone(icon, x + bw / 2, 156 + 108 * .4, 20, A)
        p.label(x + bw / 2, 156 + 108 - 18, label, "m", 11, anchor="ma")


def botao_pausa(p, x, y, w, h, retomar=False):
    icon, label = ("play", "Retomar") if retomar else ("pause", "Pausar")
    p.icone(icon, x + 22, y + 26, 16, A)
    p.label(x + 38, y + 26, label, "s", 12, anchor="lm")


def imprimindo(p):
    p.statusbar()
    p.mini("mini", 8, 30, 116, "ep0")
    x0 = 132
    p.t("arquivo", x0, 32, 280, 16, 0, TEXT, "esq", "Suporte_celular_PETG.gcode")
    p.t("pct", 416, 52, 56, 24, 2, A, "dir", "62%")
    p.barra("progresso", x0, 60, 276, 8, A, .62)
    cw = (W - x0 - 8 - 2 * 6) / 3
    for k, (n, icon, label, val, sub) in enumerate((("restante", "clock", "Restante", "1h 24m", "Fim 15:56"),
                                                    ("camada", "layers", "Camada", "45/210", "Z 9,00 mm"),
                                                    ("veloc", "speed", "Velocidade", "100%", "180 mm/s"))):
        x = x0 + k * (cw + 6)
        p.box(x, 76, cw, 70)
        p.icone(icon, x + 15, 90, 14, MUTED)
        p.label(x + 27, 90, label, "m", 10, fill=MUTED, anchor="lm")
        p.t(n, x + 10, 99, cw - 14, 24, 2, TEXT, "esq", val)
        p.t(n + "_sub", x + 10, 124, cw - 14, 16, 0, MUTED, "esq", sub)
    for x, icon, label, n, cur, alvo, info in ((8, "nozzle", "Bico", "bico", "215°", "/215°", "Vent. 100%"),
                                               (244, "bed", "Mesa", "mesa", "60°", "/60°", "Aquecida")):
        p.b("card_" + n, x, 154, 228, 50)
        p.icone(icon, x + 22, 179, 20, HOT)
        p.label(x + 40, 157, label, "m", 10, fill=MUTED)
        p.t(n, x + 40, 172, 58, 24, 2, TEXT, "esq", cur)
        p.t(n + "_alvo", x + 98, 178, 48, 16, 0, MUTED, "esq", alvo)
        p.t(n + "_info", x + 146, 178, 74, 16, 0, MUTED, "dir", info)
    bw = (W - 16 - 3 * 8) / 4
    for k, (n, icon, label, col, fill) in enumerate((("pausar", "pause", "Pausar", A, PANEL),
                                                     ("ajustes", "tune", "Ajustes", A, PANEL),
                                                     ("luz", "light", "Luz", A, PANEL),
                                                     ("cancelar", "stop", "Cancelar", DANGER, VERMELHO_ESCURO))):
        x = 8 + k * (bw + 8)
        p.b(n, x, 212, bw, 52, fill=fill)
        if n == "pausar":
            botao_pausa(p, x, 212, bw, 52)
        else:
            p.icone(icon, x + 22, 238, 16, col)
            p.label(x + 38, 238, label, "s", 12, fill=col if col == DANGER else TEXT, anchor="lm")


def arquivos(p):
    p.topo("Arquivos", "43 arquivos")
    exemplos = (("Suporte_celular_PETG", "1h 24m  ·  PETG  ·  4,2 m"), ("LeafLampv2_PETG", "2h 46m  ·  PETG  ·  9,8 m"),
                ("Manto_PLA", "6h 45m  ·  PLA  ·  21,3 m"), ("Cube_PLA", "10m 12s  ·  PLA  ·  0,6 m"))
    for k, (nome, det) in enumerate(exemplos):
        y = 30 + k * 60
        p.b(f"linha{k}", 8, y, 452, 54)
        p.mini(f"mini{k}", 13, y + 4, 46, f"ep{2 + k}")
        p.t(f"nome{k}", 68, y + 9, 360, 16, 0, TEXT, "esq", nome)
        p.t(f"det{k}", 68, y + 29, 360, 16, 0, MUTED, "esq", det)
        p.ic_chev(446, y + 27, 18, MUTED)
    p.barra("rolagem", 466, 30, 6, 234, MUTED, .25)


def confirmar(p):
    p.topo("Imprimir?")
    p.mini("mini", 8, 30, 176, "ep1")
    p.t("nome", 196, 30, 276, 24, 2, TEXT, "esq", "Suporte_celular_PETG")
    for k, (n, lab, val) in enumerate((("tempo", "Tempo estimado", "1h 24m"), ("filamento", "Filamento", "PETG · 4,2 m · 12 g"),
                                       ("altura", "Altura", "38,4 mm · 210 camadas"),
                                       ("fatiador", "Fatiador", "OrcaSlicer"))):
        y = 62 + k * 37
        p.label(196, y, lab, "m", 9.5, fill=MUTED)
        p.t(n, 196, y + 13, 276, 16, 0, TEXT, "esq", val)
    p.b("voltar2", 8, 214, 176, 50, fill=PANEL2)
    p.label(96, 239, "Voltar", "s", 13, anchor="mm")
    p.b("imprimir", 192, 214, 280, 50, fill=A)
    p.ic_play(300, 239, 18, BG)
    p.label(318, 239, "Imprimir", "b", 14, fill=BG, anchor="lm")


def menu(p):
    p.topo("Menu", "Pronta  ·  192.168.1.100")
    tiles = (("filamento", "spool", "Filamento", "Carregar / Descarregar"),
             ("calibracao", "level", "Calibração", "Z-tilt, malha, z-offset"),
             ("ventoinhas", "fan", "Ventoinhas", "Peça, lateral, filtro"),
             ("luz", "light", "Luz", "Ligar / Desligar"),
             ("rede", "wifi", "Rede", "Wi-Fi e IP"),
             ("macros", "bolt", "Macros", "Comandos prontos"),
             ("motores", "motor_off", "Motores", "Desligar motores"),
             ("sistema", "gear", "Sistema", "Versões, reiniciar"))
    tw, th = (W - 16 - 3 * 8) / 4, 112
    for k, (n, icon, label, sub) in enumerate(tiles):
        x, y = 8 + (k % 4) * (tw + 8), 30 + (k // 4) * (th + 8)
        p.b(n, x, y, tw, th, sel=n == "luz")
        p.icone(icon, x + tw / 2, y + 38, 24, A)
        p.label(x + tw / 2, y + 66, label, "s", 12, anchor="ma")
        p.label(x + tw / 2, y + 86, sub, "r", 8.5, fill=MUTED, anchor="ma")


def linha_ajuste(p, n, icon, label, y, val, x=264, w=208, h=58):
    p.box(x, y, w, h)
    p.icone(icon, x + 18, y + h / 2, 16, A)
    p.label(x + 32, y + 12, label, "m", 10, fill=MUTED)
    p.t(n, x + 32, y + 26, 76, 24, 2, TEXT, "esq", val)
    p.menos_mais(n, (x + w - 98, x + w - 50), y + 9, 42, 40)


def ajustes(p):
    p.topo("Ajustes", "Imprimindo  ·  camada 45/210")
    p.box(8, 30, 248, 234, outline=A)
    p.ic_nozzle_z(30, 52, 18, A)
    p.label(50, 40, "Altura do bico", "s", 13)
    p.label(50, 57, "Z-offset ao vivo", "r", 9.5, fill=MUTED)
    p.t("zoffset", 18, 78, 228, 40, 3, TEXT, "centro", "+0,050")
    p.t("zsalvo", 18, 122, 228, 16, 0, MUTED, "centro", "Salvo: 1,094 mm")
    for x, icon, label, n in ((18, "minus", "Baixar", "z_baixar"), (140, "plus", "Subir", "z_subir")):
        p.b(n, x, 146, 106, 56, fill=PANEL2)
        p.icone(icon, x + 30, 174, 22, A)
        p.label(x + 52, 174, label, "s", 12, anchor="lm")
    p.label(18, 213, "Passo", "m", 10, fill=MUTED)
    p.chips("passo", 18, 228, 228, ("0,01", "0,025", "0,05", "0,1"), 1, h=26)
    for k, (n, icon, label, val) in enumerate((("velocidade", "speed", "Velocidade", "100%"),
                                               ("fluxo", "spool", "Fluxo", "100%"),
                                               ("ventoinha", "fan", "Ventoinha", "100%"))):
        linha_ajuste(p, n, icon, label, 30 + k * 64, val)
    p.b("salvar_z", 264, 222, 208, 42, fill=CIANO_ESCURO)
    p.label(368, 236, "Salvar altura", "s", 12, fill=A, anchor="mm")
    p.label(368, 252, "Disponível ao fim da impressão", "r", 8.5, fill=MUTED, anchor="mm")


def temperaturas(p):
    p.topo("Temperaturas", "Pronta")
    for x, icon, label, n, cur, alvo in ((8, "nozzle", "Bico", "bico", "23°", "200°"),
                                         (244, "bed", "Mesa", "mesa", "25°", "60°")):
        p.box(x, 30, 228, 132)
        p.icone(icon, x + 22, 50, 18, HOT)
        p.label(x + 40, 43, label, "m", 12, fill=MUTED)
        p.t(n, x + 14, 62, 150, 40, 3, TEXT, "esq", cur)
        p.label(x + 214, 82, "Atual", "m", 10, fill=MUTED, anchor="rm")
        p.box(x + 10, 110, 208, 42, fill=PANEL2, r=8)
        p.label(x + 20, 115, "Alvo", "m", 9.5, fill=MUTED)
        p.t(n + "_alvo", x + 20, 127, 100, 24, 2, TEXT, "esq", alvo)
        p.menos_mais(n + "_alvo", (x + 128, x + 172), 114, 38, 34, cor=A, fill=PANEL, t=14)
    p.label(8, 172, "Predefinições", "m", 10, fill=MUTED)
    bw = (W - 16 - 3 * 8) / 4
    for k, (n, name, val) in enumerate((("pla", "PLA", "200° / 60°"), ("petg", "PETG", "240° / 80°"),
                                        ("abs", "ABS", "250° / 100°"), ("desligar", "Desligar", "0° / 0°"))):
        x = 8 + k * (bw + 8)
        off = n == "desligar"
        p.b(n, x, 188, bw, 76, fill=VERMELHO_ESCURO if off else PANEL)
        p.label(x + bw / 2, 214, name, "b", 15, fill=DANGER if off else TEXT, anchor="mm")
        p.label(x + bw / 2, 240, val, "m", 10, fill=MUTED, anchor="mm")


def mover(p):
    p.topo("Mover", "X 128,0   Y 128,0   Z 10,00")
    cx, cy, k = 92, 138, 52
    p.box(8, 30, 168, 216)
    for n, dx, dy, lab in (("y_mais", 0, -1, "Y+"), ("y_menos", 0, 1, "Y−"), ("x_menos", -1, 0, "X−"),
                           ("x_mais", 1, 0, "X+")):
        bx, by = cx + dx * k - 24, cy + dy * k - 24
        p.b(n, bx, by, 48, 48, fill=PANEL2, r=10)
        p.label(bx + 24, by + 24, lab, "b", 13, anchor="mm")
    p.b("home_xy", cx - 24, cy - 24, 48, 48, fill=CIANO_ESCURO, r=24)
    p.label(cx, cy - 4, "XY", "s", 10, fill=A, anchor="mm")
    p.label(cx, cy + 9, "Home", "r", 8, fill=A, anchor="mm")
    p.box(184, 30, 82, 216)
    p.b("z_mais", 194, 40, 62, 72, fill=PANEL2, r=10)
    p.label(225, 70, "Z+", "b", 15, anchor="mm")
    p.label(225, 90, "Sobe", "r", 8.5, fill=MUTED, anchor="mm")
    p.b("z_menos", 194, 164, 62, 72, fill=PANEL2, r=10)
    p.label(225, 194, "Z−", "b", 15, anchor="mm")
    p.label(225, 214, "Desce", "r", 8.5, fill=MUTED, anchor="mm")
    p.t("z", 186, 130, 78, 16, 0, TEXT, "centro", "10,00")
    p.label(274, 30, "Passo (mm)", "m", 10, fill=MUTED)
    p.chips("passo", 274, 46, 198, ("0,1", "1", "10", "50"), 2)
    for i, (n, ic, lab) in enumerate((("home_tudo", "move", "Home tudo"), ("home_z", "level", "Home Z"),
                                      ("motores", "motor_off", "Desligar motores"))):
        y = 86 + i * 54
        p.b(n, 274, y, 198, 46)
        p.icone(ic, 296, y + 23, 18, A)
        p.label(316, y + 23, lab, "s", 12, anchor="lm")
    p.label(8, 252, "Velocidade XY 100 mm/s  ·  Z 10 mm/s", "r", 8.5, fill=MUTED)


def filamento(p):
    p.topo("Filamento", "Sensor: filamento presente")
    p.box(8, 30, 464, 66)
    p.ic_nozzle(30, 63, 22, HOT)
    p.label(50, 38, "Temperatura do bico", "m", 10, fill=MUTED)
    p.t("bico", 50, 52, 170, 24, 2, TEXT, "esq", "238° / 240°")
    p.barra("bico_barra", 50, 82, 160, 5, HOT, .97)
    p.chips("material", 230, 46, 232, ("PLA 200°", "PETG 240°", "ABS 250°"), 1, h=34)
    for x, n, ic, lab, sub in ((8, "carregar", "spool", "Carregar", "Aquece, empurra 20 mm e purga"),
                               (244, "descarregar", "back", "Descarregar", "Aquece, purga e recolhe 70 mm")):
        p.b(n, x, 104, 228, 98)
        p.icone(ic, x + 34, 153, 30, A)
        p.label(x + 66, 146, lab, "b", 17, anchor="ls")
        p.label(x + 66, 162, sub, "r", 9, fill=MUTED)
    p.label(8, 212, "Extrusão manual", "m", 10, fill=MUTED)
    p.chips("extrudar", 8, 228, 300, ("−20 mm", "−10 mm", "+10 mm", "+20 mm"), -1, h=36)
    p.b("sensor", 316, 228, 156, 36, fill=PANEL2, r=8)
    p.t("sensor_txt", 320, 238, 148, 16, 0, OK, "centro", "Sensor: ligado")


def calibracao(p):
    p.topo("Calibração", "Pronta")
    tiles = (("z_tilt", "level", "Nivelar Z", "3 motores (Z_TILT)", "Aplicado"),
             ("malha", "menu", "Malha da mesa", "BED_MESH", "6×6 · 0,197 mm"),
             ("zoffset", "nozzle_z", "Z-offset", "Assistente com papel", "1,094 mm"),
             ("shaper", "speed", "Input shaper", "Acelerômetro", "X 74 Hz · Y 53 Hz"),
             ("pid_bico", "nozzle", "PID do bico", "A 200°", "Calibrado"),
             ("pid_mesa", "bed", "PID da mesa", "A 60°", "Calibrado"))
    tw, th = (W - 16 - 2 * 8) / 3, 113
    for k, (n, ic, lab, sub, st) in enumerate(tiles):
        x, y = 8 + (k % 3) * (tw + 8), 30 + (k // 3) * (th + 8)
        p.b(n, x, y, tw, th)
        p.icone(ic, x + 24, y + 26, 14 if ic == "nozzle_z" else 20, A)
        p.label(x + 44, y + 15, lab, "s", 12.5)
        p.label(x + 44, y + 33, sub, "r", 9, fill=MUTED)
        p.box(x + 10, y + 74, tw - 20, 28, fill=PANEL2, r=8)
        p.t(n + "_st", x + 12, y + 80, tw - 24, 16, 0, OK if "Aplicado" in st or "Calibrado" in st else TEXT, "centro", st)


def rede(p):
    p.topo("Rede", "IP 192.168.1.100")
    exemplos = (("IoT", "Conectada", OK), ("GUESTS", "Protegida", MUTED), ("Vizinho_5G", "Protegida", MUTED),
                ("Rede_aberta", "Aberta", MUTED))
    for k, (nome, st, cor) in enumerate(exemplos):
        y = 30 + k * 50
        p.b(f"rede{k}", 8, y, 380, 44, sel=k == 0)
        p.sinal(f"sinal{k}", 20, y + 15)
        p.t(f"nome{k}", 50, y + 6, 330, 16, 0, TEXT, "esq", nome)
        p.t(f"st{k}", 50, y + 24, 330, 16, 0, cor, "esq", st)
    p.b("buscar", 396, 30, 76, 94)
    p.ic_level(434, 62, 22, A)
    p.label(434, 100, "Buscar", "s", 11, anchor="mm")
    p.b("outra", 396, 130, 76, 94)
    p.ic_wifi(434, 160, 22, A)
    p.label(434, 200, "Outra", "s", 11, anchor="mm")
    p.t("cabo", 8, 230, 464, 16, 0, MUTED, "esq", "Cabo de rede: conectado (192.168.1.50)")
    p.label(8, 254, "Ao conectar, a rede fica salva e é usada depois de reiniciar.", "r", 9, fill=MUTED, anchor="lm")


TECLAS = ("qwertyuiop", "asdfghjkl", "zxcvbnm")


def teclado(p):
    p.topo('Senha de "GUESTS"', titulo_dinamico=True)
    p.box(8, 30, 380, 36, fill=PANEL2, r=8, outline=A)
    p.t("senha", 18, 36, 360, 24, 2, TEXT, "esq", "••••••••")
    p.b("conectar", 394, 30, 78, 36, fill=A, r=8)
    p.label(433, 48, "Conectar", "s", 10.5, fill=BG, anchor="mm")
    kw, kh = 42.4, 40
    for r, keys in enumerate(TECLAS):
        off = (10 - len(keys)) * (kw + 4.2) / 2
        for c, ch in enumerate(keys):
            x, y = 8 + off + c * (kw + 4.2), 74 + r * (kh + 6)
            p.b(f"k{r}{c}", x, y, kw, kh, r=6)
            p.t(f"t{r}{c}", x + 2, y + 8, kw - 4, 24, 2, TEXT, "centro", ch)
    y = 74 + 3 * (kh + 6)
    for n, x, w, lab in (("shift", 8, 70, "⇧"), ("modo", 82, 70, None), ("espaco", 156, 214, "Espaço"),
                         ("apagar", 374, 98, None)):
        p.b(n, x, y, w, kh, fill=PANEL2, r=6)
        if n == "apagar":
            ic_backspace(p, x + w / 2, y + kh / 2, 26, TEXT)
        elif lab:
            p.text(x + w / 2, y + kh / 2, lab, e.font("m", 11) if lab != "⇧" else e.font("m", 16), anchor="mm")
        else:
            p.t("modo_txt", x + 4, y + 12, w - 8, 16, 0, TEXT, "centro", "123")


def ic_backspace(p, cx, cy, t, c):
    """Tecla apagar: etiqueta com ponta à esquerda e um X dentro."""
    w, h = t, t * .66
    pts = [(cx - w * .5, cy), (cx - w * .22, cy - h / 2), (cx + w * .5, cy - h / 2),
           (cx + w * .5, cy + h / 2), (cx - w * .22, cy + h / 2), (cx - w * .5, cy)]
    p.line(pts, c, w=1.8)
    xc, k = cx + w * .1, h * .22
    p.line([(xc - k, cy - k), (xc + k, cy + k)], c, w=1.8)
    p.line([(xc - k, cy + k), (xc + k, cy - k)], c, w=1.8)


def sistema(p):
    p.topo("Sistema", "Ligada há 3 h 12 min")
    info = (("klipper", "Klipper", "v0.13.0-809"), ("moonraker", "Moonraker", "v0.11.0"),
            ("voyager", "Voyager UI", "v0.38.78"), ("tela", "Tela", "SanderEthx SK1 - Tela v1.0"),
            ("so", "Sistema", "Armbian 26.11 · Debian 13"), ("temps", "Processadores", "RK3328 · STM32F401 · RP2040"))
    p.box(8, 30, 284, 234)
    for k, (n, lab, val) in enumerate(info):
        y = 38 + k * 37
        p.label(20, y, lab, "m", 10, fill=MUTED)
        p.t(n, 20, y + 13, 266, 16, 0, TEXT, "esq", val)
    for k, (n, ic, lab, col, fill) in enumerate((("reiniciar_klipper", "level", "Reiniciar Klipper", TEXT, PANEL),
                                                 ("reiniciar_firmware", "bolt", "Reiniciar firmware", TEXT, PANEL),
                                                 ("reiniciar_host", "gear", "Reiniciar impressora", TEXT, PANEL),
                                                 ("desligar", "power", "Desligar", DANGER, VERMELHO_ESCURO))):
        y = 30 + k * 60
        p.b(n, 300, y, 172, 54, fill=fill)
        p.icone(ic, 322, y + 27, 18, col if col == DANGER else A)
        p.label(342, y + 27, lab, "s", 11, fill=col, anchor="lm")


def ventoinhas(p):
    p.topo("Ventoinhas", "O G-code pode mudar ao imprimir")
    for k, (n, label, sub, val) in enumerate((("peca", "Peça", "Resfriamento do bico (M106)", "100%"),
                                              ("lateral", "Lateral", "Side_fan", "0%"),
                                              ("filtro", "Filtro", "Filter_fan", "0%"))):
        y = 30 + k * 64
        p.box(8, y, 464, 58)
        p.ic_fan(30, y + 29, 22, A)
        p.label(52, y + 12, label, "s", 12.5)
        p.label(52, y + 32, sub, "r", 9, fill=MUTED)
        p.t(n, 224, y + 17, 70, 24, 2, TEXT, "dir", val)
        for j, (sn, lab) in enumerate((("desl", "0%"), ("menos", None), ("mais", None), ("max", "100%"))):
            bx = 304 + j * 42
            p.b(f"{n}_{sn}", bx, y + 9, 38, 40, fill=PANEL2, r=8)
            if lab:
                p.label(bx + 19, y + 29, lab, "s", 9.5 if lab == "100%" else 10.5, anchor="mm")
            else:
                p.icone("minus" if sn == "menos" else "plus", bx + 19, y + 29, 14, TEXT)
    p.b("desligar_todas", 8, 224, 464, 40, fill=VERMELHO_ESCURO)
    p.label(240, 244, "Desligar todas", "s", 12, fill=DANGER, anchor="mm")


def macros(p):
    p.topo("Macros", "1/2  ·  deslize para ver mais")
    exemplos = ("CLEAN_NOZZLE", "CALIBRAR_INPUT_SHAPER", "PARK_PRINT", "PRINTER_STATUS", "QUERY_ZOFFSET",
                "QUERY_SHAPER", "CASELIGHT_ON", "CASELIGHT_OFF")
    for k, m in enumerate(exemplos):
        x, y = 8 + (k % 2) * 236, 30 + (k // 2) * 59
        p.b(f"macro{k}", x, y, 228, 52)
        p.ic_bolt(x + 20, y + 26, 16, A)
        p.t(f"nome{k}", x + 36, y + 18, 186, 16, 0, TEXT, "esq", m)


def dialogo(p, base, titulo, corpo, botoes, cor):
    """Alerta sobre uma página escurecida: título fixo, texto e botões."""
    q = P(base.__name__)
    base(q)
    p.im = Image.blend(q.im, Image.new("RGB", q.im.size, (0, 0, 0)), .6)
    p.d = e.ImageDraw.Draw(p.im)
    p.box(40, 40, 400, 192, fill=PANEL, outline=cor)
    p.box(40, 40, 400, 6, fill=cor, r=3)
    p.label(240, 70, titulo, "b", 16, fill=cor, anchor="mm")
    for k, linha in enumerate(corpo):
        p.t(f"linha{k}", 52, 88 + k * 19, 376, 16, 0, TEXT, "centro", linha)
    bw = (360 - (len(botoes) - 1) * 10) / len(botoes)
    for k, (n, lab, fill, fg) in enumerate(botoes):
        x = 60 + k * (bw + 10)
        p.b(n, x, 172, bw, 44, fill=fill)
        p.label(x + bw / 2, 194, lab, "s", 12.5, fill=fg, anchor="mm")


def alerta_cancelar(p):
    dialogo(p, imprimindo, "Cancelar a impressão?",
            ("Suporte_celular_PETG · 62% concluído", "O cabeçote vai para o fundo e o aquecimento desliga.", "", ""),
            (("nao", "Continuar imprimindo", PANEL2, TEXT), ("sim", "Sim, cancelar", DANGER, TEXT)), DANGER)


def alerta_filamento(p):
    dialogo(p, imprimindo, "Fim de filamento",
            ("A impressão foi pausada na camada 45.", "Troque o filamento e toque em Retomar.", "", ""),
            (("carregar", "Carregar filamento", PANEL2, TEXT), ("retomar", "Retomar", A, BG)), (255, 170, 60))


def alerta_erro(p):
    dialogo(p, inicio, "Parada de emergência",
            ("O Klipper desligou os motores e o aquecimento.", "Motivo: o bico não aquece como esperado",
             "(Heater extruder not heating at expected rate)", ""),
            (("detalhes", "Ver detalhes", PANEL2, TEXT), ("reiniciar", "Reiniciar firmware", DANGER, TEXT)), DANGER)


PAGINAS = (("inicio", inicio), ("imprimindo", imprimindo), ("arquivos", arquivos), ("confirmar", confirmar),
           ("menu", menu), ("ajustes", ajustes), ("temperaturas", temperaturas), ("mover", mover),
           ("filamento", filamento), ("calibracao", calibracao), ("rede", rede), ("teclado", teclado),
           ("sistema", sistema), ("ventoinhas", ventoinhas), ("macros", macros),
           ("alerta_cancelar", alerta_cancelar), ("alerta_filamento", alerta_filamento), ("alerta_erro", alerta_erro))


def splash(p):
    """Tela de abertura: é a imagem da page0 no editor, aparece assim que a tela liga."""
    cx, cy = W / 2, 100
    for k in range(24, 0, -1):                     # brilho suave do ciano atrás do logo
        r = 30 + k * 9
        p.d.ellipse([(cx - r * 1.6) * e.S, (cy - r) * e.S, (cx + r * 1.6) * e.S, (cy + r) * e.S],
                    fill=mix(BG, A, .10 * (1 - k / 24) ** 1.5))
    impressora_corexy(p, cx, 66, 46)
    f = e.font("b", 34)
    w1, w2 = f.getlength("TT-") / e.S, f.getlength("SK1") / e.S
    x0 = cx - (w1 + w2) / 2
    p.text(x0, 146, "TT-", f, anchor="lm")
    p.text(x0 + w1, 146, "SK1", f, fill=A, anchor="lm")
    p.label(cx, 176, "Klipper  ·  Moonraker  ·  Voyager", "m", 10, fill=MUTED, anchor="mm")
    # a barra de carregamento é desenhada (animada) pelo cliente: não vai na imagem
    p.t("msg", 40, 216, 400, 16, 0, MUTED, "centro", "Iniciando…")
    p.label(12, 260, "By Sander Ethx", "s", 10, fill=mix(MUTED, A, .35), anchor="lm")


def impressora_corexy(p, cx, cy, s):
    """Impressora CoreXY isométrica: quadro, correias cruzadas no topo, pórtico com
    cabeçote, mesa com os 3 fusos do Z e uma peça sendo impressa (camada de cima quente)."""
    def iso(x, y, z):
        return cx + (x - y) * .866 * s, cy + (x + y) * .5 * s - z * s

    def seg(a, b, cor, w=1.6):
        p.line([iso(*a), iso(*b)], cor, w=w)

    def face(pts, cor):
        p.poly([iso(*q) for q in pts], cor)

    fraco, medio = mix(BG, A, .30), mix(BG, A, .62)
    # arestas do fundo (atrás de tudo)
    for a, b in (((0, 0, 0), (1, 0, 0)), ((0, 0, 0), (0, 1, 0)), ((0, 0, 0), (0, 0, 1))):
        seg(a, b, fraco, 1.3)
    # fusos do Z (3 motores, como na SK1) e a mesa
    zm = .30
    for fx, fy in ((.18, .2), (.82, .2), (.5, .85)):
        seg((fx, fy, 0), (fx, fy, .98), fraco, 1.2)
    face([(.06, .06, zm), (.94, .06, zm), (.94, .94, zm), (.06, .94, zm)], mix(BG, A, .16))
    for a, b in (((.06, .94, zm), (.94, .94, zm)), ((.94, .06, zm), (.94, .94, zm))):
        seg(a, b, medio, 1.4)
    # peça sendo impressa: camadas e a de cima ainda quente
    px, py, l, alt = .40, .46, .20, .22
    face([(px, py + l, zm), (px + l, py + l, zm), (px + l, py + l, zm + alt), (px, py + l, zm + alt)],
         mix(BG, A, .45))
    face([(px + l, py, zm), (px + l, py + l, zm), (px + l, py + l, zm + alt), (px + l, py, zm + alt)],
         mix(BG, A, .32))
    for k in range(1, 4):
        z = zm + alt * k / 4
        seg((px, py + l, z), (px + l, py + l, z), mix(BG, A, .25), 0.9)
        seg((px + l, py + l, z), (px + l, py, z), mix(BG, A, .2), 0.9)
    face([(px, py, zm + alt), (px + l, py, zm + alt), (px + l, py + l, zm + alt), (px, py + l, zm + alt)], HOT)
    # correias CoreXY: dois laços que se cruzam no topo
    for a, b in (((0.04, 0.04, 1), (0.96, 0.96, 1)), ((0.96, 0.04, 1), (0.04, 0.96, 1))):
        seg(a, b, mix(BG, AMARELO, .55), 1.1)
    # pórtico (eixo X) e o cabeçote com o bico sobre a peça
    gy = py + l / 2
    seg((0, gy, 1), (1, gy, 1), TEXT, 2.4)
    hx, hy = px + l / 2, gy
    face([(hx - .08, hy - .08, 1.02), (hx + .08, hy - .08, 1.02), (hx + .08, hy + .08, 1.02), (hx - .08, hy + .08, 1.02)], A)
    face([(hx - .08, hy + .08, 1.02), (hx + .08, hy + .08, 1.02), (hx + .08, hy + .08, .78), (hx - .08, hy + .08, .78)],
         mix(A, BG, .25))
    face([(hx + .08, hy - .08, 1.02), (hx + .08, hy + .08, 1.02), (hx + .08, hy + .08, .78), (hx + .08, hy - .08, .78)],
         mix(A, BG, .45))
    seg((hx, hy, .78), (hx, hy, zm + alt + .04), HOT, 2)
    # arestas da frente do quadro (por cima de tudo)
    for a, b in (((1, 0, 0), (1, 1, 0)), ((0, 1, 0), (1, 1, 0)), ((1, 0, 0), (1, 0, 1)), ((0, 1, 0), (0, 1, 1)),
                 ((1, 1, 0), (1, 1, 1)), ((0, 0, 1), (1, 0, 1)), ((0, 0, 1), (0, 1, 1)), ((1, 0, 1), (1, 1, 1)),
                 ((0, 1, 1), (1, 1, 1))):
        seg(a, b, A, 1.8)


def icone_splash(p, cx, cy, r):
    """Impressão 3D + engenharia reversa: peça impressa (cubo com camadas) sob uma lupa."""
    k = r * .62                                    # cubo isométrico
    top = [(cx, cy - k), (cx + k, cy - k / 2), (cx, cy), (cx - k, cy - k / 2)]
    p.poly(top, mix(BG, A, .55))
    p.poly([(cx - k, cy - k / 2), (cx, cy), (cx, cy + k), (cx - k, cy + k / 2)], mix(BG, A, .30))
    p.poly([(cx, cy), (cx + k, cy - k / 2), (cx + k, cy + k / 2), (cx, cy + k)], mix(BG, A, .42))
    for j in range(1, 5):                          # linhas de camada nas laterais
        dy = k * j / 5
        p.line([(cx - k, cy - k / 2 + dy), (cx, cy + dy)], BG, w=1.1)
        p.line([(cx, cy + dy), (cx + k, cy - k / 2 + dy)], BG, w=1.1)
    lx, ly, lr = cx + k * .75, cy + k * .55, r * .48   # lupa
    p.circle(lx, ly, lr + 2.5, fill=BG)
    p.circle(lx, ly, lr, fill=mix(BG, A, .18), outline=A, w=2.4)
    p.line([(lx - lr * .45, ly - lr * .15), (lx - lr * .1, ly - lr * .5)], A, w=1.6)   # brilho
    a = lr * .72
    p.line([(lx + a, ly + a), (lx + a + r * .42, ly + a + r * .42)], A, w=4)


def zoffset(p):
    """Assistente de z-offset com papel (PROBE_CALIBRATE / TESTZ / ACCEPT)."""
    p.topo("Z-offset com papel", "Bico sobre o centro da mesa")
    p.box(8, 30, 232, 234)
    p.ic_nozzle_z(30, 50, 16, A)
    p.label(48, 50, "Ajuste com papel", "s", 13, anchor="lm")
    for k, linha in enumerate(("1. Coloque uma folha sob o bico.", "2. Suba ou baixe até o papel",
                               "    raspar levemente ao puxar.", "3. Toque em Aceitar.")):
        p.label(20, 74 + k * 16, linha, "r", 9.5, fill=MUTED, anchor="lm")
    p.label(124, 148, "Z atual (mm)", "m", 10, fill=MUTED, anchor="mm")
    p.t("z", 18, 160, 212, 40, 3, TEXT, "centro", "1,094")
    p.t("zsalvo", 18, 206, 212, 16, 0, MUTED, "centro", "Salvo: 1,094 mm")
    p.t("msg", 18, 236, 212, 16, 0, MUTED, "centro", "Aguardando o probe…")
    for y, n, icon, label in ((30, "z_subir", "plus", "Subir"), (92, "z_baixar", "minus", "Baixar")):
        p.b(n, 248, y, 224, 56, fill=PANEL2)
        p.icone(icon, 290, y + 28, 22, A)
        p.label(314, y + 28, label, "s", 13, anchor="lm")
    p.label(248, 160, "Passo (mm)", "m", 10, fill=MUTED, anchor="lm")
    p.chips("passo", 248, 172, 224, ("0,01", "0,05", "0,1", "1"), 1, h=30)
    p.b("cancelar", 248, 212, 108, 52, fill=VERMELHO_ESCURO)
    p.label(302, 238, "Cancelar", "s", 12, fill=DANGER, anchor="mm")
    p.b("aceitar", 364, 212, 108, 52, fill=A)
    p.label(418, 238, "Aceitar", "b", 13, fill=BG, anchor="mm")


def alerta_z(p):
    """Depois da impressão (ou ao ligar): salvar o ajuste de altura feito durante a impressão."""
    dialogo(p, inicio, "Salvar altura do bico?",
            ("Durante a impressão o bico foi ajustado em +0,050 mm.", "Z-offset passa de 1,094 para 1,044 mm.",
             "Salvar reinicia o Klipper por alguns segundos.", ""),
            (("descartar", "Descartar", PANEL2, TEXT), ("salvar", "Salvar", A, BG)), A)


def alerta_retomar(p):
    """Ao ligar, depois de travamento/erro/queda de energia: o sk1-retomada gerou o RETOMAR_*."""
    dialogo(p, inicio, "Impressão interrompida",
            ("SantaSplit4_PETG_1h15m", "Parou na camada 54 de 134 (Z 10,80 mm).",
             "Confira se a peça está firme na mesa.", "Depois toque em Retomar impressão."),
            (("descartar", "Descartar", PANEL2, TEXT), ("retomar", "Retomar impressão", A, BG)), (255, 170, 60))


PAGINAS_EXTRAS = (("zoffset", zoffset), ("alerta_z", alerta_z), ("alerta_retomar", alerta_retomar))


def extras():
    """Imagem com variações de botões, recortadas com xpic (origem != destino)."""
    sprites = {}
    for press in (False, True):
        p = P("extras", press)
        bw = (W - 16 - 3 * 8) / 4
        p.b("retomar", 0, 0, bw, 52)
        botao_pausa(p, 0, 0, bw, 52, retomar=True)
        sprites[press] = p
    im = Image.new("RGB", (W * e.S, H * e.S), BG)
    im.paste(sprites[False].im.crop((0, 0, 112 * e.S, 54 * e.S)), (0, 0))
    im.paste(sprites[True].im.crop((0, 0, 112 * e.S, 54 * e.S)), (0, 60 * e.S))
    bw = round((W - 16 - 3 * 8) / 4)
    return im, {"retomar": dict(x=0, y=0, w=bw, h=52), "retomar_press": dict(x=0, y=60, w=bw, h=52)}


# ---------------------------------------------------------------- saída

def desenha_textos(p, textos):
    for c in textos:
        f = tela_font(c["f"])
        ax, x = {"esq": ("l", c["x"]), "centro": ("m", c["x"] + c["w"] / 2), "dir": ("r", c["x"] + c["w"])}[c["al"]]
        p.text(x, c["y"] + c["h"] / 2, c["ex"], f, fill=c["cor"], anchor=ax + "m")


def previa(fundo, press):
    p = P("previa")
    p.im = fundo.im.copy()
    p.d = e.ImageDraw.Draw(p.im)
    for b in fundo.botoes:
        if b["sel"]:
            box = tuple(v * e.S for v in (b["x"], b["y"], b["x"] + b["w"] + 1, b["y"] + b["h"] + 1))
            p.im.paste(press.im.crop(box), box[:2])
    for bar in fundo.barras:
        vertical = bar["h"] > bar["w"]
        p.box(bar["x"], bar["y"], bar["w"], bar["h"], fill=bar["fundo"], r=0)
        p.box(bar["x"], bar["y"], bar["w"] if vertical else bar["w"] * bar["frac"],
              bar["h"] * bar["frac"] if vertical else bar["h"], fill=bar["cor"], r=0)
    for s in fundo.sinais:
        for k in range(4):
            h = 4 + k * 3
            p.box(s["x"] + k * 5, s["y"] + 14 - h, 3, h, fill=A if k < 3 else LINE, r=0)
    desenha_textos(p, fundo.textos)
    return p


def checa(nome, textos):
    avisos = []
    # textos que se sobrepõem: redesenhar um apaga parte do outro
    for i, a in enumerate(textos):
        for b in textos[i + 1:]:
            if a["x"] < b["x"] + b["w"] and b["x"] < a["x"] + a["w"] and a["y"] < b["y"] + b["h"] and b["y"] < a["y"] + a["h"]:
                avisos.append(f"  {nome}: {a['n']} e {b['n']} se sobrepõem")
    for c in textos:
        w = largura(c["f"], c["ex"])
        if w > c["w"]:
            avisos.append(f"  {nome}.{c['n']}: '{c['ex']}' tem {w:.0f}px, cabe {c['w']}px")
        falta = set(c["ex"]) - set(FONTES[c["f"]]["chars"])
        if falta:
            avisos.append(f"  {nome}.{c['n']}: fonte {c['f']} não tem {''.join(sorted(falta))}")
    return avisos


def main():
    os.makedirs(os.path.join(OUT, "previa"), exist_ok=True)
    for fn in os.listdir(OUT):
        if fn.endswith(".png") or fn == "inicio.md":
            os.remove(os.path.join(OUT, fn))
    layout = {"tela": [W, H], "paginas": {}, "fontes": {}, "cores": {}}
    previas, avisos = [], []
    nomes = [f"{k}  {n}  (imagens {2 * k} e {2 * k + 1})" for k, (n, _) in enumerate(PAGINAS)]
    for k, (nome, fn) in enumerate(PAGINAS):
        fundo, press = P(nome), P(nome, press=True)
        fn(fundo)
        fn(press)
        fundo.save(os.path.join(OUT, f"{2 * k:02d}-{nome}-fundo.png"))
        press.save(os.path.join(OUT, f"{2 * k + 1:02d}-{nome}-press.png"))
        pv = previa(fundo, press)
        previas.append(Image.open(pv.save(os.path.join(OUT, "previa", f"{nome}.png"))))
        avisos += checa(nome, fundo.textos)

        # texto sobre um botão: quando o botão está pressionado ou selecionado, o
        # fundo do texto tem de ser recortado da imagem "press"
        for t in fundo.textos:
            cx, cy = t["x"] + t["w"] / 2, t["y"] + t["h"] / 2
            t["botao"] = next((b["n"] for b in fundo.botoes if b["x"] <= cx < b["x"] + b["w"]
                               and b["y"] <= cy < b["y"] + b["h"]), None)

        def cor(lst):
            return [dict(d, cor=rgb565(d["cor"]), **({"fundo": rgb565(d["fundo"])} if "fundo" in d else {}))
                    for d in lst]
        layout["paginas"][nome] = dict(fundo=2 * k, press=2 * k + 1, textos=cor(fundo.textos),
                                       botoes=fundo.botoes, barras=cor(fundo.barras), miniaturas=fundo.minis,
                                       sinais=fundo.sinais)
    im, sprites = extras()
    n_extras = 2 * len(PAGINAS)
    im.resize((W, H), Image.LANCZOS).save(os.path.join(OUT, f"{n_extras:02d}-extras.png"))
    layout["extras"] = dict(imagem=n_extras, sprites=sprites)
    # abertura: imagem logo após a extras, para não renumerar as outras
    sp = P("splash")
    splash(sp)
    sp.save(os.path.join(OUT, f"{n_extras + 1:02d}-splash.png"))
    previas.append(Image.open(previa(sp, sp).save(os.path.join(OUT, "previa", "splash.png"))))
    nomes.append(f"splash  (imagem {n_extras + 1}: pic da page0 no editor)")
    avisos += checa("splash", sp.textos)
    for t in sp.textos:
        t["botao"] = None
    layout["paginas"]["splash"] = dict(fundo=n_extras + 1, press=n_extras + 1, textos=cor(sp.textos), botoes=[],
                                       barras=[], miniaturas=[], sinais=[])
    # páginas acrescentadas depois: imagens no fim, para não renumerar as anteriores
    for k, (nome, fn) in enumerate(PAGINAS_EXTRAS):
        i = n_extras + 2 + 2 * k
        fundo, press = P(nome), P(nome, press=True)
        fn(fundo)
        fn(press)
        fundo.save(os.path.join(OUT, f"{i:02d}-{nome}-fundo.png"))
        press.save(os.path.join(OUT, f"{i + 1:02d}-{nome}-press.png"))
        previas.append(Image.open(previa(fundo, press).save(os.path.join(OUT, "previa", f"{nome}.png"))))
        nomes.append(f"{nome}  (imagens {i} e {i + 1})")
        avisos += checa(nome, fundo.textos)
        for t in fundo.textos:
            cx, cy = t["x"] + t["w"] / 2, t["y"] + t["h"] / 2
            t["botao"] = next((b["n"] for b in fundo.botoes if b["x"] <= cx < b["x"] + b["w"]
                               and b["y"] <= cy < b["y"] + b["h"]), None)
        layout["paginas"][nome] = dict(fundo=i, press=i + 1, textos=cor(fundo.textos), botoes=fundo.botoes,
                                       barras=cor(fundo.barras), miniaturas=fundo.minis, sinais=fundo.sinais)
    for fid, f in FONTES.items():
        fonte = tela_font(fid)
        layout["fontes"][fid] = dict(altura=f["altura"],
                                     larguras={ch: round(fonte.getlength(ch) / e.S, 2) for ch in f["chars"]})
        with open(os.path.join(OUT, f"fonte{fid}-caracteres.txt"), "w", encoding="utf-8") as fh:
            fh.write(f["chars"])
    layout["cores"] = {n: rgb565(c) for n, c in (("texto", TEXT), ("apagado", MUTED), ("ok", OK), ("quente", HOT),
                                                 ("ciano", A), ("perigo", DANGER), ("aviso", AMARELO),
                                                 ("painel", PANEL), ("painel2", PANEL2), ("fundo", BG),
                                                 ("linha", LINE))}
    with open(os.path.join(OUT, "layout.json"), "w", encoding="utf-8") as fh:
        json.dump(layout, fh, ensure_ascii=False, indent=1)
    # prancha para conferência: 3 colunas
    cols, pad = 3, 16
    rows = (len(previas) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * W + (cols + 1) * pad, rows * (H + 22) + (rows + 1) * pad), (40, 42, 48))
    d = e.ImageDraw.Draw(sheet)
    lab = e.font("s", 4.5)
    for k, im in enumerate(previas):
        x, y = pad + (k % cols) * (W + pad), pad + (k // cols) * (H + 22 + pad)
        rot = f"{k}  {PAGINAS[k][0]}  (imagens {2 * k} e {2 * k + 1})" if k < len(PAGINAS) else \
            f"splash  (imagem {n_extras + 1}: pic da page0 no editor)"
        d.text((x, y), rot, font=lab, fill=TEXT)
        sheet.paste(im, (x, y + 22))
    sheet.save(os.path.join(OUT, "previa", "prancha.png"))
    print(f"{len(PAGINAS) + len(PAGINAS_EXTRAS)} páginas + abertura, {n_extras + 2 + 2 * len(PAGINAS_EXTRAS)} imagens")
    avisos += sorted({f"  minúscula: {m}" for m in MINUSCULAS})
    avisos += [f"  minúscula: {p}.{t['n']}: '{t['ex']}'" for p, v in layout["paginas"].items()
               for t in v["textos"] if t["ex"][:1].islower() and p != "teclado"
               and t["n"] not in ("klipper", "moonraker", "voyager")]
    print("\n".join(avisos) if avisos else "todos os textos cabem")


if __name__ == "__main__":
    main()
