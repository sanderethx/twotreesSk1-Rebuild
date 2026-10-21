#!/usr/bin/env python3
"""Teste do desenho pela serial na página Início (textos com xstr, botão com xpic, toque com sendxy).

Uso (programa da tela parado): python3 tjc_teste_desenho.py [--port /dev/ttyS1] [--segundos 30]
Mostra os textos de exemplo e, durante N segundos, acende o botão tocado e imprime as coordenadas.
"""
import argparse
import time

import serial

END = b"\xff\xff\xff"
TEXTO, APAGADO, OK, QUENTE, PAINEL2, PAINEL = 61277, 36020, 16049, 64329, 8485, 6375
BOTOES = [(8 + k * 118, 156, 110, 108) for k in range(4)]
NOMES = ("Imprimir", "Mover", "Temperatura", "Menu")
# status que aparecem na pílula (texto, cor RGB565)
STATUS = (("Pronta", 16049), ("Imprimindo", 9783), ("Aquecendo", 64329), ("Pausada", 65063),
          ("Concluída", 16049), ("Cancelada", 36020), ("Erro", 57929), ("Iniciando", 36020))


def cmd(s, c):
    s.write(c.encode("utf-8") + END)


def xstr(s, x, y, w, h, font, cor, xcen, txt):
    # xstr x,y,w,h,fonte,cor,fundo,xcen,ycen,sta(0=recorte da imagem do fundo),texto
    cmd(s, f'xstr {x},{y},{w},{h},{font},{cor},0,{xcen},1,0,"{txt}"')


def desenha(s):
    cmd(s, "page 0")
    time.sleep(0.1)
    xstr(s, 111, 6, 112, 16, 0, OK, 1, "● Pronta")
    xstr(s, 316, 6, 106, 16, 0, APAGADO, 0, "192.168.1.100")  # pior caso
    xstr(s, 432, 6, 40, 16, 0, TEXTO, 2, time.strftime("%H:%M"))
    for x, cur, alvo in ((8, "215°", "alvo 215°"), (244, "60°", "alvo 60°")):
        xstr(s, x + 14, 64, 150, 56, 1, TEXTO, 0, cur)
        xstr(s, x + 114, 98, 100, 16, 0, APAGADO, 2, alvo)
        cmd(s, f"fill {x + 14},128,200,6,{QUENTE}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", default="/dev/ttyS1")
    ap.add_argument("--segundos", type=int, default=30)
    ap.add_argument("--status", action="store_true", help="alterna os status na pílula, com linha no centro")
    a = ap.parse_args()
    with serial.Serial(a.port, 9600, timeout=0.05) as s:
        # o projeto novo inicia a 9600; "baud=" vale até desligar. Esperar a
        # tela trocar antes de mudar a porta (sem isso os comandos se perdem).
        s.write(END + b"baud=115200" + END)
        s.flush()
        time.sleep(0.6)
        s.baudrate = 115200
        cmd(s, "bkcmd=3")
        cmd(s, "sendxy=1")
        desenha(s)
        if a.status:
            t0 = time.time()
            while time.time() - t0 < a.segundos:
                for txt, cor in STATUS:
                    xstr(s, 111, 6, 112, 16, 0, cor, 1, "● " + txt)
                    cmd(s, "fill 167,0,1,4,63488")      # marcas do centro da pílula, acima e abaixo
                    cmd(s, "fill 167,24,1,5,63488")
                    print(txt, flush=True)
                    time.sleep(4)
            return
        time.sleep(0.3)
        print("respostas:", s.read(256).hex(" "))
        buf, t0 = b"", time.time()
        while time.time() - t0 < a.segundos:
            buf += s.read(64)
            while END in buf:
                msg, buf = buf.split(END, 1)
                if len(msg) == 6 and msg[0] == 0x67:      # toque: 67 xH xL yH yL estado
                    x, y, ev = msg[1] << 8 | msg[2], msg[3] << 8 | msg[4], msg[5]
                    for k, (bx, by, bw, bh) in enumerate(BOTOES):
                        if bx <= x < bx + bw and by <= y < by + bh:
                            # xpic x,y,w,h,x_origem,y_origem,imagem: pressionado = imagem 1, solto = 0
                            cmd(s, f"xpic {bx},{by},{bw},{bh},{bx},{by},{1 if ev else 0}")
                            print(f"toque {'aperta' if ev else 'solta'} ({x},{y}) -> {NOMES[k]}", flush=True)
                            break
                    else:
                        print(f"toque ({x},{y}) estado {ev}", flush=True)
                elif msg:
                    print("msg:", msg.hex(" "), flush=True)


if __name__ == "__main__":
    main()
