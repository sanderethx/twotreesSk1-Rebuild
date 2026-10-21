#!/usr/bin/env python3
"""Imagens finais e especificação de montagem das páginas da tela nova.

Cada página gera, em PASTA_SAIDA:
  <pagina>-fundo.png   imagem 0 da página: tudo que é fixo (sem textos que mudam)
  <pagina>-press.png   igual ao fundo, com os botões no estado pressionado
  <pagina>-previa.png  fundo + textos de exemplo nas fontes da tela (só para conferir)
  <pagina>.md          tabela de componentes para montar no USART HMI

Os componentes ficam em uma lista única (PAGINAS), usada tanto para desenhar a
prévia quanto para escrever a tabela; o cliente Python usa os mesmos nomes.

Uso: assets.py PASTA_FONTES_INTER PASTA_SAIDA
"""
import os
import sys

import esboco as e
from esboco import BG, HOT, LINE, MUTED, OK, PANEL, PANEL2, TEXT, W, Page

e.FONTS = sys.argv[1] if len(sys.argv) > 1 else "fontes"
OUT = sys.argv[2] if len(sys.argv) > 2 else "build/imagens"
A = e.ACCENTS["ciano"]

# Fontes geradas no editor (altura em pixels). O gerador da TJC desenha a fonte
# com a altura da célula = ascendente + descendente; no Inter isso é 1,21 em.
FONTES = {
    0: dict(nome="Inter Medium", altura=16, peso="m", uso="textos pequenos (status, IP, hora, alvo)",
            chars="ASCII + acentos + ° ●"),
    1: dict(nome="Inter Bold", altura=56, peso="b", uso="temperaturas grandes",
            chars="0123456789-.:%° (só esses)"),
}
EM = 1.21


def rgb565(c):
    r, g, b = c
    return ((r >> 3) << 11) | ((g >> 2) << 5) | (b >> 3)


def mix(c1, c2, k):
    return tuple(int(a + (b - a) * k) for a, b in zip(c1, c2))


def tela_font(fid):
    f = FONTES[fid]
    return e.font(f["peso"], f["altura"] / EM)


# ---- página Início ----

BW = (W - 16 - 3 * 8) / 4          # 110
BOTOES_INICIO = (("b0", "play", "Imprimir", "Arquivos"), ("b1", "move", "Mover", "Mover"),
                 ("b2", "thermo", "Temperatura", "Temperaturas"), ("b3", "menu", "Menu", "Menu"))


def inicio(press):
    p = Page(A)
    p.text(10, 7, "SK1", e.font("b", 12))
    p.box(42, 4, 110, 19, fill=PANEL2, r=9.5)          # pílula do status (t0 por cima)
    p.ic_wifi(322, 9, 14, MUTED)
    for x, icon, label in ((8, "nozzle", "Bico"), (244, "bed", "Mesa")):
        p.box(x, 30, 228, 118)
        getattr(p, "ic_" + icon)(x + 22, 52, 20, HOT)
        p.text(x + 40, 45, label, e.font("m", 12), fill=MUTED)
    for k, (_, icon, label, _) in enumerate(BOTOES_INICIO):
        x = 8 + k * (BW + 8)
        p.button(x, 156, BW, 108, icon, label, fill=mix(PANEL, A, .22) if press else PANEL)
        if press:
            p.box(x, 156, BW, 108, fill=None, outline=A)
    return p


def comps_inicio():
    c = [dict(n="t0", tipo="Text", x=46, y=5, w=102, h=16, f=0, cor=OK, al="centro", ex="● Pronta",
              obs="status; a cor muda (pronta/imprimindo/pausada/erro)"),
         dict(n="t1", tipo="Text", x=334, y=5, w=96, h=16, f=0, cor=MUTED, al="esq", ex="192.168.1.100",
              obs="IP (ou 'sem rede')"),
         dict(n="t2", tipo="Text", x=432, y=5, w=40, h=16, f=0, cor=TEXT, al="dir", ex="14:32", obs="hora")]
    for i, (x, cur, tgt, cor) in enumerate(((8, "215°", "alvo 215°", HOT), (244, "60°", "alvo 60°", HOT))):
        c += [dict(n=f"t{3 + 2 * i}", tipo="Text", x=x + 14, y=64, w=150, h=56, f=1, cor=TEXT, al="esq",
                   ex=cur, obs=("bico" if i == 0 else "mesa") + ": temperatura atual"),
              dict(n=f"t{4 + 2 * i}", tipo="Text", x=x + 114, y=98, w=100, h=16, f=0, cor=MUTED, al="dir",
                   ex=tgt, obs=("bico" if i == 0 else "mesa") + ": alvo (vazio = desligado)"),
              dict(n=f"j{i}", tipo="Progress bar", x=x + 14, y=128, w=200, h=6, cor=cor, frac=1.0,
                   obs="atual/alvo")]
    for k, (n, _, label, destino) in enumerate(BOTOES_INICIO):
        c.append(dict(n=n, tipo="Button", x=round(8 + k * (BW + 8)), y=156, w=round(BW), h=108,
                      obs=f"{label} → abre {destino}"))
    return c


PAGINAS = (("inicio", "Início", inicio, comps_inicio),)


# ---- saída ----

def previa(p, comps):
    for c in comps:
        if c["tipo"] == "Text":
            f = tela_font(c["f"])
            ax = {"esq": ("l", c["x"]), "centro": ("m", c["x"] + c["w"] / 2), "dir": ("r", c["x"] + c["w"])}[c["al"]]
            p.text(ax[1], c["y"] + c["h"] / 2, c["ex"], f, fill=c["cor"], anchor=ax[0] + "m")
        elif c["tipo"] == "Progress bar":
            p.box(c["x"], c["y"], c["w"], c["h"], fill=PANEL2, r=0)
            p.box(c["x"], c["y"], c["w"] * c["frac"], c["h"], fill=c["cor"], r=0)
    return p


def tabela(nome, titulo, comps):
    al = {"esq": "0 (esquerda)", "centro": "1 (centro)", "dir": "2 (direita)"}
    L = [f"# Página {titulo} (`{nome}`)", "",
         f"Imagens: `{nome}-fundo.png` (fundo) e `{nome}-press.png` (pressionado).", "",
         "| nome | tipo | x | y | w | h | fonte | pco (cor do texto) | xcen | exemplo / função |",
         "|---|---|---|---|---|---|---|---|---|---|"]
    for c in comps:
        if c["tipo"] == "Text":
            L.append(f"| {c['n']} | Text | {c['x']} | {c['y']} | {c['w']} | {c['h']} | {c['f']} | "
                     f"{rgb565(c['cor'])} | {al[c['al']]} | `{c['ex']}`: {c['obs']} |")
        elif c["tipo"] == "Progress bar":
            L.append(f"| {c['n']} | Progress bar | {c['x']} | {c['y']} | {c['w']} | {c['h']} | – | "
                     f"pco {rgb565(c['cor'])}, bco {rgb565(PANEL2)} | – | {c['obs']} |")
        else:
            L.append(f"| {c['n']} | Button | {c['x']} | {c['y']} | {c['w']} | {c['h']} | – | – | – | {c['obs']} |")
    return "\n".join(L) + "\n"


def main():
    os.makedirs(OUT, exist_ok=True)
    for nome, titulo, desenho, comps in PAGINAS:
        desenho(False).save(os.path.join(OUT, f"{nome}-fundo.png"))
        desenho(True).save(os.path.join(OUT, f"{nome}-press.png"))
        previa(desenho(False), comps()).save(os.path.join(OUT, f"{nome}-previa.png"))
        with open(os.path.join(OUT, f"{nome}.md"), "w", encoding="utf-8") as fh:
            fh.write(tabela(nome, titulo, comps()))
        print(nome)
    print("Fontes:", {k: (v["nome"], v["altura"]) for k, v in FONTES.items()})
    print("Cores RGB565: texto", rgb565(TEXT), "apagado", rgb565(MUTED), "ok", rgb565(OK),
          "quente", rgb565(HOT), "ciano", rgb565(A), "painel2", rgb565(PANEL2), "fundo", rgb565(BG),
          "linha", rgb565(LINE))


if __name__ == "__main__":
    main()
