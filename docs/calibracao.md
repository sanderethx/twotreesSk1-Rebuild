# Calibrações e ajustes no OrcaSlicer

Tudo com recursos nativos do Klipper. Rode os comandos pelo console da interface web (Voyager UI).

## OrcaSlicer: perfil da impressora

Os perfis "… - Sander-TTSK1" (impressora, 8 processos em versões PLA/PETG/ABS
com o suporte de cada material, e os filamentos PLA/PETG/ABS) saem de
`orca/gera_perfis.py --importar orca/importar` e entram no Orca por *Arquivo →
Importar → Importar configurações*. Com a sincronização da nuvem ligada, não
clique em *Salvar* num perfil aberto antes de importar: o Orca grava a cópia
antiga por cima da importada.

*Impressora → Máquina G-code → G-code inicial*:

```
SET_PRINT_STATS_INFO TOTAL_LAYER_COUNT={total_layer_count}
START_PRINT BED={bed_temperature_initial_layer_single} EXTRUDER={nozzle_temperature_initial_layer[0]} MATERIAL={filament_type[0]} ETAPAS=1
_INICIO_MESA
_INICIO_SOAK MAX=1
_INICIO_SOAK MAX=1
_INICIO_SOAK MAX=1
_INICIO_SOAK MAX=1
_INICIO_SOAK MAX=1
_INICIO_HOME
_INICIO_MALHA
_INICIO_BICO
_INICIO_FIM
```

O Klipper só atende um `CANCEL_PRINT` entre um comando e outro. Com `ETAPAS=1`
o `START_PRINT` só guarda os parâmetros e começa a aquecer; cada etapa (mesa,
soak, home + Z_TILT, malha, bico, purga) vem numa linha, e cancelar espera no
máximo a etapa em andamento. O soak vai de 1 em 1 min (5 linhas cobrem o ABS;
as que sobram não fazem nada). Sem `ETAPAS` o `START_PRINT` roda tudo de uma
vez (G-codes fatiados antes).

`MATERIAL` escolhe o soak da mesa, a ventoinha de filtro e o pressure advance
(tabela `variable_materiais` do `START_PRINT`, em `config/macros/print.cfg`).
Outros parâmetros: `SOAK=min` (força o tempo de estabilização), `MESH=0` (usa a
malha salva), `PURGE=front` (purga na frente da mesa em vez de ao lado da peça).

*Impressora → G-code de fim*: `END_PRINT` (desliga bico e mesa, retrai 8 mm em
dois tempos com subida de 2 mm, estaciona no fundo esquerdo; a purga do início
seguinte escorva 10 mm).

## Valores atuais

| Item | Valor | Como chegou |
|---|---|---|
| Velocidade / aceleração máx. | 500 mm/s, 10000 mm/s² | `TEST_SPEED SPEED=500 ACCEL=10000`: diferença dentro da repetibilidade do fim de curso (~30 micropassos em X) |
| Malha | 9×9 bicúbica, adaptativa | a 6×6 (~47 mm entre pontos) deixava escamas em peças do tamanho da mesa |
| z-offset do sensor | 1,030 | teste de primeira camada (abaixo), −0,03 a partir de 1,000 |
| Elegoo PLA Plus: fluxo | 1,03 | Orca YOLO (+0,05) e Passo 1 (+5) concordaram |
| Elegoo PLA Plus: PA | 0,08 | Orca PA Pattern 0,04–0,12 |
| Elegoo PLA Plus: vol. máx. | 13 mm³/s | teste do Orca falhou a 17,5 (10 + 15 mm × 0,5); com 16 a extrusora travou numa placa de camadas sólidas e o driver passou de 120 °C |
| Retração | 0,4 mm | teste do Orca: fios somem a 4 mm (0 + 4 × 0,1) |
| Luz | sempre acesa | só o botão da luz apaga (sem desligamento por tempo) |
| Ventoinhas da placa-mãe | lateral PWM 3,3 kHz, filtro 1 kHz, partida 0,5 s | a 100 Hz (padrão) paravam em velocidade parcial |
| Ventoinha dos drivers | 100% sempre | ligada direto nos 24 V, não no PB5: o Klipper não controla (mudar o conector para controlar) |
| Lateral por material | PLA 50%, PETG 30%, ABS 10% | mínima/média/máxima escolhidas na tela (PWM 3,3 kHz) |
| Filtro HEPA por material | PLA 10%, PETG 45%, ABS/ASA 70% | PWM a 1 kHz (a 10 kHz ficava sempre a 100%) |

## Primeira camada (altura do bico)

1. Ajuste com a folha de papel pelo assistente da tela (*Menu → Ajuste do Z*):
   ele aquece a mesa antes de medir.
2. Gere e imprima o teste: `tests/primeira_camada.py teste_primeira_camada.gcode`
   (6 quadrados de 30 mm: cantos da área medida, centro e um na faixa Y < 30 que
   o sensor não alcança).
3. Ajuste ao vivo só no **centro** (4º quadrado): linhas separadas por valetas →
   −0,02; escamas/arrastando → +0,02. Salve no fim.
4. Todos iguais = altura geral; só alguns diferentes = desnível ou chapa.

O sensor mede de X 6 a 242 e Y 30 a 251; fora disso a malha repete a borda.
Peças do tamanho da mesa: deixe ~25 mm livres na frente.

*Impressora → Opções da máquina* (ou *Básico → Acessórios*):
- **Ventilador auxiliar de peça**: ligado → o Orca manda `M106 P2`, que vai para a
  ventoinha lateral (`Side_fan`).
- **Filtragem de ar / exaustão**: ligado → `M106 P3` vai para a ventoinha de filtro
  (`Filter_fan`).
- **Usar retração do firmware**: opcional. Com ele o Orca manda `G10`/`G11` e a
  retração passa a ser ajustada no Klipper (`SET_RETRACTION RETRACT_LENGTH=0.5`),
  inclusive durante a impressão.

Troca de cor numa camada: na prévia do fatiamento, clique com o botão direito no
controle de camadas → *Adicionar pausa / troca de filamento* (gera `M600`). A
impressora pausa, descarrega e a tela mostra *Carregar filamento* / *Retomar*.

## Pressure advance (por filamento)

1. Baixe a torre quadrada do Klipper:
   <https://www.klipper3d.org/prints/square_tower.stl>
2. Fatie com: camada 0,2 mm, **sem** preenchimento e topo/fundo 0, 1 a 2 perímetros,
   velocidade alta (ex.: 100 mm/s) e `pressure_advance` desligado no filamento.
3. No console: `PA_TORRE` (padrão: começa em 0, sobe 0,005 por mm).
4. Imprima a torre logo em seguida.
5. Ache a altura em que os cantos ficam melhores (sem sobra nem falta) e calcule
   `PA = 0 + altura × 0,005`.
6. Ponha o valor no perfil do filamento no Orca (*Ativar Pressure Advance*; o
   Orca manda `SET_PRESSURE_ADVANCE` no início) e em `orca/gera_perfis.py`. A
   chave `pa` do `variable_materiais` fica em −1 (não mexe).

Mais rápido: *Calibração → Pressure Advance → PA Pattern* no Orca (foi assim
que saiu o 0,08 do PLA Plus).

## Correias

1. Mesa vazia; no console: `TESTE_CORREIAS` (~2 min de vibração).
2. No computador da impressora (SSH):
   ```
   ~/klippy-env/bin/python ~/klipper/scripts/graph_accelerometer.py -c \
     /tmp/raw_data_axis=1.000,1.000_correia_a.csv \
     /tmp/raw_data_axis=1.000,-1.000_correia_b.csv \
     -o ~/printer_data/config/correias.png
   ```
3. Abra `correias.png` pela interface web (pasta de configuração). As duas curvas
   devem ter o pico na mesma frequência; se não, ajuste a tensão da correia
   com o pico mais baixo até coincidirem.

## Esquadro (skew)

1. Imprima uma peça de calibração de esquadro (ex.: CaliFlower, ou o quadrado do
   Klipper em docs/Skew_Correction.md).
2. Meça as diagonais AC, BD e o lado AD e rode:
   `SET_SKEW XY=AC,BD,AD` e `SKEW_PROFILE SAVE=default` e `SAVE_CONFIG`.
3. Para usar, acrescente `SKEW_PROFILE LOAD=default` no `START_PRINT` (depois do
   `G28`).
