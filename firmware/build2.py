"""Builds the iPhone firmware on top of show5 for hardware RT11_V1.0. Writes a file only; never contacts a ring."""
import os, sys, struct, hashlib, subprocess, tempfile
import build as B
import fwbuild
FULL = os.environ.get('FULL') == '1'                                              # FULL=1: keep heart rate, steps and all pages
OUT = os.path.join(B.H, 'full.bin' if FULL else 'light.bin'); TABLE = 0x846E98
CALLS = {0x82C94E: (0x83A164, 'on_connect'), 0x82C6CE: (0x82F506, 'on_paired'), 0x82D15C: (0x83C2E8, 'on_announce'),
         0x82A8EE: (0x82A768, 'on_reply2'), 0x82AA06: (0x82A6F8, 'on_reply'),
         0x83AC00: (0x83A942, 'on_touch'), 0x83AC42: (0x83A942, 'on_touch'),
         0x8352F6: (0x834C56, 'on_sensor'), 0x835342: (0x834C56, 'on_sensor'), 0x835360: (0x834C56, 'on_sensor')}
if FULL: CALLS = {a: v for a, v in CALLS.items() if v[1] != 'on_sensor'}
def compile_c(at):
    with tempfile.TemporaryDirectory() as t:
        ld, elf = os.path.join(t, 'l.ld'), os.path.join(t, 'o.elf')
        open(ld, 'w').write('SECTIONS { . = %#x; .text : { *(.text*) *(.rodata*) KEEP(*(.table)) } /DISCARD/ : { *(.ARM.*) *(.comment) } }' % at)
        subprocess.run([sys.executable, '-W', 'ignore', '-m', 'ziglang', 'cc', '-target', 'thumb-freestanding-eabi', '-mcpu=cortex_m0', '-Os', '-g', '-ffreestanding', '-fno-builtin',
                        '-fno-sanitize=all', '-fomit-frame-pointer', '-fno-unwind-tables', '-nostdlib', '-Wall', '-Wno-unused-parameter', '-Wl,--no-gc-sections', '-Wl,-T,' + ld, '-Wl,--entry=on_connect', os.path.join(B.H, 'iphone.c'), '-o', elf], check=True)
        e = open(elf, 'rb').read()
    sh, n, sx = struct.unpack_from('<I', e, 32)[0], *struct.unpack_from('<HH', e, 48)
    sec = [struct.unpack_from('<10I', e, sh + 40 * i) for i in range(n)]
    nm = lambda t, o: e[t + o:e.index(b'\0', t + o)].decode()
    code = b''; sy = {}
    for s in sec:
        if s[2] & 2 and s[5]:
            assert nm(sec[sx][4], s[0]) == '.text' and s[1] == 1 and s[3] == at, ('unexpected section', nm(sec[sx][4], s[0]))
            code = e[s[4]:s[4] + s[5]]
        if s[1] == 2:
            for i in range(0, s[5], 16): o, v = struct.unpack_from('<II', e, s[4] + i); sy[nm(sec[s[6]][4], o)] = v
    return code, sy
def build2():
    stock, show5, _, _ = B.build()
    img = fwbuild.Image(show5); at = 0x826400 + len(img.payload); assert at % 4 == 0
    code, sy = compile_c(at); p = bytearray(img.payload); O = lambda a: a - 0x826400; touched = []
    def put(a, old, new): assert bytes(p[O(a):O(a) + len(old)]) == old and len(old) == len(new), hex(a); p[O(a):O(a) + len(new)] = new; touched.append((a, len(new)))
    for a, (old, name) in CALLS.items():
        assert fwbuild.bl_decode(a, p[O(a):O(a) + 4]) == old, hex(a); put(a, bytes(p[O(a):O(a) + 4]), fwbuild.bl_encode(a, sy[name] & ~1))
    put(0x83A52C, b'\x0a\x20', b'\xfc\x20')                                       # memory block 10 -> 252 bytes
    b = lambda a, to: struct.pack('<H', 0xE000 | ((to - a - 4) >> 1) & 0x7FF)
    set_ = lambda a, new: put(a, bytes(p[O(a):O(a) + len(new)]), new)
    RET = b'\x70\x47'
    down = lambda a, r: b'\x10\xb5' + fwbuild.bl_encode(a + 2, 0x832770) + r + b'\x10\xbd'   # push; bl power_down; movs r0; pop
    if not FULL:
        # Green light: every request to switch the sensor on goes through the first line; the second is the only call of the real start.
        set_(0x83380A, RET)
        assert fwbuild.bl_decode(0x83387E, p[O(0x83387E):O(0x833882)]) == 0x835238; set_(0x83387E, b'\xc0\x46\xc0\x46')
        set_(0x827200, b(0x827200, 0x827242))                                         # no minute-by-minute health measurements
        # The sensor chip's "run" command: still allowed for the charging light (0x836D94), no longer for measurements.
        put(0x835C40, b'\x01\x20', b'\x00\x20'); put(0x836FB2, b'\x01\x20', b'\x00\x20')
        # Motion sensor: both functions that switch the chip on now switch it off; tap detection and step counting do nothing.
        set_(0x831CEE, down(0x831CEE, b'\x00\x20')); set_(0x8325E4, down(0x8325E4, b'\x01\x20'))
        set_(0x832258, RET); set_(0x8440E0, RET)
        set_(0x8327CE, b(0x8327CE, 0x8327EA)); set_(0x832810, b(0x832810, 0x8327EA))
        # Touch: time <-> battery, without the steps and heart rate pages.
        put(0x83A9C0, b'\x40\x1c', b'\x00\x1d'); assert p[O(0x83A9CA) + 1] == 0xD0; set_(0x83A9CA, bytes([p[O(0x83A9CA)], 0xD2]))
    put(TABLE, struct.pack('<6I', 0x83A2D3, 0x83A3AB, 0, 0x83A423, 0x83A47F, 0x83A4B9), code[(sy['table'] - at):][:24])
    img.payload = bytes(p) + code + b'\xff' * (-len(code) % 4); img.recompute()
    bad = [m for l, m in img.checks() if l == 'FAIL']; assert not bad, bad
    assert not [m for l, m in img.checks() if l == 'WARN' and 'hw string' not in m], 'size or header warning'
    new = img.build(); ok = set(range(4, 16)) | set(range(0x58, 0x5C)) | set(range(0x1C4, 0x1E4))
    for a, n in touched: ok |= set(range(a - 0x826000 + 0x50, a - 0x826000 + 0x50 + n))
    assert all(show5[i] == new[i] or i in ok for i in range(len(show5))), 'unexpected change'
    return stock, show5, new, at, code, sy
if __name__ == '__main__':
    stock, show5, new, at, code, sy = build2(); open(OUT, 'wb').write(new)
    print('added', len(code), 'bytes at', hex(at), '; end', hex(0x826000 + len(new) - 0x50), '; room left', 0x235AD - (len(new) - 0x50)); print('sha256', hashlib.sha256(new).hexdigest())
