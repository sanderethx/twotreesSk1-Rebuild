#!/usr/bin/env python3
"""sk1-retomada: continuar uma impressão depois de travamento, erro ou queda de energia.

Durante a impressão, a cada poucos segundos, grava em disco (com fsync) a posição no
arquivo G-code e o estado da máquina. Se a impressão termina sem "complete" ou
"cancelled" (o Klipper deu erro, ou a placa travou/desligou e voltou), gera em
~/printer_data/gcodes um arquivo RETOMAR_<nome>.gcode.

Na SK1 (CoreXY, mesa sobe e desce em Z com 3 motores e correias) a mesa CAI quando os
motores desligam (queda de energia, erro do Klipper, MCU em shutdown). A altura real e o
nivelamento dos 3 cantos se perdem. O arquivo gerado:

  1. aquece a mesa, faz o home de X/Y (o homing_override desce a mesa 5 mm, com o Z em
     corrente baixa para só patinar se ela já estiver no fundo);
  2. vai a um ponto LIVRE da mesa, longe das peças (polígonos do EXCLUDE_OBJECT, ou o
     contorno do que foi impresso), espera a mesa estabilizar e desce a sonda para
     referenciar o Z;
  3. refaz o Z_TILT_ADJUST acima da peça, se os 3 pontos dele estiverem livres;
  4. referencia o Z de novo no ponto livre e compensa a diferença de altura entre esse
     ponto e o centro (onde o Z foi referenciado no início da impressão), pela malha da
     própria impressão ou pela malha de referência "retomada" (CALIBRAR_RETOMADA);
  5. aquece o bico, faz uma linha de purga junto ao ponto livre, sobe acima da peça,
     vai ao último ponto do G-code e continua do byte exato em que parou.

Um ponto é livre quando o cabeçote (CABECOTE + MARGEM), também ao varrer a purga, não fica
sobre nenhuma peça e, se a peça é mais alta que PORTICO_ALT, a faixa da viga do X (PORTICO_Y,
todo o X) não passa sobre nenhuma: ao medir, a mesa sobe até o bico e leva a peça junto.

Só usa a biblioteca padrão do Python (HTTP no Moonraker em 127.0.0.1:7125).

Uso:
  sk1_retomada.py                        serviço (monitora e gera quando preciso)
  sk1_retomada.py --gerar                gera agora a partir do estado salvo
  sk1_retomada.py --teste ARQ POS MAQ    gera a partir de ARQ/POS com dados de teste (sem Moonraker)
"""
import argparse
import json
import logging
import math
import os
import re
import sys
import time
import urllib.parse
import urllib.request

MOONRAKER = "http://127.0.0.1:7125"
DADOS = os.path.expanduser("~/printer_data")
GCODES = os.path.join(DADOS, "gcodes")
ESTADO = os.path.join(DADOS, "retomada", "estado.json")
PREFIXO = "RETOMAR_"
MARCA = "; sk1-retomada "

INTERVALO = 2.0          # s entre consultas
GRAVA_A_CADA = 5.0       # s entre gravações em disco durante a impressão
# Medidas da SK1 (2026-12-09, régua), em mm em relação à ponta do bico; + = direita/fundo.
# Contorno do cabeçote visto de cima (esquerda, direita, frente, trás): nenhuma peça
# pode ficar embaixo dele quando a mesa sobe até o bico. O "trás" inclui a viga.
CABECOTE = (-25.0, 35.0, -30.0, 50.0)
MARGEM = 5.0             # mm somados a todas as medidas
# A viga do X ocupa todo o X na faixa de Y do cabeçote e fica 80 mm acima da ponta do
# bico: peça mais alta que isso (menos a margem) não pode estar nessa faixa.
PORTICO_Y = (CABECOTE[2] - MARGEM, CABECOTE[3] + MARGEM)
PORTICO_ALT = 80.0 - MARGEM
Z_CORRENTE_BAIXA = 0.3   # A nos motores Z no home de X/Y (mesa já no fundo: só patina)
ESPERA_MESA = 300        # s de mesa quente antes de descer a sonda
BICO_ESPERA = 150        # °C do bico enquanto a mesa aquece (não escorre)
PURGA_MM = 40.0
PURGA_E = 12.0
RETRAI = 0.8

log = logging.getLogger("retomada")


# ---------------------------------------------------------------- Moonraker

def consulta(objetos):
    q = "&".join(urllib.parse.quote(o, safe="=,") for o in objetos)
    with urllib.request.urlopen(f"{MOONRAKER}/printer/objects/query?{q}", timeout=5) as r:
        return json.load(r)["result"]["status"]


def gcode_resposta(msg):
    """Mensagem no console (Voyager/tela). Falha silenciosa: é só aviso."""
    try:
        dados = json.dumps({"script": f"M118 {msg}"}).encode()
        req = urllib.request.Request(f"{MOONRAKER}/printer/gcode/script", data=dados,
                                     headers={"Content-Type": "application/json"})
        urllib.request.urlopen(req, timeout=5).read()
    except Exception:
        pass


# ---------------------------------------------------------------- estado em disco

def grava_json(caminho, dados):
    os.makedirs(os.path.dirname(caminho), exist_ok=True)
    tmp = caminho + ".tmp"
    with open(tmp, "w") as f:
        json.dump(dados, f)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, caminho)
    fd = os.open(os.path.dirname(caminho), os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def le_json(caminho):
    try:
        with open(caminho) as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def origem_de(caminho):
    """Num arquivo RETOMAR_, devolve (arquivo de origem, deslocamento, tamanho do cabeçalho)."""
    try:
        with open(caminho, "rb") as f:
            linha = f.readline().decode("utf-8", "replace")
    except OSError:
        return None
    if not linha.startswith(MARCA):
        return None
    kv = dict(re.findall(r'(\w+)=("[^"]*"|\S+)', linha[len(MARCA):]))
    try:
        return (json.loads(kv["origem"]), int(kv["posicao"]), int(kv["cabecalho"]),
                float(kv.get("compensacao", 0)))
    except (KeyError, ValueError):
        return None


# ---------------------------------------------------------------- leitura do G-code

NUM = r"(-?\d*\.?\d+(?:[eE][-+]?\d+)?)"
RE_EIXO = re.compile(r"([XYZEFIJ])" + NUM)
RE_PARAM = re.compile(r"(\w+)=(\S+)")


def varre(caminho, ate):
    """Percorre o G-code do início até o byte `ate` (início de uma linha) e devolve o estado
    da máquina naquele ponto, como o Klipper o teria."""
    st = dict(x=None, y=None, z=None, f=None, e_abs=False, abs_xyz=True, e=0.0,
              retraido=False, bico=None, mesa=None, vent=None, vent_p2=None, vent_p3=None, vel={}, m204=None, pa=None,
              m220=None, m221=None, objetos=[], objeto=None, camada=None, total=None,
              z_camada=None, caixa=[math.inf, math.inf, -math.inf, -math.inf],
              start_print={})
    with open(caminho, "rb") as f:
        lido = 0
        for bruto in f:
            lido += len(bruto)
            if lido > ate:
                break
            linha = bruto.decode("utf-8", "replace").split(";", 1)[0].strip() if not bruto.startswith(b";") else ""
            if not linha:
                if bruto.startswith(b";Z:"):
                    try:
                        st["z_camada"] = float(bruto[3:])
                    except ValueError:
                        pass
                continue
            cmd = linha.split(None, 1)[0].upper()
            if cmd in ("G0", "G1", "G2", "G3"):
                ax = dict((k, float(v)) for k, v in RE_EIXO.findall(linha[len(cmd):]))
                for k, n in (("X", "x"), ("Y", "y"), ("Z", "z")):
                    if k in ax:
                        st[n] = ax[k] if st["abs_xyz"] or st[n] is None else st[n] + ax[k]
                if "F" in ax:
                    st["f"] = ax["F"]
                if "E" in ax:
                    de = ax["E"] - st["e"] if st["e_abs"] else ax["E"]
                    if st["e_abs"]:
                        st["e"] = ax["E"]
                    if de < 0:
                        st["retraido"] = True
                    elif de > 0:
                        st["retraido"] = False
                        if st["x"] is not None and st["y"] is not None:
                            c = st["caixa"]
                            c[0], c[1] = min(c[0], st["x"]), min(c[1], st["y"])
                            c[2], c[3] = max(c[2], st["x"]), max(c[3], st["y"])
            elif cmd == "G10":
                st["retraido"] = "G10"
            elif cmd == "G11":
                st["retraido"] = False
            elif cmd == "G90":
                st["abs_xyz"] = True
            elif cmd == "G91":
                st["abs_xyz"] = False
            elif cmd == "M82":
                st["e_abs"] = True
            elif cmd == "M83":
                st["e_abs"] = False
            elif cmd == "G92":
                ax = dict((k, float(v)) for k, v in RE_EIXO.findall(linha[3:]))
                if "E" in ax:
                    st["e"] = ax["E"]
            elif cmd in ("M104", "M109", "M140", "M190", "M106", "M220", "M221", "M204"):
                m = re.search(r"S" + NUM, linha)
                v = float(m.group(1)) if m else 0.0
                chave = {"M104": "bico", "M109": "bico", "M140": "mesa", "M190": "mesa",
                         "M106": "vent", "M220": "m220", "M221": "m221", "M204": "m204"}[cmd]
                if cmd == "M106":
                    if not m:
                        v = 255.0
                    # SK1 (fans.cfg): P2 = ventoinha lateral, P3 = filtro; sem P = peça
                    mp = re.search(r"P(\d+)", linha)
                    if mp and mp.group(1) in ("2", "3"):
                        chave = "vent_p" + mp.group(1)
                st[chave] = v
            elif cmd == "M107":
                mp = re.search(r"P(\d+)", linha)
                st["vent_p" + mp.group(1) if mp and mp.group(1) in ("2", "3") else "vent"] = 0.0
            elif cmd == "SET_VELOCITY_LIMIT":
                st["vel"].update(RE_PARAM.findall(linha))
            elif cmd == "SET_PRESSURE_ADVANCE":
                st["pa"] = linha
            elif cmd == "EXCLUDE_OBJECT_DEFINE":
                st["objetos"].append(linha)
            elif cmd == "EXCLUDE_OBJECT_START":
                st["objeto"] = dict(RE_PARAM.findall(linha)).get("NAME")
            elif cmd == "EXCLUDE_OBJECT_END":
                st["objeto"] = None
            elif cmd == "SET_PRINT_STATS_INFO":
                p = dict(RE_PARAM.findall(linha))
                if "TOTAL_LAYER_COUNT" in p:
                    st["total"] = p["TOTAL_LAYER_COUNT"]
                if "CURRENT_LAYER" in p:
                    st["camada"] = p["CURRENT_LAYER"]
            elif cmd in ("START_PRINT", "PRINT_START"):
                st["start_print"] = {k.upper(): v for k, v in RE_PARAM.findall(linha)}
    return st


def inicio_de_linha(caminho, pos):
    """Recua `pos` até o início da linha (o Klipper informa a posição já lida)."""
    pos = max(0, int(pos))
    with open(caminho, "rb") as f:
        ini = max(0, pos - 4096)
        f.seek(ini)
        bloco = f.read(pos - ini)
    i = bloco.rfind(b"\n")
    return ini + i + 1 if i >= 0 else ini


# ---------------------------------------------------------------- geometria

def poligonos(st):
    """Contornos das peças: EXCLUDE_OBJECT_DEFINE POLYGON=..., ou a caixa do que já foi impresso."""
    res = []
    for linha in st["objetos"]:
        m = re.search(r"POLYGON=(\[\[.*\]\])", linha)
        if m:
            try:
                res.append([tuple(p) for p in json.loads(m.group(1))])
            except ValueError:
                pass
    if not res and st["caixa"][0] != math.inf:
        x0, y0, x1, y1 = st["caixa"]
        res.append([(x0, y0), (x1, y0), (x1, y1), (x0, y1)])
    return res


def dist_ponto_poligono(p, pol):
    px, py = p
    dentro = False
    d = math.inf
    n = len(pol)
    for i in range(n):
        (ax, ay), (bx, by) = pol[i], pol[(i + 1) % n]
        if (ay > py) != (by > py) and px < (bx - ax) * (py - ay) / ((by - ay) or 1e-12) + ax:
            dentro = not dentro
        vx, vy = bx - ax, by - ay
        t = max(0.0, min(1.0, ((px - ax) * vx + (py - ay) * vy) / ((vx * vx + vy * vy) or 1e-12)))
        d = min(d, math.hypot(px - ax - t * vx, py - ay - t * vy))
    return 0.0 if dentro else d


def folga_de(pontos, pols):
    return min((dist_ponto_poligono(p, pol) for p in pontos for pol in pols), default=math.inf)


def _cruzam(a, b, c, d):
    """Os segmentos ab e cd se cruzam?"""
    def lado(p, q, r):
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
    return (lado(a, b, c) * lado(a, b, d) < 0) and (lado(c, d, a) * lado(c, d, b) < 0)


def dist_poligonos(a, b):
    """Menor distância entre dois polígonos (0 se encostam ou se sobrepõem)."""
    na, nb = len(a), len(b)
    for i in range(na):
        for j in range(nb):
            if _cruzam(a[i], a[(i + 1) % na], b[j], b[(j + 1) % nb]):
                return 0.0
    return min(min(dist_ponto_poligono(p, b) for p in a), min(dist_ponto_poligono(p, a) for p in b))


def contorno_cabecote(bx, by, ate_x=None):
    """Contorno do cabeçote (visto de cima) com o bico em (bx, by), ou varrendo até ate_x."""
    x0 = min(bx, bx if ate_x is None else ate_x) + CABECOTE[0]
    x1 = max(bx, bx if ate_x is None else ate_x) + CABECOTE[1]
    y0, y1 = by + CABECOTE[2], by + CABECOTE[3]
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


class Malha:
    """Malha (probed_matrix) em coordenadas da sonda = posição física na mesa."""

    def __init__(self, matriz, x0, y0, x1, y1):
        self.m, self.x0, self.y0, self.x1, self.y1 = matriz, x0, y0, x1, y1

    def contem(self, x, y):
        return self.x0 - 0.01 <= x <= self.x1 + 0.01 and self.y0 - 0.01 <= y <= self.y1 + 0.01

    def z(self, x, y):
        ny, nx = len(self.m), len(self.m[0])
        fx = (min(max(x, self.x0), self.x1) - self.x0) / ((self.x1 - self.x0) or 1) * (nx - 1)
        fy = (min(max(y, self.y0), self.y1) - self.y0) / ((self.y1 - self.y0) or 1) * (ny - 1)
        i, j = min(int(fx), nx - 2) if nx > 1 else 0, min(int(fy), ny - 2) if ny > 1 else 0
        tx, ty = fx - i, fy - j
        g = lambda a, b: self.m[min(b, ny - 1)][min(a, nx - 1)]
        return ((g(i, j) * (1 - tx) + g(i + 1, j) * tx) * (1 - ty)
                + (g(i, j + 1) * (1 - tx) + g(i + 1, j + 1) * tx) * ty)


def malha_da_impressao(est):
    bm = est.get("malha") or {}
    if bm.get("probed_matrix") and bm.get("mesh_min"):
        return Malha(bm["probed_matrix"], *bm["mesh_min"], *bm["mesh_max"])
    return None


def malha_referencia(maq):
    p = (maq.get("perfis") or {}).get("retomada")
    if not p:
        return None
    mp = p["mesh_params"]
    return Malha(p["points"], mp["min_x"], mp["min_y"], mp["max_x"], mp["max_y"])


def faixa_y(pol):
    ys = [p[1] for p in pol]
    return min(ys), max(ys)


def bate_no_portico(by, pols, altura):
    """Com o bico em Y=by e a mesa subindo até ele, a viga do X tocaria alguma peça?"""
    return altura > PORTICO_ALT and any(
        a <= by + PORTICO_Y[1] and b >= by + PORTICO_Y[0] for a, b in map(faixa_y, pols))


def sonda_na_chapa(maq, sx, sy):
    (x0, y0), (x1, y1) = maq["area_sonda"]
    return x0 - 0.01 <= sx <= x1 + 0.01 and y0 - 0.01 <= sy <= y1 + 0.01


def folga_ponto(maq, pols, bx, by, altura, purga_x=None, na_chapa=True):
    """Folga (mm) entre o cabeçote e as peças com o bico em (bx, by), descendo até a mesa
    (e varrendo a purga até purga_x); -1 se não dá para medir ali."""
    ox, oy = maq["sonda_off"]
    if (na_chapa and not sonda_na_chapa(maq, bx + ox, by + oy)) or bate_no_portico(by, pols, altura):
        return -1.0
    cab = contorno_cabecote(bx, by, purga_x)
    fol = min((dist_poligonos(cab, pol) for pol in pols), default=math.inf)
    return fol if fol >= MARGEM else -1.0


def escolhe_ponto(maq, pols, malhas, altura=0.0):
    """Ponto livre para referenciar o Z e fazer a purga, em qualquer lugar da mesa.

    O cabeçote (CABECOTE + MARGEM), inclusive varrendo a purga, não pode ficar sobre
    nenhuma peça; com peça mais alta que PORTICO_ALT, a faixa da viga do X (PORTICO_Y)
    também não. Entre os pontos válidos: altura da mesa conhecida (malha), folga até
    30 mm, mais à frente (a purga fica à vista), mais à esquerda."""
    (xmin, ymin), (xmax, ymax) = maq["limites"]
    cands = []
    for bx in [xmin + 5 + i * 10 for i in range(int((xmax - xmin - 10) / 10) + 1)]:
        dirx = 1 if bx < (xmin + xmax) / 2 else -1     # purga em direção ao centro
        px = bx + dirx * PURGA_MM
        if not xmin + 2 <= px <= xmax - 2:
            continue
        for by in [ymin + i * 5 for i in range(int((ymax - ymin) / 5) + 1)]:
            fol = folga_ponto(maq, pols, bx, by, altura, px)
            if fol < 0:
                continue
            sx, sy = bx + maq["sonda_off"][0], by + maq["sonda_off"][1]
            na_malha = any(mm and mm.contem(sx, sy) for mm in malhas)
            cands.append((na_malha, min(fol, 30.0), -by, -bx, bx, by, px))
    if not cands:
        return None
    cands.sort(reverse=True)
    _, fol, _, _, bx, by, px = cands[0]
    ox, oy = maq["sonda_off"]
    return dict(bico=(bx, by), sonda=(bx + ox, by + oy), purga_x=px, folga=fol)


def z_tilt_livre(maq, pols, altura):
    """Os pontos do Z_TILT_ADJUST (coordenadas do bico) estão livres para medir?"""
    ruins = [p for p in maq.get("z_tilt", [])                  # a config já os valida na chapa
             if folga_ponto(maq, pols, p[0], p[1], altura, na_chapa=False) < 0]
    return bool(maq.get("z_tilt")) and not ruins, ruins


# ---------------------------------------------------------------- geração

def gera(est, maq, saida_dir=None):
    """Escreve o RETOMAR_*.gcode. `est` = estado salvo; `maq` = dados da configuração."""
    saida_dir = saida_dir or GCODES
    origem = est["arquivo"] if os.path.isabs(est["arquivo"]) else os.path.join(GCODES, est["arquivo"])
    if not os.path.exists(origem):
        raise RuntimeError(f"arquivo de origem não existe mais: {est['arquivo']}")
    pos = inicio_de_linha(origem, est["posicao"])
    st = varre(origem, pos)
    if st["x"] is None or st["z"] is None:
        raise RuntimeError("a impressão parou antes do primeiro movimento: comece de novo")

    pols = poligonos(st)
    m_imp, m_ref = malha_da_impressao(est), malha_referencia(maq)
    altura = max(est.get("z_max", 0.0), st["z"], st["z_camada"] or 0)
    ponto = escolhe_ponto(maq, pols, [m_imp, m_ref], altura)
    if not ponto:
        raise RuntimeError("sem ponto livre na mesa para medir o Z (a viga do X ou o cabecote bateria na peca)")
    tilt_ok, tilt_ruins = z_tilt_livre(maq, pols, altura)

    # Altura da mesa no ponto livre, no referencial da impressão (Z=0 = mesa onde o
    # homing_override referenciou, no centro). Acima do fade_end a malha não compensava nada.
    sx, sy = ponto["sonda"]
    cx, cy = maq["home_sonda"]
    avisos = []
    if m_imp and m_imp.contem(sx, sy):
        dz_ponto, fonte = m_imp.z(sx, sy), "malha da impressão"
    elif m_ref and m_ref.contem(sx, sy) and m_ref.contem(cx, cy):
        dz_ponto, fonte = m_ref.z(sx, sy) - m_ref.z(cx, cy), "malha de referência"
    elif m_ref:
        dz_ponto, fonte = m_ref.z(sx, sy) - m_ref.z(cx, cy), "malha de referência (borda)"
        avisos.append("ponto fora da malha de referencia: confira a primeira camada")
    elif m_imp:
        dz_ponto, fonte = m_imp.z(sx, sy), "malha da impressão (borda)"
        avisos.append("ponto fora da malha (rode CALIBRAR_RETOMADA): confira a primeira camada")
    else:
        dz_ponto, fonte = 0.0, "sem malha"
        avisos.append("sem malha de referencia (rode CALIBRAR_RETOMADA): confira a primeira camada")
    z_res = st["z"]
    fade_ini, fade_fim = maq["fade"]
    fade = 1.0 if z_res <= fade_ini else max(0.0, (fade_fim - z_res) / ((fade_fim - fade_ini) or 1))
    dz_peca = fade * m_imp.z(st["x"], st["y"]) if (m_imp and fade > 0) else 0.0
    if fade > 0 and not m_imp:
        avisos.append("retomada abaixo do fade_end sem a malha da impressao")
    # offset_z salvo inclui a compensação de uma retomada anterior: tira, fica só o ajuste do usuário
    compensacao = -dz_ponto + dz_peca
    offset = est.get("offset_z", 0.0) - est.get("comp_anterior", 0.0) + compensacao

    bico = est.get("alvo_bico") or st["bico"] or float(st["start_print"].get("EXTRUDER", 0) or 0)
    mesa = est.get("alvo_mesa") or st["mesa"] or float(st["start_print"].get("BED", 0) or 0)
    if not bico:
        raise RuntimeError("temperatura do bico desconhecida")
    z_topo = max(est.get("z_max", 0.0), z_res, st["z_camada"] or 0)
    (xmin, ymin), (xmax, ymax) = maq["limites"]
    zmax = maq["zmax"]
    sobe = max(0.0, min(10.0, zmax - z_topo - 2))
    bx, by = ponto["bico"]
    vent = est.get("ventilador")
    vent_s = round(vent * 255) if vent is not None else (st["vent"] if st["vent"] is not None else 0)
    ventoinhas = []
    for nome, chave, p in (("Side_fan", "lateral", "vent_p2"), ("Filter_fan", "filtro", "vent_p3")):
        v = est.get(chave)
        if v is None and st[p] is not None:
            v = st[p] / 255
        if v is not None:
            ventoinhas.append((nome, v))
    # bico acima de tudo o que já foi impresso, e com margem para a mesa torta (caiu desigual)
    zseg = min(max(z_topo + 5.0, 25.0), zmax - 1.0)
    if not tilt_ok:
        pts = ", ".join(f"X{p[0]:g} Y{p[1]:g}" for p in tilt_ruins) or "sem [z_tilt]"
        avisos.append(f"Z_TILT nao refeito (peca perto de {pts}): confira o nivelamento da mesa")

    c = []
    a = c.append
    a(f"; Retomada de {est['arquivo']}")
    a(f"; Parou no byte {pos} (camada {st['camada'] or '?'}/{st['total'] or '?'}, Z {z_res:.3f}),"
      f" em {est.get('hora', '?')}.")
    a(f"; Z medido com o bico em X{bx:.1f} Y{by:.1f}; Z_TILT {'refeito' if tilt_ok else 'NAO refeito'}.")
    a(f"; Ponto livre: bico em X{bx:.1f} Y{by:.1f}, sonda em X{sx:.1f} Y{sy:.1f}"
      f" (cabeçote a {ponto['folga']:.0f} mm das peças).")
    a(f"; Altura da mesa nesse ponto: {dz_ponto:+.3f} mm ({fonte}); fade {fade:.2f};"
      f" SET_GCODE_OFFSET Z={offset:+.3f}.")
    for av in avisos:
        a(f"; AVISO: {av}")
    c.extend(st["objetos"])
    for nome in est.get("excluidos", []):
        a(f"EXCLUDE_OBJECT NAME={nome}")
    if st["total"]:
        a(f"SET_PRINT_STATS_INFO TOTAL_LAYER_COUNT={st['total']}")
    if st["camada"]:
        a(f"SET_PRINT_STATS_INFO CURRENT_LAYER={st['camada']}")
    a("M118 Retomada: aquecendo a mesa")
    a("SET_PIN PIN=caselight VALUE=1")
    a("BED_MESH_CLEAR")                     # o perfil "default" carrega sozinho no início
    a("SET_GCODE_OFFSET Z=0")
    a(f"M140 S{mesa:g}")
    a(f"M104 S{min(BICO_ESPERA, bico):g}")
    for nome, v in ventoinhas:
        if nome == "Filter_fan":
            a(f"SET_FAN_SPEED FAN={nome} SPEED={v:.2f}")
    # A mesa caiu quando os motores desligaram: Z desconhecido. O homing_override desce a
    # mesa 5 mm antes do X/Y; com o Z em corrente baixa ela só patina se já estiver no fundo.
    for nome in maq["motores_z"]:
        a(f"SET_TMC_CURRENT STEPPER={nome} CURRENT={Z_CORRENTE_BAIXA:g}")
    a("G28 X Y")
    for nome, cor in maq["motores_z"].items():
        a(f"SET_TMC_CURRENT STEPPER={nome} CURRENT={cor:g}")
    a("G90")
    a(f"G1 X{bx:.2f} Y{by:.2f} F6000")
    a(f"M190 S{mesa:g}")
    if mesa > 0:
        a(f"M118 Retomada: mesa estabilizando {ESPERA_MESA // 60} min")
        a(f"G4 P{ESPERA_MESA * 1000}")
    a("M118 Retomada: medindo o Z no ponto livre")
    a(f"SET_KINEMATIC_POSITION Z={zmax + 50:.0f}")   # a sonda pode subir a mesa desde o fundo
    a("PROBE SAMPLES=1")
    a(f"SET_KINEMATIC_POSITION Z={maq['z_offset']:.4f}")
    a(f"G1 Z{zseg:.3f} F600")
    if tilt_ok:
        a("M118 Retomada: nivelando a mesa (Z_TILT)")
        a(f"Z_TILT_ADJUST HORIZONTAL_MOVE_Z={zseg:.3f}")
        a(f"G1 Z{zseg:.3f} F600")
        a(f"G1 X{bx:.2f} Y{by:.2f} F6000")
        a("PROBE SAMPLES=1")
        a(f"SET_KINEMATIC_POSITION Z={maq['z_offset']:.4f}")
    a(f"G1 Z{min(10.0, zseg):.3f} F600")
    a(f"SET_GCODE_OFFSET Z={offset:.4f}")
    for av in avisos:
        a(f"M118 AVISO: {av}")
    a("M118 Retomada: aquecendo o bico")
    a(f"M109 S{bico:g}")
    a("M83")
    a("G1 Z0.3 F600")
    a(f"G1 X{ponto['purga_x']:.2f} E{PURGA_E:g} F600")
    a(f"G1 E-{RETRAI:g} F2400")
    a(f"G1 Z{z_topo + min(3.0, sobe):.3f} F600")
    if st["pa"]:
        a(st["pa"])
    elif est.get("pa") is not None:
        a(f"SET_PRESSURE_ADVANCE ADVANCE={est['pa']:.4f} SMOOTH_TIME={est.get('pa_smooth', 0.04):.4f}")
    if st["vel"]:
        a("SET_VELOCITY_LIMIT " + " ".join(f"{k}={v}" for k, v in st["vel"].items()))
    if st["m204"]:
        a(f"M204 S{st['m204']:g}")
    a(f"M106 S{vent_s:g}")
    for nome, v in ventoinhas:
        if nome == "Side_fan":
            a(f"SET_FAN_SPEED FAN={nome} SPEED={v:.2f}")
    a(f"M220 S{(est.get('velocidade') or 1.0) * 100:g}")
    a(f"M221 S{(est.get('fluxo') or 1.0) * 100:g}")
    a(f"G1 X{st['x']:.3f} Y{st['y']:.3f} F12000")
    a(f"G1 Z{st['z']:.3f} F600")
    if not st["abs_xyz"]:
        a("; o arquivo estava em G91 (relativo)")
    if st["retraido"] == "G10":
        a(f"G1 E{RETRAI:g} F1800")                  # desfaz a retração da purga…
        a("G10")                                     # …e deixa o firmware retraído, como estava
    elif not st["retraido"]:
        a(f"G1 E{RETRAI:g} F1800")                  # ainda em M83 (da purga)
    if st["e_abs"]:
        a("M82")
        a(f"G92 E{st['e']:.5f}")
    if st["objeto"]:
        a(f"EXCLUDE_OBJECT_START NAME={st['objeto']}")
    if st["f"]:
        a(f"G1 F{st['f']:g}")
    if not st["abs_xyz"]:
        a("G91")
    a(f"M118 Retomada: continuando de Z{st['z']:.2f}")

    corpo = ("\n".join(c) + "\n").encode()
    nome = PREFIXO + re.sub(r"^" + PREFIXO, "", os.path.basename(est["arquivo"]))
    destino = os.path.join(saida_dir, nome)
    # 1a linha: marca com a origem, para a retomada de uma retomada voltar ao arquivo original
    def marca_com(cab):
        return (f'{MARCA}origem={json.dumps(est["arquivo"])} posicao={pos} cabecalho={cab:010d}'
                f' compensacao={compensacao:+.4f}\n')
    cab = len(marca_com(0).encode()) + len(corpo)
    marca = marca_com(cab)
    tmp = destino + ".tmp"
    with open(tmp, "wb") as out, open(origem, "rb") as src:
        out.write(marca.encode())
        out.write(corpo)
        src.seek(pos)
        while True:
            b = src.read(1 << 20)
            if not b:
                break
            out.write(b)
        out.flush()
        os.fsync(out.fileno())
    os.replace(tmp, destino)
    return destino, dict(ponto=ponto, offset=offset, fonte=fonte, avisos=avisos, z=z_res,
                         camada=st["camada"], xy=(st["x"], st["y"]))


# ---------------------------------------------------------------- dados da máquina

def dados_maquina():
    s = consulta(["configfile=settings", "toolhead=axis_minimum,axis_maximum", "bed_mesh=profiles"])
    cfg = s["configfile"]["settings"]
    pr = cfg.get("probe", {})
    th = s["toolhead"]
    sz = cfg.get("safe_z_home", {}).get("home_xy_position") or [
        (th["axis_minimum"][0] + th["axis_maximum"][0]) / 2, (th["axis_minimum"][1] + th["axis_maximum"][1]) / 2]
    bm = cfg.get("bed_mesh", {})
    off = (pr.get("x_offset", 0.0), pr.get("y_offset", 0.0))
    mmin, mmax = bm.get("mesh_min") or [0, 0], bm.get("mesh_max") or [0, 0]
    return dict(
        z_offset=pr["z_offset"], sonda_off=off,
        home_sonda=(sz[0] + off[0], sz[1] + off[1]),
        limites=((max(th["axis_minimum"][0], 0), max(th["axis_minimum"][1], 0)),
                 (th["axis_maximum"][0], th["axis_maximum"][1])),
        zmax=th["axis_maximum"][2],
        fade=(bm.get("fade_start", 1.0), bm.get("fade_end", 0.0) or 0.0),
        perfis=s["bed_mesh"].get("profiles", {}),
        # onde a sonda alcança a chapa (o mesh_min/max da config é em coordenadas da sonda)
        area_sonda=((mmin[0], mmin[1]), (mmax[0], mmax[1])),
        z_tilt=[tuple(p) for p in cfg.get("z_tilt", {}).get("points", [])],
        motores_z={k.split(" ", 1)[1]: v["run_current"] for k, v in sorted(cfg.items())
                   if k.startswith("tmc") and " stepper_z" in k},
    )


# ---------------------------------------------------------------- serviço

OBJ = ["print_stats=state,filename", "virtual_sdcard=file_position,file_path", "webhooks=state",
       "gcode_move=homing_origin,speed_factor,extrude_factor,gcode_position",
       "extruder=target,pressure_advance,smooth_time", "heater_bed=target", "fan=speed",
       "exclude_object=excluded_objects", "fan_generic Side_fan=speed",
       "fan_generic Filter_fan=speed"]


def gera_e_avisa(est):
    try:
        maq = dados_maquina()
        destino, info = gera(est, maq)
    except Exception as e:
        log.error("não gerou a retomada: %s", e)
        gcode_resposta(f"Retomada: nao foi possivel gerar ({e})")
        return False
    est["gerado"] = os.path.basename(destino)
    grava_json(ESTADO, est)
    log.info("gerado %s: %s", destino, info)
    gcode_resposta(f"Impressao interrompida: para continuar, imprima {os.path.basename(destino)}")
    return True


def servico():
    est = le_json(ESTADO) or {}
    pendente = est.get("ativo") and not est.get("gerado")
    ultimo = 0.0
    anterior = None
    tentou = False          # uma tentativa de gerar por queda (erro é avisado no console)
    while True:
        try:
            s = consulta(OBJ)
        except Exception as e:
            log.debug("moonraker: %s", e)
            time.sleep(5)
            continue
        ps = s["print_stats"]
        estado = ps.get("state")
        pronto = s["webhooks"]["state"] == "ready"
        if estado in ("printing", "paused"):
            pendente = False
            arq = ps.get("filename") or ""
            pos = s["virtual_sdcard"].get("file_position") or 0
            org = origem_de(os.path.join(GCODES, arq)) if arq.startswith(PREFIXO) else None
            comp = 0.0
            if org:
                arq_o, base, cab, comp = org
                pos = base + max(0, pos - cab)
            else:
                arq_o = arq
            if arq_o != est.get("arquivo") or not est.get("ativo"):
                est = dict(arquivo=arq_o, ativo=True, z_max=0.0)
            est["comp_anterior"] = comp
            tentou = False
            agora = time.monotonic()
            if pos != est.get("posicao") and agora - ultimo >= GRAVA_A_CADA:
                gm = s["gcode_move"]
                z = gm["gcode_position"][2]
                est.update(
                    posicao=pos, hora=time.strftime("%Y-%m-%d %H:%M:%S"),
                    z_max=max(est.get("z_max", 0.0), z),
                    offset_z=gm["homing_origin"][2], velocidade=gm["speed_factor"],
                    fluxo=gm["extrude_factor"],
                    alvo_bico=s["extruder"]["target"] or est.get("alvo_bico"),
                    alvo_mesa=s["heater_bed"]["target"] or est.get("alvo_mesa"),
                    pa=s["extruder"].get("pressure_advance"), pa_smooth=s["extruder"].get("smooth_time"),
                    ventilador=s["fan"].get("speed"),
                    lateral=s.get("fan_generic Side_fan", {}).get("speed"),
                    filtro=s.get("fan_generic Filter_fan", {}).get("speed"),
                    excluidos=s["exclude_object"].get("excluded_objects", []))
                est.pop("gerado", None)
                # malha da impressão: lida até o fim da 1ª camada (o START_PRINT acabou de medir)
                if not org and est.get("malha_z", -1.0) < 2.0:
                    try:
                        bm = consulta(["bed_mesh=probed_matrix,mesh_min,mesh_max"])["bed_mesh"]
                        if bm.get("probed_matrix"):
                            est["malha"] = bm
                        est["malha_z"] = z
                    except Exception:
                        pass
                grava_json(ESTADO, est)
                ultimo = agora
        elif estado in ("complete", "cancelled"):
            if est.get("ativo"):
                # terminou bem: a retomada não serve mais (cancelada, fica para nova tentativa)
                caminho = os.path.join(GCODES, PREFIXO + os.path.basename(est["arquivo"]))
                if estado == "complete" and os.path.exists(caminho):
                    os.remove(caminho)
                est = {"ativo": False}
                grava_json(ESTADO, est)
            pendente = False
        elif est.get("ativo") and not est.get("gerado") and not tentou:
            # erro do Klipper durante a impressão, ou placa reiniciada no meio dela
            if estado == "error" or anterior in ("printing", "paused") or pendente:
                if pronto or estado == "error":
                    gera_e_avisa(est)
                    pendente, tentou = False, True
                else:
                    pendente = True
        anterior = estado
        time.sleep(INTERVALO)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--gerar", action="store_true")
    ap.add_argument("--teste", nargs=3, metavar=("ARQ", "POS", "MAQ_JSON"))
    ap.add_argument("-v", action="store_true")
    a = ap.parse_args()
    logging.basicConfig(level=logging.DEBUG if a.v else logging.INFO,
                        format="%(asctime)s %(levelname)s %(message)s")
    if a.teste:
        arq, pos, maqj = a.teste
        with open(maqj) as f:
            dados = json.load(f)
        est = dict(dados.get("estado", {}), arquivo=os.path.abspath(arq), posicao=int(pos))
        destino, info = gera(est, dados["maquina"], saida_dir=os.path.dirname(os.path.abspath(arq)))
        print(destino)
        print(json.dumps(info, indent=1, default=str))
        return
    if a.gerar:
        est = le_json(ESTADO)
        if not est or not est.get("arquivo"):
            sys.exit("sem estado salvo")
        sys.exit(0 if gera_e_avisa(est) else 1)
    servico()


if __name__ == "__main__":
    main()
