#!/usr/bin/env python3
"""Gera um teste de primeira camada: quadrados de 30 x 30 mm (uma camada) nos
cantos da área medida pela malha, no centro e na faixa da frente (Y < 30) que
o sensor não alcança. Mesmas condições do perfil do Orca (0,2 mm, 0,45 mm de
largura, fluxo 1,03, PLA 230 °C, mesa 55 °C).

Uso: primeira_camada.py SAIDA.gcode [--cantos]
     --cantos: só os cantos da faixa da frente (Y < 32) e o centro; purga na frente
               (X 40-130, PURGE=front), longe dos cantos
"""
import math
import sys

ALTURA, LARGURA, FLUXO, FIL = 0.2, 0.45, 1.03, 1.75
LADO, VEL, VIAGEM = 30, 50, 200
QUADRADOS = {                     # nome: centro (mm)
    "frente_fora": (128, 16),     # faixa sem medição (Y < 30)
    "frente_esq": (30, 48),
    "frente_dir": (222, 48),
    "centro": (128, 140),
    "fundo_esq": (30, 232),
    "fundo_dir": (222, 232),
}
CANTOS = {                        # faixa da frente sem medição, onde apareceram escamas
    "canto_frente_esq": (20, 17),
    "canto_frente_dir": (236, 17),
    "centro": (128, 140),
}
E_MM = LARGURA * ALTURA / (math.pi * (FIL / 2) ** 2) * FLUXO


def linha(x, y):
    return f"G1 X{x:.3f} Y{y:.3f} E{E_MM * math.dist(linha.pos, (x, y)):.5f}"


def vai(x, y):
    linha.pos = (x, y)
    return f"G1 E-0.4 F2400\nG0 Z{ALTURA + 0.4:.2f}\nG0 X{x:.3f} Y{y:.3f} F{VIAGEM * 60}\nG0 Z{ALTURA:.2f}\nG1 E0.4 F2400"


def quadrado(nome, cx, cy):
    m = LADO / 2
    x0, y0, x1, y1 = cx - m, cy - m, cx + m, cy + m
    g = [f"EXCLUDE_OBJECT_START NAME={nome}", vai(x0, y0), f"G1 F{VEL * 60}"]
    for x, y in ((x1, y0), (x1, y1), (x0, y1), (x0, y0)):          # perímetro
        g.append(linha(x, y)); linha.pos = (x, y)
    a = LARGURA
    xs, xe = x0 + a, x1 - a
    y, ida = y0 + a, True
    g.append(vai(xs, y)); g.append(f"G1 F{VEL * 60}")
    while y <= y1 - a + 1e-6:                                     # preenchimento em zigue-zague
        alvo = xe if ida else xs
        g.append(linha(alvo, y)); linha.pos = (alvo, y)
        y2 = y + a
        if y2 <= y1 - a + 1e-6:
            g.append(linha(alvo, y2)); linha.pos = (alvo, y2)
        y, ida = y2, not ida
    g.append(f"EXCLUDE_OBJECT_END NAME={nome}")
    return g


def main():
    global QUADRADOS
    purga = ""
    if "--cantos" in sys.argv:
        QUADRADOS, purga = CANTOS, " PURGE=front"   # a adaptativa cairia no canto esquerdo
    g = ["; teste de primeira camada SK1 (tests/primeira_camada.py)"]
    for n, (cx, cy) in QUADRADOS.items():
        m = LADO / 2
        g.append(f"EXCLUDE_OBJECT_DEFINE NAME={n} CENTER={cx},{cy} POLYGON=[[{cx - m},{cy - m}],"
                 f"[{cx + m},{cy - m}],[{cx + m},{cy + m}],[{cx - m},{cy + m}]]")
    g += ["SET_PRINT_STATS_INFO TOTAL_LAYER_COUNT=1",
          f"START_PRINT BED=55 EXTRUDER=230 MATERIAL=PLA ETAPAS=1{purga}",
          "_INICIO_MESA", "_INICIO_HOME", "_INICIO_MALHA", "_INICIO_BICO", "_INICIO_FIM",
          "SET_PRINT_STATS_INFO CURRENT_LAYER=1", "G90", "M83", "M107"]
    for n, (cx, cy) in QUADRADOS.items():
        g += quadrado(n, cx, cy)
    g.append("END_PRINT")
    with open(sys.argv[1], "w", newline="\n") as fh:
        fh.write("\n".join(g) + "\n")


if __name__ == "__main__":
    main()
