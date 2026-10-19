#!/usr/bin/env python3
"""Corrige o laço sem pausa da thread handle_preview do mksclient.

Original (endereços do Ghidra; arquivo = endereço - 0x100000):

    0x3b70ac  adrp x0, 0x58e000         ; &start_thumbs
    0x3b70b0  add  x0, x0, #0x60e
    0x3b70b4  ldrb w0, [x0]
    0x3b70b8  cmp  w0, #0
    0x3b70bc  b.eq 0x3b70ac             ; volta sem pausa: 100% de um núcleo

Corrigido:

    0x3b70ac  adrp x0, 0x58e000
    0x3b70b0  ldrb w0, [x0, #0x60e]
    0x3b70b4  cbnz w0, 0x3b70c0         ; miniatura pedida: segue como antes
    0x3b70b8  bl   0x4c0428             ; senão dorme 10 ms ...
    0x3b70bc  b    0x3b70ac             ; ... e olha de novo

    0x4c0428  mov  w0, #10000           ; json_add_an_announcement_feed: nunca
    0x4c042c  b    0x3a5e80             ; chamada; vira usleep(10000) e volta

Uso: patch_mksclient.py ORIGINAL SAIDA
Requer: capstone, keystone-engine.
"""
import hashlib
import sys

import capstone
import keystone

BASE = 0x100000  # endereço Ghidra -> deslocamento no arquivo
ORIGINAL_SHA256 = "d79733b8e4ddee399cc5555997c6da4813c6fc246d3245d0968be1935d8feb67"

LOOP = 0x3b70ac
CAVE = 0x4c0428
USLEEP_PLT = 0x3a5e80

PATCHES = [
    (LOOP, ["adrp x0, 0x58e000", "add x0, x0, #0x60e", "ldrb w0, [x0]",
            "cmp w0, #0", f"b.eq {LOOP:#x}"],
           ["adrp x0, 0x58e000", "ldrb w0, [x0, #0x60e]", f"cbnz w0, {LOOP + 0x14:#x}",
            f"bl {CAVE:#x}", f"b {LOOP:#x}"]),
    (CAVE, None,
           ["mov w0, #10000", f"b {USLEEP_PLT:#x}"]),
]


def asm(lines, addr):
    ks = keystone.Ks(keystone.KS_ARCH_ARM64, keystone.KS_MODE_LITTLE_ENDIAN)
    code = b""
    for line in lines:
        enc, _ = ks.asm(line, addr + len(code))
        code += bytes(enc)
    return code


def disasm(data, addr):
    cs = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_ARM)
    return [f"{i.address:#x}  {i.mnemonic} {i.op_str}" for i in cs.disasm(data, addr)]


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    src, dst = sys.argv[1:]
    data = bytearray(open(src, "rb").read())
    if hashlib.sha256(data).hexdigest() != ORIGINAL_SHA256:
        sys.exit("Este não é o mksclient original esperado (SHA-256 diferente).")
    for addr, expected, new in PATCHES:
        off = addr - BASE
        if expected is not None:
            want = asm(expected, addr)
            if bytes(data[off:off + len(want)]) != want:
                sys.exit(f"Bytes originais em {addr:#x} não conferem")
        code = asm(new, addr)
        data[off:off + len(code)] = code
        print("\n".join(disasm(bytes(data[off:off + len(code)]), addr)))
        print()
    open(dst, "wb").write(data)
    print(f"{dst}: SHA-256 {hashlib.sha256(data).hexdigest()}")


if __name__ == "__main__":
    main()
