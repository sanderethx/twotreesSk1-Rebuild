#!/usr/bin/env python3
"""Gera os perfis do OrcaSlicer da TwoTrees SK1 ("- Sander-TTSK1").

Cada perfil herda do perfil de sistema da TwoTrees (ou da biblioteca de
filamentos do Orca) e só guarda o que muda: limites da impressora (500 mm/s,
10000 mm/s²), G-codes das macros (START_PRINT/END_PRINT/M600) e ajustes por
material. Feche o OrcaSlicer antes de rodar.

Processos em uma versão por material (PLA, PETG, ABS: suporte diferente).

Uso: gera_perfis.py --importar PASTA   (arquivos para Arquivo → Importar → Importar configurações)
     gera_perfis.py PASTA_USUARIO_ORCA   (…/OrcaSlicer/user/<id>; só com a sincronização da nuvem desligada)
"""
import json
import os
import sys
import time
import uuid

SUFIXO = " - Sander-TTSK1"
VERSAO = "2.3.2.51"
MAQUINA = "TwoTrees SK1 0.4" + SUFIXO
EXTRUSORA = {"print_extruder_id": ["1"], "print_extruder_variant": ["Direct Drive Standard"]}

# perfis de sistema: nome -> setting_id (base_id no .info)
PROCESSOS = {
    "0.08mm Extra Fine @SK1": "e67blfdblJpU4mPC",
    "0.12mm Fine @SK1": "XAitwEqNgKkN3h6e",
    "0.16mm Optimal @SK1": "16Msz8goqH2Q8nVo",
    "0.20mm Quality @SK1": "p2c8ePTvQGBCzOKY",
    "0.20mm Standard @SK1": "6GMPTKxYdUYCknMo",
    "0.24mm Draft @SK1": "7FnZjrt1ElRBxo08",
    "0.24mm HSpeed @SK1": "5HcSLSgKd1ARPpfP",
    "0.28mm Extra Draft @SK1": "QA20KPjLCAJHPgbJ",
}

MAQUINA_JSON = {
    "inherits": "TwoTrees SK1 0.4 nozzle",
    "printer_settings_id": MAQUINA,
    "host_type": "moonraker",
    "print_host": "192.168.1.100",
    "printer_extruder_id": ["1"],
    "printer_extruder_variant": ["Direct Drive Standard"],
    "default_print_profile": "0.20mm Standard @SK1 PLA" + SUFIXO,
    "machine_start_gcode": (
        "SET_PRINT_STATS_INFO TOTAL_LAYER_COUNT={total_layer_count}\n"
        "START_PRINT BED={bed_temperature_initial_layer_single} "
        "EXTRUDER={nozzle_temperature_initial_layer[0]} MATERIAL={filament_type[0]} ETAPAS=1\n"
        # uma etapa por linha: o Klipper atende o cancelamento entre elas
        "_INICIO_MESA\n" + "_INICIO_SOAK MAX=1\n" * 5 +
        "_INICIO_HOME\n_INICIO_MALHA\n_INICIO_BICO\n_INICIO_FIM"),
    "machine_end_gcode": "END_PRINT",
    "before_layer_change_gcode": ";BEFORE_LAYER_CHANGE\n;[layer_z]",
    "layer_change_gcode": "SET_PRINT_STATS_INFO CURRENT_LAYER={layer_num + 1}\n;AFTER_LAYER_CHANGE\n;[layer_z]",
    "machine_pause_gcode": "PAUSE",
    "change_filament_gcode": "M600",          # troca de cor: pausa + descarrega (macro M600)
    # limites reais do Klipper (sk1/motion.cfg): sem isso a estimativa de tempo erra
    "machine_max_speed_x": ["500", "200"],
    "machine_max_speed_y": ["500", "200"],
    "machine_max_acceleration_x": ["10000", "1000"],
    "machine_max_acceleration_y": ["10000", "1000"],
    "machine_max_acceleration_extruding": ["10000", "1250"],
    "machine_max_acceleration_retracting": ["10000", "1250"],
    "machine_max_acceleration_travel": ["10000", "1250"],
    "auxiliary_fan": "1",                     # M106 P2 -> Side_fan
    "support_air_filtration": "1",            # M106 P3 -> Filter_fan
    "z_hop": ["0.3"],
    "z_hop_types": ["Slope Lift"],            # rampa: não puxa o fio para cima (fios, 2026-12-19)
    "wipe": ["1"],                            # limpa o bico na parede antes de viajar (fios, 2026-12-19)
    "retract_when_changing_layer": ["0"],
}

# ajustes comuns a todos os processos (limites da impressora + objetos)
PROCESSO_COMUM = dict(EXTRUSORA, **{
    "default_acceleration": "10000",
    "travel_acceleration": "10000",
    "travel_speed": "500",
    "exclude_object": "1",                    # EXCLUDE_OBJECT_DEFINE (purga e malha adaptativas)
    "gcode_label_objects": "1",
    "brim_type": "no_brim",
    "elefant_foot_compensation": "0.1",       # base da 1ª camada sem "pé de elefante"
})
# perfis de qualidade: Arachne (larguras variáveis) e costura "scarf" nas paredes externas
QUALIDADE = {"wall_generator": "arachne", "seam_slope_type": "external"}
PROCESSO_EXTRA = {
    "0.24mm HSpeed @SK1": {"outer_wall_acceleration": "5000"},   # sistema: 0 (= sem limite)
    "0.08mm Extra Fine @SK1": QUALIDADE,
    "0.12mm Fine @SK1": QUALIDADE,
    "0.16mm Optimal @SK1": QUALIDADE,
    "0.20mm Quality @SK1": QUALIDADE,
}

# Suporte por material (no Orca a folga e a interface ficam no processo, não no
# filamento): cada processo sai em uma versão por material, e cada filamento só
# aparece com os processos do seu material. O padrão de fábrica (folga 0,2,
# interface maciça, XY 0,21) soldava o suporte no PETG (2026-12-06).
MATERIAIS = {
    "PLA": {
        "support_top_z_distance": "0.2",
        "support_interface_top_layers": "2",
        "support_interface_spacing": "0.2",       # 0 = interface maciça, difícil de soltar
        "support_object_xy_distance": "0.35",
    },
    "PETG": {                                     # PETG gruda em si mesmo: mais folga
        "support_top_z_distance": "0.25",
        "support_bottom_z_distance": "0.25",
        "support_interface_top_layers": "2",
        "support_interface_spacing": "0.4",
        "support_object_xy_distance": "0.6",
    },
    "ABS": {
        "support_top_z_distance": "0.2",
        "support_interface_top_layers": "2",
        "support_interface_spacing": "0.3",
        "support_object_xy_distance": "0.4",
    },
}


def processo(base, material):
    """'0.20mm Standard @SK1' + 'PETG' -> '0.20mm Standard @SK1 PETG - Sander-TTSK1'"""
    return f"{base} {material}{SUFIXO}"


PLACAS = ("cool_plate_temp", "eng_plate_temp", "hot_plate_temp", "textured_plate_temp",
          "supertack_plate_temp", "textured_cool_plate_temp")


def placas(temp, inicial=None):
    d = {}
    for k in PLACAS:
        d[k] = [str(temp)]
        d[k + "_initial_layer"] = [str(inicial if inicial is not None else temp)]
    return d


FILAMENTOS = {
    "Elegoo PLA Plus": ("PLA", "Generic PLA @System", "RcBNzytWgwRrwXXz", dict(placas(55), **{
        "filament_vendor": ["Elegoo"],
        "filament_type": ["PLA"],
        "filament_density": ["1.24"],
        "filament_flow_ratio": ["1.03"],          # calibrado: YOLO +0,05 e Passo 1 +5 (2026-10-25)
        "enable_pressure_advance": ["1"],
        "pressure_advance": ["0.056"],            # calibrado: PA Line 0–0,1, faixa boa 0,048–0,064 (2026-12-19)
        "filament_retraction_length": ["0.8"],    # torre de retração 0,4–1,6: acima de 0,8 não melhora (2026-12-19)
        "filament_cost": ["100"],
        "filament_max_volumetric_speed": ["13"],   # teste falhou a 17,5; 16 travou em camadas sólidas longas (2026-10-26)
        "nozzle_temperature": ["205"],            # torre 230–190: fios de 210 para cima (2026-12-19)
        "nozzle_temperature_initial_layer": ["215"],
        "nozzle_temperature_range_low": ["195"],
        "nozzle_temperature_range_high": ["230"],
        "additional_cooling_fan_speed": ["50"],      # lateral: máxima (PLA)
        "support_material_interface_fan_speed": ["100"],  # interface do suporte bem resfriada: solta fácil
        "activate_air_filtration": ["1"],            # HEPA baixinho no PLA
        "during_print_exhaust_fan_speed": ["10"],
        "complete_print_exhaust_fan_speed": ["10"],
        "default_filament_colour": ["#FFFFFF"],
    })),
    "Elegoo Rapid PETG": ("PETG", "Elegoo Rapid PETG @System", "uUQSVOvP8tAaDqvB", {
        "filament_vendor": ["Elegoo"],
        "filament_cost": ["118"],
        "filament_max_volumetric_speed": ["12"],   # 16 falhava no preenchimento a 300 mm/s (2026-12-06)
        "additional_cooling_fan_speed": ["30"],      # lateral: média (PETG, pouco vento p/ adesão entre camadas)
        "support_material_interface_fan_speed": ["100"],  # interface fria não funde na peça
        "activate_air_filtration": ["1"],
        "during_print_exhaust_fan_speed": ["45"],
        "complete_print_exhaust_fan_speed": ["45"],
        "default_filament_colour": ["#FFFFFF"],
    }),
    "ABS Voolt3d": ("ABS", "Generic ABS @System", "W0LP8Ah5MHMzogvV", dict(placas(100), **{
        # mesa da SK1 limitada a 102 °C no Klipper (heater_bed max_temp): nada acima de 100
        "filament_vendor": ["VOOLT3D"],
        "nozzle_temperature": ["220"],
        "nozzle_temperature_initial_layer": ["230"],
        "close_fan_the_first_x_layers": ["200"],
        "reduce_fan_stop_start_freq": ["0"],
        "additional_cooling_fan_speed": ["10"],      # lateral: mínima (ABS empena com vento)
        "activate_air_filtration": ["1"],            # filtro ligado durante a impressão
        "during_print_exhaust_fan_speed": ["70"],
        "complete_print_exhaust_fan_speed": ["70"],
        "filament_shrink": ["99.4%"],               # ABS encolhe ~0,6% ao esfriar
        "default_filament_colour": ["#FFFF00"],
    })),
}


def grava(pasta, nome, dados, base_id, user_id):
    os.makedirs(pasta, exist_ok=True)
    caminho = os.path.join(pasta, nome)
    if user_id is None:                        # modo importação: só o .json, com o tipo
        dados = dict(dados, type=os.path.basename(pasta))
    with open(caminho + ".json", "w", encoding="utf-8") as fh:
        json.dump(dados, fh, ensure_ascii=False, indent=4, sort_keys=True)
    if user_id is None:
        print("criado:", nome)
        return
    with open(caminho + ".info", "w", encoding="utf-8") as fh:
        fh.write(f"sync_info = \nuser_id = {user_id}\nsetting_id = {uuid.uuid4()}\n"
                 f"base_id = {base_id}\nupdated_time = {int(time.time())}\n")
    print("criado:", nome)


def main():
    if sys.argv[1] == "--importar":
        raiz, user_id = sys.argv[2], None
    else:
        raiz = sys.argv[1]
        user_id = os.path.basename(os.path.normpath(raiz))
    grava(os.path.join(raiz, "machine"), MAQUINA,
          dict(MAQUINA_JSON, name=MAQUINA, **{"from": "User", "version": VERSAO}),
          "oYYnPwOmTTN2p6y2", user_id)
    for material, suporte in MATERIAIS.items():
        for base, sid in PROCESSOS.items():
            nome = processo(base, material)
            dados = dict(PROCESSO_COMUM, **PROCESSO_EXTRA.get(base, {}), **suporte)
            dados.update({"name": nome, "inherits": base, "print_settings_id": nome,
                          "from": "User", "version": VERSAO})
            grava(os.path.join(raiz, "process"), nome, dados, sid, user_id)
    for nome_base, (material, pai, sid, ajustes) in FILAMENTOS.items():
        nome = nome_base + SUFIXO
        dados = dict(ajustes)
        dados.update({"name": nome, "inherits": pai, "filament_settings_id": [nome],
                      "compatible_printers": [MAQUINA],
                      # só com os processos do mesmo material (suporte certo)
                      "compatible_prints": [processo(b, material) for b in PROCESSOS],
                      "filament_extruder_variant": ["Direct Drive Standard"],
                      "from": "User", "version": VERSAO})
        grava(os.path.join(raiz, "filament"), nome, dados, sid, user_id)


if __name__ == "__main__":
    main()
