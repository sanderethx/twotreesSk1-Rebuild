# Calibrações e ajustes no OrcaSlicer

Tudo com recursos nativos do Klipper. Rode os comandos pelo console do Mainsail.

## OrcaSlicer: perfil da impressora

*Impressora → Máquina G-code → G-code inicial*:

```
START_PRINT BED={bed_temperature_initial_layer_single} EXTRUDER={nozzle_temperature_initial_layer[0]} MATERIAL={filament_type[0]}
```

`MATERIAL` escolhe o soak da mesa, a ventoinha de filtro e o pressure advance
(tabela `variable_materiais` do `START_PRINT`, em `config/macros/print.cfg`).
Outros parâmetros: `SOAK=min` (força o tempo de estabilização), `MESH=0` (usa a
malha salva), `PURGE=front` (purga na frente da mesa em vez de ao lado da peça).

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
6. Ponha o valor no `START_PRINT` (`variable_materiais`, chave `pa` do material)
   ou no perfil do filamento no Orca.

## Correias

1. Mesa vazia; no console: `TESTE_CORREIAS` (~2 min de vibração).
2. No computador da impressora (SSH):
   ```
   ~/klippy-env/bin/python ~/klipper/scripts/graph_accelerometer.py -c \
     /tmp/raw_data_axis=1.000,1.000_correia_a.csv \
     /tmp/raw_data_axis=1.000,-1.000_correia_b.csv \
     -o ~/printer_data/config/correias.png
   ```
3. Abra `correias.png` pelo Mainsail (pasta de configuração). As duas curvas
   devem ter o pico na mesma frequência; se não, ajuste a tensão da correia
   com o pico mais baixo até coincidirem.

## Esquadro (skew)

1. Imprima uma peça de calibração de esquadro (ex.: CaliFlower, ou o quadrado do
   Klipper em docs/Skew_Correction.md).
2. Meça as diagonais AC, BD e o lado AD e rode:
   `SET_SKEW XY=AC,BD,AD` e `SKEW_PROFILE SAVE=default` e `SAVE_CONFIG`.
3. Para usar, acrescente `SKEW_PROFILE LOAD=default` no `START_PRINT` (depois do
   `G28`).
