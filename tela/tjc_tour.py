#!/usr/bin/env python3
"""Mostra todas as páginas do layout.json na tela, com os textos de exemplo.

Desenha do mesmo jeito que o cliente final: pic (fundo), xpic (selecionados),
fill (barras e sinal) e xstr (textos). Programa da tela parado.
Uso: python3 tjc_tour.py [layout.json] [--segundos 6] [--pagina nome]
"""
import argparse
import json
import os
import time

import serial

END = b"\xff\xff\xff"


def cmd(s, c):
    s.write(c.encode("utf-8") + END)


def abre(port):
    s = serial.Serial(port, 9600, timeout=0.05)
    s.write(END + b"baud=115200" + END)     # o projeto inicia a 9600; vale até desligar
    s.flush()
    time.sleep(0.6)
    s.baudrate = 115200
    cmd(s, "bkcmd=2")                       # a tela só responde quando um comando falha
    return s


def desenha(s, lay, nome):
    pg = lay["paginas"][nome]
    cmd(s, f"pic 0,0,{pg['fundo']}")
    for b in pg["botoes"]:
        if b["sel"]:
            cmd(s, f"xpic {b['x']},{b['y']},{b['w']},{b['h']},{b['x']},{b['y']},{pg['press']}")
    for b in pg["barras"]:
        cmd(s, f"fill {b['x']},{b['y']},{b['w']},{b['h']},{b['fundo']}")
        if b["h"] > b["w"]:
            cmd(s, f"fill {b['x']},{b['y']},{b['w']},{round(b['h'] * b['frac'])},{b['cor']}")
        else:
            cmd(s, f"fill {b['x']},{b['y']},{round(b['w'] * b['frac'])},{b['h']},{b['cor']}")
    for g in pg["sinais"]:
        for k in range(4):
            h = 4 + k * 3
            cor = lay["cores"]["ciano"] if k < 3 else lay["cores"]["linha"]
            cmd(s, f"fill {g['x'] + k * 5},{g['y'] + 14 - h},3,{h},{cor}")
    al = {"esq": 0, "centro": 1, "dir": 2}
    sel = {b["n"] for b in pg["botoes"] if b["sel"]}
    for t in pg["textos"]:
        if not t["ex"]:
            continue
        # xstr com sta=0 recorta o fundo da imagem indicada no lugar da cor de fundo
        img = pg["press"] if t["botao"] in sel else pg["fundo"]
        txt = t["ex"].replace("\\", "\\\\").replace('"', '\\"')
        cmd(s, f'xstr {t["x"]},{t["y"]},{t["w"]},{t["h"]},{t["f"]},{t["cor"]},{img},{al[t["al"]]},1,0,"{txt}"')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("layout", nargs="?", default=os.path.join(os.path.dirname(__file__), "layout.json"))
    ap.add_argument("--port", default="/dev/ttyS1")
    ap.add_argument("--segundos", type=float, default=6)
    ap.add_argument("--pagina")
    a = ap.parse_args()
    lay = json.load(open(a.layout, encoding="utf-8"))
    with abre(a.port) as s:
        for nome in [a.pagina] if a.pagina else lay["paginas"]:
            print(nome, flush=True)
            desenha(s, lay, nome)
            time.sleep(a.segundos)
        erros = s.read(4096)
        if erros:
            print("respostas da tela:", erros.hex(" "))


if __name__ == "__main__":
    main()
