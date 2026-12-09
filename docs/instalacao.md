# Instalação do sistema novo

Teste primeiro num **cartão microSD**, com o eMMC original guardado fora da placa.
Se algo der errado, basta recolocar o eMMC.

## Antes de começar

- Configurações atuais salvas em `../extraidos/impressora/klipper_config_atual.tgz`.
- Firmware de fábrica da placa-mãe em `../Arquivos Originais/mks_skipr_mini.bin`.
- O firmware de fábrica da toolhead ainda **não** foi copiado: fazer isso antes de
  gravar a toolhead (ver `firmware.md`).

## 1. Gravar a imagem preparada no microSD

Imagem: `../imagem/sk1-armbian-trixie-AAAAMMDD.img` (+ `.sha256`).
É a imagem oficial do Armbian `mkspi` (Debian 13, kernel 6.18, assinatura do
Armbian conferida) com os ajustes da SK1 já gravados:

| Onde | O quê |
|---|---|
| `/boot/armbianEnv.txt` | `overlays=rk3328-mkspi-disable-lcd-spi` (desliga a LCD SPI da MKS PI e ativa a UART1 da tela) e `user_overlays=sk1` |
| `/boot/overlay-user/sk1.dtbo` | Wi-Fi AP6212 na SDIO1, SPI0 como na fábrica e ramoops (1 MiB em 0x30000000 que guarda o oops/pânico do kernel; `system/sk1.dts`, atualizar com `sudo bash ~/sk1/system/overlay-atualiza.sh`) |
| `/boot/sk1-wifi.txt` | nome e senha do Wi-Fi (você preenche) |
| `/usr/lib/firmware/brcm/` | calibração do AP6212 (o firmware em si vem do Armbian) |
| serviço `sk1-wifi-setup` | aplica o `sk1-wifi.txt` no boot e apaga a senha do cartão |
| `/opt/sk1` | este repositório |

Gravar com balenaEtcher (ou Armbian Imager / Win32DiskImager).

**Não grave a partir de uma pasta do OneDrive** (a "Área de Trabalho" é do
OneDrive): o gravador do balenaEtcher roda como administrador e falha ao ler
arquivos sincronizados ("The writer process ended unexpectedly"). Copie a
imagem para uma pasta local, como `Downloads`, e confira o SHA-256 antes:
`Get-FileHash arquivo.img -Algorithm SHA256` no PowerShell.

## 2. Configurar o Wi-Fi (no Windows)

1. Depois de gravar, retire e recoloque o cartão no PC. Aparece uma unidade
   chamada **ARMBI_BOOT**.
2. Abra `sk1-wifi.txt` no Bloco de Notas, preencha `SSID=` e `SENHA=` e salve.
3. Ejete o cartão.

A senha nunca passa por outro lugar: ela vai do cartão direto para a configuração
do sistema e é apagada do `sk1-wifi.txt` no primeiro boot. Para trocar de rede
depois, edite o arquivo de novo e reinicie.

## 3. Primeiro boot

1. Desligar a impressora, retirar o módulo eMMC da MKS PI e inserir o microSD.
2. Ligar e aguardar ~2 minutos (o primeiro boot expande a partição).
3. Achar o IP no roteador (o Wi-Fi da placa é o mesmo; o roteador costuma
   repetir o IP de antes, `192.168.1.100`).
4. `ssh root@IP` (senha inicial do Armbian: `1234`). O assistente pede uma
   senha nova para o root e cria um usuário: crie o **`mks`**.

## 4. Instalar

```bash
sudo /opt/sk1/scripts/install.sh
sudo reboot
```

O `install.sh` copia o repositório para `/home/mks/sk1` e:
- confere os ajustes da placa (`system/board-setup.sh`);
- instala Klipper (master), Moonraker na última versão estável (tag), Voyager UI (porta 80,
  versão conferida pelo SHA-256), timelapse e Katapult (ferramenta);
- cria `~/printer_data` com a configuração deste repositório;
- instala a tela (`sk1-tela`, com o Pillow no `klippy-env`);
- liga os registros persistentes e o watchdog (`system/logs-watchdog.sh`);
- faz o watchdog do RK3328 usar o 1º reset global, que reinicia a placa de verdade (`system/watchdog-reset.sh`; teste: `sudo bash ~/sk1/system/teste-watchdog.sh`, com a impressora parada);
- roda `harden.sh` (SSH passa a aceitar só a chave).

## 5. Firmwares

Ver `firmware.md`. Até gravar as placas, o Klipper novo não conecta a elas
(a versão do firmware precisa ser a mesma do Klipper).

## 6. Conferir

- Voyager UI em `http://IP/`, Klipper "Ready", temperaturas dos 3 processadores.
- Tela: página inicial, temperaturas, mover eixos, lista de arquivos.
- `G28`, `Z_TILT_ADJUST`, `BED_MESH_CALIBRATE ADAPTIVE=1`, impressão de teste.

## Voltar ao sistema antigo

Desligar, tirar o microSD e recolocar o eMMC. Se as placas já tiverem firmware
novo, regravar os de fábrica (ver `firmware.md`).

## Gerar a imagem de novo

Depois de mudar o repositório (e commitar), no Ubuntu/WSL com `pyfatfs`,
`e2fsprogs`, `dtc` e `git`:

```bash
python3 scripts/build_image.py Armbian_..._Mkspi_trixie_current_..._minimal.img sk1.img
```
