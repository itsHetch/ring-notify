"""Builds the show5 firmware for hardware RT11_V1.0 from the maker's RT11_1.00.26_250514 file. Writes a file only; never contacts a ring."""
import os, sys, struct, hashlib
H = os.path.dirname(os.path.abspath(__file__)); T = os.path.join(H, '../refs/colmi-ring-firmware/tools'); sys.path.insert(0, T)
import fwbuild, thumbasm
STOCK = os.path.join(H, '../original/RT11_1.00.26_250514.bin'); OUT = os.path.join(H, 'show5.bin')
SHA = 'd0f35cb6439d7dc8b0ad0c5db2d9c8632f5bcf21cbc14bea33d1b3c4c53eaee4'; HOOK = 0x82C364; STUB = 0x829F40
def build():
    stock = open(STOCK, 'rb').read()
    assert hashlib.sha256(stock).hexdigest() == SHA, 'not the expected original file'
    img = fwbuild.Image(stock)
    assert img.build() == stock and not img.trailer
    assert not [m for l, m in img.checks() if l == 'FAIL'], img.checks()
    at = 0x826400 + len(img.payload); pad = -at % 4; at += pad
    code, syms = thumbasm.assemble(open(os.path.join(H, 'show5.s')).read(), at)
    o = HOOK - 0x826400
    assert fwbuild.bl_decode(HOOK, img.payload[o:o + 4]) == STUB, 'hook place differs'
    assert img.payload[STUB - 0x826400:][:2] == b'\x70\x47'
    p = bytearray(img.payload); p[o:o + 4] = fwbuild.bl_encode(HOOK, at)
    img.payload = bytes(p) + b'\xff' * pad + bytes(code)
    img.recompute()
    assert not [m for l, m in img.checks() if l == 'FAIL'], img.checks()
    assert at + len(code) <= 0x84A000
    new = img.build()
    d = [i for i in range(len(stock)) if stock[i] != new[i]]
    ok = set(range(4, 16)) | set(range(0x58, 0x5C)) | set(range(0x1C4, 0x1E4)) | set(range(HOOK - 0x826000 + 0x50, HOOK - 0x826000 + 0x54))
    assert set(d) <= ok, 'unexpected change'
    return stock, new, at, bytes(code)
if __name__ == '__main__':
    stock, new, at, code = build(); open(OUT, 'wb').write(new)
    print('added', len(code), 'bytes at', hex(at), '; file', len(stock), '->', len(new)); print('sha256', hashlib.sha256(new).hexdigest())
    for l, m in fwbuild.Image(new).checks(): print(l, m)
