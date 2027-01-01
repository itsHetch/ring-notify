"""Charging light: the chip must end up with the same settings as with the firmware before the sensors were cut (show5)."""
import test_iphone as t
from emu import Emu
RUN, HALT, IDLE = b'\x5a', b'\xa5', b'\0'
def lamp(img, steps, chipid):
    e = Emu(img); reg = {}; log = []; seen = []
    def wr(x):
        r, d = x.r(0) & 255, x.mem_read(x.r(1), x.r(2) & 255)
        for i, v in enumerate(d): reg[r + i] = v
        log.append((r, d)); return 0
    def rd(x):
        r, n = x.r(0) & 255, x.r(2) & 255; x.mem_write(x.r(1), bytes({0: chipid, 1: 0x10}.get(r + i, reg.get(r + i, 0)) for i in range(n))); return 0
    st = {0x83492E: wr, 0x8348F6: rd, 0x829BA0: lambda x: 0, 0x829BCC: lambda x: 0}
    for a in steps: log.clear(); q = e.call(*a, stubs=st); t.ck(q.fault is None, (hex(a[0]), q.fault)); seen.append((dict(reg), list(log)))
    return seen
BOOT = (0x83536E,); COL = lambda c: (0x829922, c); names = {1: 'colour 1 (full)', 2: 'colour 2 (charging)', 3: 'both'}
for cid in (0x25, 0x27):
    for c in (1, 2, 3):
        old, now = lamp(t.show5, (BOOT, COL(c), COL(0xFF)), cid), lamp(t.new, (BOOT, COL(c), COL(0xFF)), cid)
        d = {hex(r): (old[1][0].get(r), now[1][0].get(r)) for r in set(old[1][0]) | set(now[1][0]) if old[1][0].get(r) != now[1][0].get(r)}
        t.ck(old[1][1] == now[1][1] and not d and now[1][1][-1] == (0x7B, RUN), (hex(cid), c, d)); t.ck([x[1] for x in now[2][1]] == [HALT, IDLE], 'off after unplugging')
        print(hex(cid), names[c], '| same commands:', old[1][1] == now[1][1], '| ends in run:', now[1][1][-1] == (0x7B, RUN), '| settings that differ:', d, '| after unplugging:', [x[1].hex() for x in now[2][1]])
