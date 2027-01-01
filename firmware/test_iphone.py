"""Runs the iPhone firmware's own code in the emulator against a simulated iPhone. Never contacts a ring or a phone."""
import sys, struct, random
from collections import deque
from unicorn.arm_const import UC_ARM_REG_SP
import build2 as C
from emu import Emu, SP0
stock, show5, new, AT, CODE, SY = C.build2()
ALLOC = 0x21C000; n = 0
def ck(c, m):
    global n; n += 1
    if not c: print('FAIL', m); sys.exit(1)
UU = lambda h: bytes.fromhex(h.replace('-', ''))[::-1]
ANCS = UU('7905F431-B5CE-4E99-A40F-4B1E122D00D0'); NS = UU('9FBF120D-6301-42D9-8C58-25E699A21DBD'); CP = UU('69D1D8F3-45E1-49A8-9821-9BBDFDAAD9D9'); DS = UU('22EAC6E9-24D6-4BB5-BE44-B36ACE7C7BFB')
G = {0x77:'A',0x7C:'B',0x39:'C',0x5E:'D',0x79:'E',0x71:'F',0x3D:'G',0x76:'H',6:'I',0x1E:'J',0x75:'K',0x38:'L',0x37:'M',0x54:'N',0x3F:'O',0x73:'P',0x67:'Q',0x50:'R',0x6D:'S',0x78:'T',0x3E:'U',0x1C:'V',0x7E:'W',0x6E:'Y',0x5B:'2',0x4F:'3',0x66:'4',0x7D:'6',7:'7',0x7F:'8',0x6F:'9',0x40:'-',0:' '}
class Ring:
    """The ring's code plus a phone: iphone=False behaves like the Android phone."""
    def __init__(s, iphone=True, visible=True, bonded=False, piece=20, heap=True, order=(0, 1, 2), pair_ok=True):
        s.e = Emu(new); s.iphone, s.visible, s.bonded, s.piece, s.order, s.pair_ok = iphone, visible, bonded, piece, order, pair_ok
        s.enc = False; s.ev = deque(); s.screen = []; s.timer = None; s.now = 0; s.notes = {}; s.sent = []; s.sub = set(); s.pairs = 0; s.asked = []; s.fail_write = 0; s.mute = False; s.adv = None
        e = s.e; reg = {}
        def reg_client(x): reg['t'] = x.r(1); x.w8(x.r(0), 1); return 1
        def zalloc(x): reg['n'] = x.r(1); x.mem_write(ALLOC, bytes(x.r(1)) + b'\xA5' * 64); return ALLOC if heap else 0
        r = e.call(0x83A4EE, 0x82CDE7, 1, stubs={0x83C11A: reg_client, 0x12C8A: zalloc}); ck(not r.fault, r); ck(reg['n'] == 252, reg)
        s.cb = struct.unpack('<6I', e.mem_read(reg['t'], 24)); ck(all(AT <= c - 1 < AT + len(CODE) and c & 1 for c in s.cb), s.cb)
        s.st = s.stubs()
    def stubs(s):
        q = s.ev; sp = lambda x, k: x.u32(x.uc.reg_read(UC_ARM_REG_SP) + 4 * k)
        def srv(x):
            ck(x.r(0) == 0 and x.r(1) == 1, 'ids'); ck(x.mem_read(x.r(2), 16) == ANCS, 'wrong service id')
            if s.iphone and (s.visible or s.enc): q.append((1, 0, 2, struct.pack('<HH', 0x30, 0x40))); q.append((0, 0, 2))
            else: q.append((0, 0, 2 if s.iphone else 11))
        def chars(x):
            ck((x.r(2), x.r(3)) == (0x30, 0x40), 'range'); L = [(0x31, 0x32, NS), (0x34, 0x35, CP), (0x37, 0x38, DS)]
            for i in s.order: d, v, u = L[i]; q.append((1, 0, 4, struct.pack('<HHH', d, 0x10, v) + u))
            q.append((0, 0, 6))
        def descs(x):
            for h, u in ((0x33, 0x2902), (0x36, 0x2900), (0x39, 0x2902)): q.append((1, 0, 5, struct.pack('<HH', h, u)))
            q.append((0, 0, 10))
        def write(x):
            h, ln, d = x.r(3), sp(x, 0), x.mem_read(sp(x, 1), 16); d = d[:ln]; ck(x.r(2) == 1, 'write type')
            if not s.enc: q.append((3, 0, 1, h, 0x405, 0)); return
            if h in (0x33, 0x39): ck(d == b'\1\0', d); s.sub.add(h); q.append((3, 0, 1, h, 0, 0)); return
            ck(h == 0x35 and len(d) == 9 and d[0] == 0 and d[5:] == bytes([0, 1, 40, 0]), d.hex()); uid = struct.unpack('<I', d[1:5])[0]; s.asked.append(uid)
            if uid not in s.notes: q.append((3, 0, 1, h, 0x4A2, 0)); return
            q.append((3, 0, 1, h, 0, 0))
            if s.mute: return
            app, title = s.notes[uid]; t = title.encode()[:40]; a = d[:5] + b'\0' + struct.pack('<H', len(app)) + app.encode() + b'\1' + struct.pack('<H', len(t)) + t
            for i in range(0, len(a), s.piece): q.append((4, 0, 1, 0x38, a[i:i + s.piece]))
        def read(x):
            ck((x.r(2), x.r(3), sp(x, 0) & 0xFFFF) == (1, 0xFFFF, 0x2A2B), 'clock request')
            if not s.iphone: q.append((2, 0, 0x40A, 0, b''))
            elif not s.enc: q.append((2, 0, 0x40F, 0, b''))
            else: q.append((2, 0, 0, 0x50, bytes([0xEB, 7, 1, 1, 9, 41, 7, 5, 0, 0]))); q.append((2, 0, 0x40A, 0, b''))
        def pair(x):
            s.pairs += 1; ck(s.iphone, 'must never pair with an Android phone'); q.append(('auth', s.pair_ok))
        def tm(x):
            if x.r(0) != ALLOC: ck(not AT <= x.r(1) < AT + len(CODE), 'our timer, wrong handle'); return      # the ring's own timers
            s.timer = (x.r(1), x.r(2)); ck(x.r(3) == 0 and x.r(1) & 1, 'timer'); x.w32(ALLOC, 0x77)
        def ok(f): return lambda x: f(x) or 0
        return {0x83C162: ok(srv), 0x83C19C: ok(chars), 0x83C210: ok(descs), 0x83C274: ok(write), 0x83C24A: ok(read), 0x83C620: ok(pair), 0x829BA0: ok(tm),
                0x839B16: lambda x: 1, 0x82DB14: lambda x: s.sent.append(x.mem_read(x.r(0), 16)) or 0}
    def call(s, a, *r):
        q = s.e.call(a, *r, stubs=s.st); ck(q.fault is None, (hex(a), r, q.fault)); ck(s.e.mem_read(ALLOC + 252, 64) == b'\xA5' * 64, 'wrote past its memory')
        u = bytes(v & 255 for k, a, z, v in q.periph if k == 'W' and a == 0x40012024)
        for i in range(0, len(u), 18): ck(u[i:i + 4] == b'\x55\xaa\3\1', u.hex()); s.screen.append((s.now, ''.join(G.get(c, '?') for c in u[i + 4:i + 9]), u[i + 9]))
        return q
    def pump(s, hold=None):
        while s.ev:
            v = s.ev.popleft(); k = v[0]; M = 0x218000
            if k == 'auth': s.enc = v[1]; s.bonded |= v[1]; s.call(0x82C64A, 0, 1, 0 if v[1] else 0x105); continue      # original pairing-result handler
            if k == 0: s.call(s.cb[0], v[1], v[2])
            elif k == 1: s.e.mem_write(M, v[3]); s.call(s.cb[1], v[1], v[2], M)
            elif k == 2: s.e.mem_write(M, v[4] or b'\0'); s.five(s.cb[2], v[1], v[2], v[3], len(v[4]), M if v[4] else 0)
            elif k == 3: s.five(s.cb[3], *v[1:])
            elif k == 4: s.e.mem_write(M, v[4] or b'\0'); s.five(s.cb[4], v[1], v[2], v[3], len(v[4]), M)
    def five(s, f, a, b, c, d, x):
        """The fifth argument goes on the stack, where the called function looks for it."""
        s.e.w32(SP0, x); s.call(f & ~1, a, b, c, d)
    def connect(s):
        s.enc = False; s.sub = set(); s.call(0x82C7E6, 0, 2, 0); s.pump()                                            # original connection handler
    def add(s, uid, app, title, cat=4, flags=0, ev=0):
        if ev == 0: s.notes[uid] = (app, title)
        else: s.notes.pop(uid, None) if ev == 2 else None
        if 0x33 in s.sub: s.ev.append((4, 0, 1, 0x32, bytes([ev, flags, cat, 1]) + struct.pack('<I', uid)))
        s.pump()
    def run(s, ms):
        end = s.now + ms
        while s.timer and s.now + s.timer[1] <= end: f, t = s.timer; s.timer = None; s.now += t; s.call(f & ~1); s.pump(); ck(len(s.screen) < 5000, 'runaway')
        s.now = max(s.now, end) if not s.timer else s.now
    def shown(s): r = [t for _, t, _ in s.screen]; s.screen = []; return r

SMS, WA = 'com.apple.MobileSMS', 'net.whatsapp.WhatsApp'
def fresh(**k): r = Ring(**k); r.connect(); return r
T = {}
def test(f): T[f.__name__] = f
@test
def first_pairing():
    for vis in (True, False):
        r = fresh(visible=vis); ck(r.pairs == 1 and r.sub == {0x33, 0x39}, (vis, r.pairs, r.sub)); ck(r.e.u8(0x208C04 + 0x12) == 1, 'phone kind')
    r.connect(); ck(r.sub == {0x33, 0x39} and r.pairs == 2, 'reconnect')
    for o in ((2, 1, 0), (1, 2, 0)): ck(fresh(order=o).sub == {0x33, 0x39}, o)
@test
def pairing_refused():
    r = fresh(pair_ok=False); ck(r.pairs == 1 and not r.sub, r.pairs); r.add(1, SMS, 'X'); r.run(5000); ck(not r.shown(), 'nothing')
@test
def android():
    r = fresh(iphone=False); ck(r.pairs == 0, 'pairs'); m = bytearray(16); m[:8] = bytes([0x72, 0xA5, 0x39, 0x77, 0x38, 0x38, 0, 10]); m[15] = sum(m) & 255
    r.e.mem_write(0x218000, m); r.call(0x82B592, 0x218000); r.call(0x82C2EE); ck(r.shown() == ['CALL '] and r.sent[-1][0] == 0x72, 'app command still works')
@test
def no_memory(): r = Ring(heap=False); r.connect(); r.call(r.cb[5] & ~1, 0); ck(r.pairs == 0 and not r.ev, 'idle')
@test
def call_shown():
    for piece in (1, 7, 20, 200):
        r = fresh(piece=piece); r.add(9, 'com.apple.mobilephone', 'Ahmed 0123', cat=1); r.run(9000); s = r.shown()
        ck(s[:8] == ['CALL ', 'AHMED', 'HMED ', 'MED O', 'ED OI', 'D OI2', ' OI23', 'CALL '], (piece, s)); r.add(9, '', '', cat=1, ev=2); ck(r.shown() == ['     '], 'cleared'); r.run(20000); ck(not r.shown(), 'stopped')
    print('   call:', s[:8])
@test
def call_limits():
    r = fresh(); r.add(9, 'x', 'Ann', cat=1); r.run(300000); s = r.screen; ck(85000 < s[-1][0] < 100000, s[-1]); ck(set(r.shown()) == {'CALL ', 'ANN  '}, 'name')
    r = fresh(); r.add(9, 'x', 'محمد', cat=1); r.run(4000); ck(set(r.shown()) == {'CALL '}, 'arabic')
    r = fresh(); r.mute = True; r.add(9, 'x', 'A', cat=1); r.run(4000); ck(set(r.shown()) == {'CALL '}, 'no answer still shows CALL')
    r = fresh(); r.add(9, 'x', 'Ann', cat=1); r.run(2000); r.shown(); r.call(r.cb[5] & ~1, 0); r.run(60000); ck(r.shown() == ['     '], 'disconnect')
@test
def messages():
    r = fresh(); r.add(1, SMS, 'Mona'); r.run(20000); s = r.shown(); ck(s == ['SMS  ', 'MONA '] * 2 or s == ['MMM  '] or s == ['SMS  ', 'MONA ', 'SMS  ', 'MONA '], s)
    r.add(2, WA, 'Élie Omar'); r.run(30000); s = r.shown(); ck(s[:6] == ['CHAT ', 'ELIE ', 'LIE O', 'IE OM', 'E OMA', ' OMAR'] and len(s) == 12, s); print('   WhatsApp:', s[:6])
    r.add(3, 'com.apple.mobilemail', 'Mail'); r.add(4, 'net.whatsapp.WhatsApp' + 'x' * 60, 'Long'); r.run(20000); ck(r.shown()[0] == 'CHAT ', 'long id')
    r.add(5, 'com.apple.mobilemail', 'Mail'); r.add(6, 'com.apple', 'Mail'); r.add(7, SMS, 'Old', flags=4); r.run(20000); ck(not r.shown(), 'others ignored')
@test
def several():
    r = fresh(); [r.add(i, SMS, 'A%d' % i) for i in range(1, 4)]; r.run(60000); s = r.shown(); ck([x for x in s if x[0] == 'A'] == ['AI   ', 'AI   ', 'A2   ', 'A2   ', 'A3   ', 'A3   '], s)
    r.add(20, SMS, 'Mona'); r.run(500); r.add(21, 'x', 'Ann', cat=1); r.run(3500); ck(r.shown() == ['SMS  ', 'CALL ', 'ANN  ', 'CALL '], 'call wins'); r.add(22, WA, 'Omar'); r.run(3000); ck('CHAT ' not in r.shown(), 'waits')
    r.add(21, '', '', cat=1, ev=2); r.run(9000); ck('OMAR ' in r.shown(), 'after the call')
    r = fresh(); r.mute = True; [r.add(i, SMS, 'B%d' % i) for i in range(30)]; r.mute = False; r.add(99, SMS, 'Mona'); r.run(90000); ck('MONA ' in r.shown(), 'recovers')
    r.notes[50] = None; r.notes.pop(50); r.ev.append((4, 0, 1, 0x32, bytes([0, 0, 4, 1]) + struct.pack('<I', 50))); r.pump(); r.add(51, SMS, 'Omar'); r.run(20000); ck('OMAR ' in r.shown(), 'after an error')
@test
def busy_screen():
    r = fresh(); a = 0x209D3C + 8; r.e.w8(a, r.e.u8(a) | 1); r.add(1, SMS, 'Mona'); r.run(20000); ck(not r.shown() and not r.timer, 'charging')
@test
def clock():
    r = fresh(); f = r.e.mem_read(0x209DB4, 16); ck(f[:8] == bytes([1, 0x27, 1, 1, 9, 0x41, 7, 1]) and f[15] == sum(f[:15]) & 255, f.hex()); ck(r.e.u8(ALLOC + 4) == 1, 'silent')
    r.st[0x827968] = lambda x: r.sent.append(('clock', x.r(0))) or 0; r.st[0x833F84] = r.st[0x8311BA] = r.st[0x82767E] = r.st[0x8274B0] = r.st[0x829EB8] = r.st[0x82772C] = lambda x: 0; r.call(0x82C2EE)
    ck([x for x in r.sent if x[0] != 'clock'] == [] and ('clock', 852111667) in r.sent, r.sent); ck(r.e.u8(ALLOC + 4) == 0, 'back to normal'); r.sent = []
    m = bytearray(16); m[:8] = bytes([1, 0x27, 1, 1, 9, 0x41, 8, 1]); m[15] = sum(m) & 255; r.e.mem_write(0x218000, m); r.call(0x82B592, 0x218000); r.call(0x82C2EE); ck([x[0] for x in r.sent if x[0] != 'clock'] == [0x2F, 1], r.sent)
CHIPS = (0x11, 0x23, 0x28, 0x44, 0x48, 0x15)
def motion(img, chip, start, **kw):
    """Runs start() with every write to the motion chip recorded."""
    e = Emu(img); w = []; tm = []; b = 0x20BDFC; e.w8(b, chip); [e.w8(b + 0x30 + i, 0) for i in range(12)]
    wr = lambda x: w.append((x.r(0) & 255, x.r(1) & 255)) or 0
    st = {a: wr for a in (0x831A08, 0x831910, 0x8319A2, 0x831A6E)}; st.update({0x13146: lambda x: 0, 0x831AA0: lambda x: 0, 0x136BC: lambda x: tm.append('stop') or 0, 0x13694: lambda x: tm.append('run') or 0, 0x827976: lambda x: 5, 0x829BA0: lambda x: 0, 0x827124: lambda x: 0, 0x831A3A: lambda x: 0, 0x8319D4: lambda x: 0, 0x83196E: lambda x: 1})
    r = start(e, b, st); ck(r.fault is None, (hex(chip), r.fault)); return w, tm, e
@test
def motion_off():
    ON = {0x11: (0x20, 0), 0x28: (0x20, 0), 0x44: (0x20, 0)}
    for chip in CHIPS:
        for what in ('start', 'stop', 'wake', 'low', 'config', 'config low', 'tap'):
            def go(e, b, st):
                f = {'start': 3, 'stop': 4, 'wake': 5, 'low': 6}.get(what)
                if f: e.w8(b + 0x30 + f, 1); return e.call(0x8327BC, stubs=st)
                return e.call({'config': 0x831CEE, 'config low': 0x8325E4, 'tap': 0x832258}[what], 2, 1, stubs=st)
            w, tm, e = motion(new, chip, go); w0, tm0, _ = motion(new, chip, lambda e, b, st: e.call(0x832770, stubs=st))
            ck([x for x in w if x != (0x21, 0x87)] in [[y for y in k if y != (0x21, 0x87)] for k in ([], w0, w0 * 2)], ('writes other than power off', hex(chip), what, w)); ck('run' not in tm, 'timer')
            if chip in ON and what not in ('tap',): ck(w and w[-1] == ON[chip], (hex(chip), what, w))
    w, tm, e = motion(show5, 0x44, lambda e, b, st: e.call(0x831CEE, stubs=st)); ck((0x20, 0x32) in w, 'the test must see the old firmware switch it on')
    w, tm, e = motion(show5, 0x44, lambda e, b, st: e.call(0x832258, 2, 1, stubs=st)); ck((0x20, 0x32) in w, 'tap detection was the open door')
@test
def light_off():
    posts = []; S1 = {0x827434: lambda x: posts.append(1) or 0}
    for bit in range(16): r = Emu(new).call(0x83380A, 1 << bit, stubs=S1); ck(r.fault is None and not posts, 'request')
    Emu(show5).call(0x83380A, 1, stubs=S1); ck(posts, 'the test must see the old firmware ask')
    on = []; e = Emu(new); S2 = {0x835238: lambda x: on.append(1) or 0}
    e.call(0x83383E, 0x10003, 1, stubs=S2); ck(not on, 'start message'); Emu(show5).call(0x83383E, 0x10003, 1, stubs=S2); ck(on, 'old firmware starts')
    def chip(img, a, *r, mask=0):
        """Every byte written to the light sensor chip while the ring's own function runs."""
        e = Emu(img); w = []; e.w16(0x20C07C, mask)
        def wr(x): w.append((x.r(0) & 255, x.mem_read(x.r(1), x.r(2) & 255))); return 0
        def rd(x): x.mem_write(x.r(1), b'\x25' if x.r(0) & 255 == 0 else b'\x30' * max(1, x.r(2) & 255)); return 0
        q = e.call(a, *r, stubs={0x83492E: wr, 0x8348F6: rd, 0x829BA0: lambda x: 0, 0x829BCC: lambda x: 0}); ck(q.fault is None, (hex(a), q.fault)); return w
    RUN, HALT, IDLE = (0x7B, b'\x5a'), (0x7B, b'\xa5'), (0x7B, b'\0')
    ways = {'start-up': (0x83536E,), 'finger check': (0x8352E6,), 'close last': (0x8352FC, 1), 'heart rate': (0x835238, 1), 'oxygen': (0x835238, 0x20), 'factory': (0x835238, 0x40), 'before restart': (0x83537A,)}
    for name, a in ways.items():
        m = 1 if name == 'close last' else 0; old, now = chip(show5, *a, mask=m), chip(new, *a, mask=m)
        ck(now[-1] == IDLE and (name in ('heart rate', 'oxygen', 'factory') or now[-2:] == [HALT, IDLE]), (name, now[-4:])); ck(RUN not in now, (name, now)); ck((RUN in old) == (name != 'before restart'), ('old firmware', name, old[-3:]))
    print('    chip commands at start-up, before:', len(chip(show5, 0x83536E)), 'writes ending in run (5a); now:', len(chip(new, 0x83536E)), 'ending in', [x[1].hex() for x in chip(new, 0x83536E)[-2:]])
@test
def no_measurements():
    for img, off in ((show5, False), (new, True)):
        for minute in (0, 30, 32, 5):
            e = Emu(img); got = []; mark = lambda k: (lambda x: got.append(k) or 0); e.w32(0x209D08, 1); e.w32(0x208C08, 852076800 + minute * 60 - 1); e.w8(0x208CAA, 1); e.w8(0x208CA8, 3); e.w8(0x208B8C - 0xA0 + 0xC, 5)
            st = {a: mark(k) for a, k in ((0x833ED8, 'hr'), (0x833C40, 'oxygen'), (0x834784, 'sleep hr'), (0x8345EE, 'stress'), (0x8311BA, 'minute'))}; st.update({a: (lambda x: 0) for a in (0x82892A, 0x833F84, 0x82954A, 0x82716C, 0x82755A)}); st[0x827976] = lambda x: x.u32(0x208C08)
            r = e.call(0x8271AE, stubs=st); ck(r.fault is None, r.fault); ck('minute' in got, got); ck((got == ['minute']) == off, (off, minute, got))
@test
def touch_pages():
    def go(img, page, last, events):
        e = Emu(img); e.w8(0x20CA49, page); e.w8(0x20CA41, last); out = []
        for v in events: r = e.call(0x83A942, v, stubs={0x838268: lambda x: 0, 0x835366: lambda x: 0, 0x827976: lambda x: 9}); ck(r.fault is None, r.fault); out.append(e.u8(0x20CA49))
        return out
    ck(go(show5, 1, 1, [0x11] * 4) == [2, 3, 5, 1], 'old'); print('    pages by touch, before: 1 2 3 5, now:', go(new, 1, 1, [0x11] * 4))
    seg = {0x3F: 0, 6: 1, 0x5B: 2, 0x4F: 3, 0x66: 4, 0x6D: 5, 0x7D: 6, 7: 7, 0x7F: 8, 0x6F: 9}
    for level in (100, 87, 53, 5):
        e = Emu(new); e.w32(0x20CA50, 0x2085E5); r = e.call(0x837FD6, 5, 0, stubs={0x839B16: lambda x: 1, 0x828A5C: lambda x: level}); u = bytes(v & 255 for k, a, z, v in r.periph if k == 'W' and a == 0x40012024)
        ck(u[4] == 0x49 and int(''.join(str(seg[c]) for c in u[5:9] if c in seg)) == level, (level, u.hex()))
    ck(go(new, 1, 1, [0x11] * 4) == [5, 1, 5, 1], 'new'); ck(go(new, 1, 1, [0x11, 0xF, 0xF]) == [5, 5, 5], 'wake keeps the page'); ck(go(new, 3, 0, [0xF, 0x11]) == [1, 5], 'after start-up')
    for a in range(7):
        for l in range(7):
            for v in (0xF, 0x11):
                x = go(new, a, l, [v, 0x11, 0xF, 0x11]); ck(all(y in (1, 5) for y in x[1:]), (a, l, v, x))
def press(r, ms=100):
    """One press, run through the ring's own touch code: pressed, its 250 ms timer, released."""
    T = 0x2085F0; r.e.w8(T + 9, 1); r.e.w8(T + 8, 1); r.e.w8(T + 10, 0); left = ms; go = True; r.pages = []
    st = dict(r.st); own = r.st[0x829BA0]; again = []
    def tm(x):
        if x.r(1) == 0x83ABD3: again.append(1); return 0
        return own(x)
    r.st = {**r.st, 0x829BA0: tm, 0x838268: lambda x: (r.pages.append(x.r(1)), x.w16(0x2085F0, 5000), x.w32(0x2085F4, 1000 + r.now // 1000)) and 0 if x.r(0) == 0xF else 0,   # the page is drawn: on for 5 s
            0x835366: lambda x: 0, 0x827976: lambda x: 1000 + r.now // 1000}
    while go:
        t = r.now + 250; left -= 250
        while r.timer and r.now + r.timer[1] <= t: f, d = r.timer; r.timer = None; r.now += d; r.call(f & ~1); r.pump()
        r.now = t
        if left <= 0: r.e.w8(T + 8, 0)
        again.clear(); r.call(0x83ABD2); r.pump(); go = bool(again)
    r.st = st
def with_clock(r): r.st[0x827976] = lambda x: 1000 + r.now // 1000; r.e.w8(0x20CA49, 1); return r
@test
def press_dismiss():
    for ms in (100, 400, 1200):
        r = with_clock(fresh()); r.add(1, WA, 'Omar Hassan'); r.run(4000); ck(r.shown()[:2] == ['CHAT ', 'OMAR '], 'showing'); press(r, ms); ck(r.shown()[-1] == '     ' and not r.pages, (ms, 'gone', r.pages)); r.run(20000); ck(not r.shown(), 'stays gone')
        press(r, 100); ck(r.pages == [1] and not r.shown(), ('then the clock', r.pages)); r.run(3000); ck(not r.shown(), 'not shown again')
    r = with_clock(fresh()); r.add(1, SMS, 'Mona'); r.run(500); r.add(2, WA, 'Omar'); r.run(500); r.shown(); press(r); r.run(3000); s = r.shown(); ck(s[0] == '     ' and 'CHAT ' in s and 'OMAR ' in s and 'MONA ' not in s, ('the next one follows', s))
@test
def press_missed():
    for ms in (100, 400, 1200):
        r = with_clock(fresh()); r.add(1, SMS, 'Mona'); r.run(8000); r.add(2, WA, 'Omar'); r.run(60000); r.shown(); press(r, ms); ck(not r.pages, ('no clock yet', r.pages)); r.run(20000); s = r.shown(); ck(s == ['CHAT ', 'OMAR '] * 2, (ms, 'last one', s))
        press(r); ck(r.pages == [1], ('then clock', r.pages)); r.run(1000); press(r); ck(r.pages == [2 if C.FULL else 5], ('then the next page', r.pages)); ck(not r.shown(), 'once')
    print('    press after a missed message:', s[:2], 'then clock, then battery')
    r = with_clock(fresh()); r.add(1, SMS, 'Mona'); r.run(60000); r.shown(); press(r); r.run(1000); press(r); ck(r.shown()[-1] == '     ' and not r.pages, 'dismiss the repeat'); r.run(9000); press(r); ck(r.pages == [1], 'clock')
    r = with_clock(fresh()); r.add(1, SMS, 'Mona'); r.run(60000); r.add(1, '', '', ev=2); r.shown(); press(r); ck(r.pages == [1] and not r.shown(), 'read on the iPhone')
    r = with_clock(fresh()); r.add(1, SMS, 'Mona'); r.run(60000); r.call(r.cb[5] & ~1, 0); r.connect(); r.add(1, '', '', ev=2); r.shown(); press(r); r.run(9000); ck('MONA ' in r.shown(), 'kept after losing the iPhone')
    r = with_clock(fresh()); r.add(1, 'com.apple.mobilemail', 'Mail'); r.run(9000); press(r); ck(r.pages == [1] and not r.shown(), 'other apps do not count')
    r = with_clock(fresh()); press(r); ck(r.pages == [1], 'nothing missed')
@test
def missed_calls():
    P = 'com.apple.mobilephone'
    def call(r, uid, who, missed): r.add(uid, P, who, cat=1); r.run(6000); r.add(uid, '', '', cat=1, ev=2); [r.add(uid + 1, P, who, cat=2) for _ in range(missed)]; r.run(8000); return r
    for ms in (100, 400, 1200):
        r = call(with_clock(fresh()), 10, 'Ann', 1); s = r.shown(); ck(s[-1] == '     ', ('not played by itself', s)); press(r, ms); r.run(20000); s = r.shown(); ck(s == ['CALL ', 'ANN  '] * 2 and not r.pages, (ms, s, r.pages)); press(r); ck(r.pages == [1], 'then clock')
    print('    press after a missed call:', s[:2], 'then clock')
    r = call(with_clock(fresh()), 10, 'Ann', 0); r.shown(); press(r); ck(r.pages == [1] and not r.shown(), 'an answered call is not missed')
    r = call(with_clock(fresh()), 10, 'Ann', 1); r.add(11, '', '', cat=2, ev=2); r.shown(); press(r); ck(r.pages == [1], 'cleared on the iPhone')
    r = call(with_clock(fresh()), 10, 'Ann', 1); r.add(20, WA, 'Omar'); r.run(60000); r.shown(); press(r); r.run(9000); ck(r.shown()[:2] == ['CHAT ', 'OMAR '], 'the later one wins')
    r = with_clock(fresh()); r.add(20, WA, 'Omar'); r.run(60000); call(r, 30, 'Ann', 1); r.shown(); press(r); r.run(9000); ck(r.shown()[:2] == ['CALL ', 'ANN  '], 'the later one wins')
    r = with_clock(fresh()); r.add(40, WA, 'Mona', cat=2); r.run(9000); ck(not r.shown(), 'WhatsApp call'); press(r); r.run(9000); ck(r.shown()[:2] == ['CALL ', 'MONA '], 'WhatsApp missed call')
    r = with_clock(fresh()); r.add(10, P, 'Ann', cat=1); r.run(3000); r.add(11, P, 'Ann', cat=2); r.run(2000); r.add(10, '', '', cat=1, ev=2); r.run(4000); r.shown(); press(r); r.run(9000); ck(r.shown()[:2] == ['CALL ', 'ANN  '], 'missed notice before the ringing ends')
    r = with_clock(fresh()); r.add(10, P, 'Ann', cat=1); r.run(3000); r.add(50, SMS, 'Mona'); r.run(2000); r.add(10, '', '', cat=1, ev=2); r.add(11, P, 'Ann', cat=2); r.run(30000); s = r.shown(); ck('MONA ' in s, 'message after the call'); press(r); r.run(9000); ck(r.shown()[:2] == ['CALL ', 'ANN  '], 'then the call by press')
@test
def call_seen():
    P = 'com.apple.mobilephone'
    for ms in (100, 400, 1200):
        for wait in (300, 6000):
            r = with_clock(fresh()); r.add(10, P, 'Ann', cat=1); r.run(wait); r.shown(); press(r, ms); ck(r.shown()[-1] == '     ' and not r.pages, ('off', ms, wait)); r.run(20000); ck(not r.shown(), 'stays off while it rings')
            r.add(10, '', '', cat=1, ev=2); r.add(11, P, 'Ann', cat=2); r.run(9000); ck(not r.shown(), 'quiet'); press(r); ck(r.pages == [1] and not r.shown(), ('seen, so not missed', r.pages))
            r.add(12, P, 'Omar', cat=1); r.run(6000); ck('OMAR ' in r.shown(), 'next call shows'); r.add(12, '', '', cat=1, ev=2); r.add(13, P, 'Omar', cat=2); r.run(9000); r.shown(); press(r); r.run(9000); ck(r.shown()[:2] == ['CALL ', 'OMAR '], 'next one, no press: missed')
    r = with_clock(fresh()); r.add(10, P, 'Ann', cat=1); r.run(3000); press(r); r.add(10, '', '', cat=1, ev=2); r.run(9000); r.add(12, P, 'Omar', cat=1); r.run(6000); r.add(12, '', '', cat=1, ev=2); r.add(13, P, 'Omar', cat=2); r.run(9000); r.shown(); press(r); r.run(9000); ck(r.shown()[:2] == ['CALL ', 'OMAR '], 'pressed and answered, then a later missed call')
    r = with_clock(fresh()); r.add(10, P, 'Ann', cat=1); r.run(3000); press(r); r.shown(); r.add(50, SMS, 'Mona'); r.run(9000); ck('MONA ' in r.shown(), 'a message after the press still shows')
    r = with_clock(fresh()); r.add(50, SMS, 'Mona'); r.run(60000); r.add(10, P, 'Ann', cat=1); r.run(3000); press(r); r.add(10, '', '', cat=1, ev=2); r.add(11, P, 'Ann', cat=2); r.run(9000); r.shown(); press(r); r.run(9000); ck(r.shown()[:2] == ['SMS  ', 'MONA '], 'an older missed message is still kept')
@test
def press_other():
    r = with_clock(fresh()); r.mute = True; r.add(1, SMS, 'Mona'); r.mute = False; r.add(9, 'x', 'Ann', cat=1); r.run(3000); ck('ANN  ' in r.shown(), 'call'); r.shown(); press(r); r.run(4000); s = r.shown(); ck(s[0] == '     ' and 'CALL ' not in s and not r.pages, ('call off the screen', s))
    r = with_clock(fresh()); r.add(1, SMS, 'Mona'); r.run(60000); r.shown(); a = 0x209D3C + 8; r.e.w8(a, r.e.u8(a) | 1); press(r); ck(not r.shown() and not r.pages, 'charging'); r.e.w8(a, r.e.u8(a) & ~1); press(r); r.run(5000); ck('MONA ' in r.shown(), 'still there after charging')
    r = with_clock(Ring(heap=False)); press(r); ck(r.pages == [1], 'no memory: as before')
    r = with_clock(fresh()); r.add(1, SMS, 'محمد'); r.run(60000); r.shown(); press(r); r.run(9000); ck(set(r.shown()) == {'SMS  '}, 'Arabic name: label')
    r = with_clock(fresh()); press(r, 2500); ck(not r.shown(), 'long'); r.add(1, SMS, 'Mona'); r.run(60000); r.shown(); press(r, 2500); r.run(200); r.run(9000); ck('MONA ' in r.shown(), 'long press'); press(r); ck(r.pages == [1], ('press after a long one works', r.pages))
@test
def announcement():
    r = Ring(); out = []; r.st[0x83C2E8] = lambda x: out.append((x.r(0), x.mem_read(x.r(2), x.r(1)))) or 0
    for name in (b'R11_AD02', b'COLMI Ring 2', b'R1'):
        out.clear(); r.st[0x3F804] = None; b = 0x208520; r.e.mem_write(b, b'' + bytes([len(name) + 1, 9]) + name + bytes(26 - len(name))); r.call(SY['on_announce'] & ~1, 0x261, 31, b)
        d = out[0][1]; k = 5 + len(name); ck(d[:k] == b'' + bytes([len(name) + 1, 9]) + name, d.hex()); ck(d[k:] == (b'' + ANCS + bytes(31))[:31 - k] if k + 18 <= 31 else d[k:] == bytes(31 - k), d.hex())
@test
def garbage():
    rnd = random.Random(5)
    for _ in range(6):
        r = fresh(piece=rnd.choice((3, 20)))
        for i in range(120):
            h = rnd.choice((0x32, 0x38, 0x38, 0x99)); d = bytes(rnd.choice((0, 0, 1, 2, 4, rnd.randrange(256))) for _ in range(rnd.randrange(0, 60))); r.ev.append((4, 0, 1, h, d)); r.notes[rnd.randrange(3)] = (rnd.choice((SMS, WA, 'q')), 'Z' * rnd.randrange(60)); r.pump(); r.run(rnd.randrange(900))
        r.connect(); r.shown(); r.run(200000); r.shown(); r.add(7, SMS, 'Mona'); r.run(20000); ck('MONA ' in r.shown(), 'works after rubbish')
if __name__ == '__main__':
    for k in (sys.argv[1:] or T): T[k](); print('passed:', k, flush=True)
    print(n, 'checks passed')
