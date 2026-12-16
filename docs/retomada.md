# Retomada de impressão

Continua uma impressão interrompida por queda de energia, travamento da placa ou erro do
Klipper. A mesma ideia da Neptune 4 Max, adaptada à mecânica da SK1.

## O que muda na SK1

A SK1 é CoreXY: o cabeçote anda em X/Y e a **mesa sobe e desce** em Z. Sem os motores
ligados, a mesa **fica parada** onde estava: o bico continua logo acima da peça e o
nivelamento dos 3 cantos não muda. Por isso a retomada:

- desce a mesa antes de mexer o cabeçote, para o bico não arrastar na peça;
- não refaz o `Z_TILT_ADJUST`: o nivelamento continua o mesmo;
- nunca usa o `G28 Z`, que mede no centro da mesa, em cima da peça.

## Como funciona

O serviço `sk1-retomada` ([retomada/sk1_retomada.py](../retomada/sk1_retomada.py))
consulta o Moonraker a cada 2 s. Durante a impressão, grava a cada 5 s, com `fsync`, o
estado em `~/printer_data/retomada/estado.json`:

- o arquivo e o byte em que a impressão está;
- as temperaturas e o pressure advance;
- as ventoinhas da peça, lateral (`M106 P2`) e do filtro (`M106 P3`);
- a velocidade/fluxo e o ajuste de Z feito durante a impressão;
- os objetos excluídos;
- a malha medida no início.

Se a impressão termina sem `complete`/`cancelled`, o serviço gera
`RETOMAR_<arquivo>.gcode` na lista de arquivos e avisa no console. Para continuar, **imprima
o `RETOMAR_…`**. Antes, confira se a peça continua firme na mesa.

O arquivo faz, nesta ordem:

1. Acende a luz, limpa a malha e aquece a mesa (o bico só a 150 °C).
2. Desce a mesa 10 mm a partir da altura da peça e faz o home de X/Y (o
   `homing_override` desce mais 5 mm antes).
3. Vai a um **ponto livre** da mesa e espera a mesa estabilizar por 5 min.
4. Mede o Z nesse ponto com a sonda (`PROBE`).
5. Compensa a diferença de altura da mesa entre o ponto livre e o centro, onde o Z foi
   medido no início da impressão. A diferença vem da malha da própria impressão ou da
   malha de referência `retomada`.
6. Aquece o bico e faz uma linha de purga de 40 mm junto ao ponto livre.
7. Sobe acima da peça e vai até a última posição do G-code. Lá, restaura as ventoinhas,
   o modo de extrusão, a retração, o objeto ativo e a velocidade.
8. Continua **do byte exato** onde parou.

### Ponto livre

Ao medir, a mesa sobe até o bico e leva a peça junto. Medidas da SK1, a partir da ponta do
bico (régua, 2026-12-09):

| Medida | Valor |
|---|---|
| Cabeçote para a esquerda / direita | 25 / 35 mm |
| Cabeçote para a frente / viga para trás | 30 / 50 mm |
| Ponto mais baixo da viga do X acima da ponta do bico | 80 mm |

Com 5 mm de margem em todas, um ponto só é livre se:

- o contorno do cabeçote visto de cima, também ao andar a purga, fica a 5 mm ou mais de
  todas as peças (o `EXCLUDE_OBJECT_DEFINE`, ou a área já impressa);
- com peça mais alta que **75 mm**, a faixa da viga do X (35 mm à frente a 55 mm atrás do
  bico, em todo o X) não passa sobre nenhuma peça.

Entre os pontos livres, prefere o que está dentro da malha, depois o mais à frente
(a purga fica à vista) e depois o mais à esquerda.

As medidas ficam em `CABECOTE`, `MARGEM` e `PORTICO_ALT`, no topo do `sk1_retomada.py`.

Se a retomada também for interrompida, a próxima volta ao arquivo original, sem acumular
compensações. Quando a impressão termina, o `RETOMAR_…` é apagado. Se ela for cancelada, o
arquivo fica, para você tentar de novo.

## Calibração (uma vez)

Rode `CALIBRAR_RETOMADA` com a mesa vazia. A macro:

1. aquece a mesa a 60 °C (`BED=` para mudar) e espera 3 min;
2. faz o `G28` completo, com o `Z_TILT_ADJUST`;
3. mede a malha da mesa inteira e salva como perfil `retomada`;
4. reinicia o Klipper (`SAVE_CONFIG`).

Sem essa malha a retomada ainda funciona: a altura do ponto livre vem da borda da malha da
impressão, e o arquivo avisa para conferir a primeira camada.

O `retomada.cfg` também liga o `[force_move]`. Sem ele, o Klipper não conhece o
`SET_KINEMATIC_POSITION`, que o `RETOMAR_…` usa para informar a altura em que a mesa parou.
Nesse caso, a retomada para logo no início com "Must home axis first". Isso aconteceu de fato
até 2026-12-16.

O `G28 X Y` da SK1 (`homing_override`) zera o Z (`set_position_z: 0`) e desce a mesa 5 mm.
Por isso o `RETOMAR_…` informa a altura de novo logo depois dele. Sem isso, a sonda desce
pouco e para com "No trigger on probe after full movement".

Se uma tentativa de retomada parar depois de mover a mesa, a altura em que a mesa ficou
muda. Nesse caso, grave em `estado.json` um `"z_mesa"`, que tem de ser um limite por cima:
a altura antiga mais o que a mesa desceu, menos o que ela subiu. Depois rode
`sk1_retomada.py --gerar`.

## Limites

- A posição gravada pode ter até ~5 s de atraso, e o Klipper lê o arquivo ~2 s à frente
  do movimento. Por isso, um trecho curto pode ser repetido ou pulado.
- Abaixo do `fade_end` (10 mm), a compensação da malha só vale no ponto da retomada. Em
  peças baixas, confira a primeira camada retomada.
- Se não houver ponto livre (peça que ocupa quase toda a mesa), o arquivo não é gerado e o
  console avisa.

## Comandos

```
sudo bash ~/sk1/retomada/instalar.sh              # instala o serviço e a macro
python3 ~/sk1/retomada/sk1_retomada.py --gerar    # gera de novo a partir do estado salvo
journalctl -u sk1-retomada -n 50                  # registro do serviço
python3 ~/sk1/tests/teste_retomada.py             # teste do gerador (sem impressora)
```
