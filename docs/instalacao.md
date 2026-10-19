# Instalação do sistema novo

Teste primeiro num **cartão microSD**, com o eMMC original guardado fora da placa.
Se algo der errado, basta recolocar o eMMC.

## Antes de começar

- Configurações atuais salvas em `../extraidos/impressora/klipper_config_atual.tgz`.
- Firmware de fábrica da placa-mãe em `../Arquivos Originais/mks_skipr_mini.bin`.
- O firmware de fábrica da toolhead ainda **não** foi copiado: fazer isso antes de
  gravar a toolhead (ver `firmware.md`).

## 1. Gravar o Armbian no microSD

- Imagem oficial: Armbian `mkspi`, Debian 13 (trixie), minimal, kernel `current`
  (https://www.armbian.com/mks-pi/ → `Trixie_current_minimal`).
- Conferir o SHA-256 e gravar com balenaEtcher ou Armbian Imager.

## 2. Primeiro boot

1. Desligar a impressora, retirar o módulo eMMC da MKS PI e inserir o microSD.
2. **Rede no primeiro boot:** o Wi-Fi da SK1 (AP6212 em SDIO) só funciona depois
   do overlay `system/sk1-wifi.dts`. Opções:
   - cabo de rede na porta Ethernet (PHY interno de 100M, já ativo no DTB do Armbian); ou
   - preparar a imagem no PC com o overlay e o firmware já incluídos (a fazer).
3. Entrar por SSH como `root` (senha inicial do Armbian: `1234`), concluir o
   assistente e criar o usuário **`mks`**.

## 3. Instalar

```bash
# do PC, copiar o repositório para a impressora
scp -r sk1 mks@IP:/home/mks/sk1
# na impressora
sudo /home/mks/sk1/scripts/install.sh
sudo reboot
```

O `install.sh`:
- ativa a UART1 (tela) e o Wi-Fi (overlay + firmware do AP6212);
- instala Klipper e Moonraker na última versão estável (tag), Mainsail (release
  estável), timelapse, Katapult (ferramenta) e Shake&Tune;
- cria `~/printer_data` com a configuração deste repositório e os links antigos
  que a tela usa (`~/klipper_config`, `~/klipper_logs`, `~/gcode_files`);
- liga o `twotrees_compat` ao Klipper sem alterar o repositório dele;
- instala a tela (`mksclient`) e roda `harden.sh`.

## 4. Firmwares

Ver `firmware.md`. Até gravar as placas, o Klipper novo não conecta a elas
(a versão do firmware precisa ser a mesma do Klipper).

## 5. Conferir

- Mainsail em `http://IP/`, Klipper "Ready", temperaturas dos 3 processadores.
- Tela: página inicial, temperaturas, mover eixos, lista de arquivos.
- `G28`, `Z_TILT_ADJUST`, `BED_MESH_CALIBRATE ADAPTIVE=1`, impressão de teste.

## Voltar ao sistema antigo

Desligar, tirar o microSD e recolocar o eMMC. Se as placas já tiverem firmware
novo, regravar os de fábrica (ver `firmware.md`).
