#!/usr/bin/env python3
"""Teste do gerador da retomada (retomada/sk1_retomada.py) sem impressora.

Gera G-codes falsos (estilo Orca), corta no meio e confere o RETOMAR_ gerado:
ponto livre (contorno do cabeçote e viga do X), mesa descida antes do home, ventoinhas da SK1, byte exato.
Uso: python3 tests/teste_retomada.py
"""
import json
import os
import subprocess
import sys
import tempfile

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, "retomada"))
import sk1_retomada as R  # noqa: E402

# Dados da SK1 (config/sk1/*.cfg)
MAQ = dict(
    z_offset=1.565, sonda_off=(-8.9, 25.2), home_sonda=(128 - 8.9, 128 + 25.2),
    limites=((0, 0), (256, 256)), zmax=256, fade=(1.0, 10.0), perfis={},
    area_sonda=((6.1, 30.2), (242.1, 251)),
)
falhas = 0


def confere(cond, msg):
    global falhas
    print(("  OK    " if cond else "  FALHA ") + msg)
    falhas += 0 if cond else 1


def gcode(caminho, x0, y0, x1, y1, camadas):
    """Caixa de (x0,y0)-(x1,y1) com `camadas` de 0,2 mm; devolve o byte do início da camada do meio."""
    meio = None
    with open(caminho, "w", newline="\n") as f:
        f.write("; gerado pelo teste\n")
        f.write(f"EXCLUDE_OBJECT_DEFINE NAME=caixa CENTER={(x0+x1)/2:g},{(y0+y1)/2:g} "
                f"POLYGON=[[{x0},{y0}],[{x1},{y0}],[{x1},{y1}],[{x0},{y1}]]\n")
        f.write("SET_PRINT_STATS_INFO TOTAL_LAYER_COUNT=%d\n" % camadas)
        f.write("START_PRINT BED=60 EXTRUDER=220 MATERIAL=PETG ETAPAS=1\n")
        f.write("G90\nM83\nM106 P3 S115\nSET_FAN_SPEED FAN=Filter_fan SPEED=0.45\n")
        for c in range(1, camadas + 1):
            z = c * 0.2
            if c == camadas // 2:
                f.flush()
                meio = f.tell()
            f.write(f";LAYER_CHANGE\n;Z:{z:.1f}\nSET_PRINT_STATS_INFO CURRENT_LAYER={c}\n")
            f.write(f"G1 Z{z:.2f} F600\nEXCLUDE_OBJECT_START NAME=caixa\n")
            if c == 3:
                f.write("M106 S200\nM106 P2 S128\n")
            f.write(f"G1 X{x0} Y{y0} F12000\nG1 X{x1} Y{y0} E1.2 F3000\nG1 X{x1} Y{y1} E1.2\n"
                    f"G1 X{x0} Y{y1} E1.2\nG1 X{x0} Y{y0} E1.2\nG1 E-0.8 F2400\n")
            f.write("EXCLUDE_OBJECT_END NAME=caixa\n")
        f.write("END_PRINT\n")
    return meio


def caso(nome, caixa, camadas, espera):
    print(f"## {nome}")
    with tempfile.TemporaryDirectory() as d:
        arq = os.path.join(d, "peca.gcode")
        pos = gcode(arq, *caixa, camadas)
        z0 = espera.get("z_max", camadas * 0.1)    # posição física (PAUSE desce a mesa)
        est = dict(arquivo=arq, posicao=pos, z_max=z0, alvo_bico=220, alvo_mesa=60,
                   ventilador=200 / 255, lateral=0.5, filtro=0.45, offset_z=0.0)
        try:
            destino, info = R.gera(est, MAQ, saida_dir=d)
        except RuntimeError as e:
            confere(espera.get("erro") and espera["erro"] in str(e), f"erro: {e}")
            return
        txt = open(destino, encoding="utf-8").read()
        bdest, borig = open(destino, "rb").read(), open(arq, "rb").read()
        cab = R.origem_de(destino)
        confere(cab and cab[1] == pos and bdest[cab[2]:] == borig[pos:], "continua do byte exato")
        bx, by = info["ponto"]["bico"]
        confere(info["ponto"]["folga"] >= R.MARGEM, f"ponto livre X{bx} Y{by} (folga {info['ponto']['folga']:.0f})")
        confere("SET_FAN_SPEED FAN=Side_fan SPEED=0.50" in txt
                and "SET_FAN_SPEED FAN=Filter_fan SPEED=0.45" in txt, "ventoinhas lateral e filtro")
        confere("M106 S200" in txt, "ventoinha da peça")
        z_ini = f"SET_KINEMATIC_POSITION Z={z0:.3f}"
        confere(txt.index(z_ini) < txt.index("G1 Z") < txt.index("G28 X Y") < txt.index("PROBE"),
                "desce a mesa a partir da altura da peça antes do home de X/Y")
        # o homing_override zera o Z e desce 5 mm: a altura tem de ser informada de novo
        linhas = txt.splitlines()
        i28 = linhas.index("G28 X Y")
        sobe = float(next(l for l in linhas if l.startswith("G1 Z")).split()[1][1:]) - z0
        confere(linhas[i28 + 1] == f"SET_KINEMATIC_POSITION Z={z0 + sobe + R.HOMING_DESCE:.3f}"
                and linhas.index(linhas[i28 + 1]) < linhas.index("PROBE SAMPLES=1"),
                "reinforma o Z depois do G28 X Y (set_position_z: 0 + 5 mm)")
        confere("Z_TILT" not in txt and "SET_TMC_CURRENT" not in txt, "sem Z_TILT (a mesa não cai)")
        confere("BED_MESH_CLEAR" in txt and "EXCLUDE_OBJECT_START NAME=caixa" in txt, "malha limpa, objeto ativo")
        if "y_min" in espera:
            confere(by >= espera["y_min"], f"bico em Y >= {espera['y_min']}")
        if espera.get("igual_sem_pausa"):
            _, sem = R.gera(dict(est, z_max=camadas * 0.1), MAQ, saida_dir=d)
            confere(sem["ponto"] == info["ponto"], "altura da peça pelo que extrudou: mesmo ponto que sem a pausa")


caso("peça baixa à direita", (180, 90, 200, 110), 40, dict())
caso("peça baixa no centro", (100, 100, 150, 150), 40, dict())
caso("peça baixa no canto da frente", (20, 20, 60, 60), 40, dict())
caso("peça alta no centro", (100, 90, 150, 140), 400, dict())
caso("peça alta no fundo", (100, 150, 150, 190), 400, dict())
caso("peça alta na frente", (60, 10, 200, 60), 400, dict(y_min=60 + 35))
# travou na pausa: a mesa desceu 40 mm, mas a peça tem só 40 mm (abaixo da viga do X);
# com a altura tirada do z_max (80 mm) a viga "bateria" e não haveria ponto livre
caso("peça de 40 mm ocupando todo o Y, travou na pausa", (100, 10, 150, 236), 400, dict(z_max=80.0, igual_sem_pausa=True))
caso("peça cobrindo a mesa", (10, 10, 246, 246), 40, dict(erro="sem ponto livre"))
print("FALHAS:", falhas)
sys.exit(1 if falhas else 0)
