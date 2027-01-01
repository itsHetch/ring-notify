/* iPhone part of the ring firmware: the ring reads notifications from the iPhone (Apple's ANCS) and the time (CTS).
   Uses only functions the original firmware already contains. State lives in the memory block that the original
   "Service Changed" client allocated (size raised to 252 bytes by build2.py); that client is replaced by this one. */
typedef unsigned char u8; typedef unsigned short u16; typedef unsigned int u32;
#define F(a, r, ...) ((r (*)(__VA_ARGS__))((a) | 1))
#define FIND_SERVICE   F(0x83c162, u32, u32, u32, const u8 *)                      /* conn, client, uuid128 */
#define FIND_CHARS     F(0x83c19c, u32, u32, u32, u32, u32)                        /* conn, client, first, last */
#define FIND_DESCS     F(0x83c210, u32, u32, u32, u32, u32)
#define WRITE          F(0x83c274, u32, u32, u32, u32, u32, u32, const u8 *)       /* conn, client, 1, handle, size, data */
#define READ_UUID      F(0x83c24a, u32, u32, u32, u32, u32, u32, const u8 *)
#define PAIR           F(0x83c620, u32, u32)
#define TIMER_START    F(0x829ba0, void, u32 *, void *, u32, u32)
#define SCREEN_BUSY    F(0x828bd4, u32, void)
#define SCREEN_SEND    F(0x83a70e, void, const u8 *, u32)
#define COMMAND        F(0x82b592, void, u8 *)
#define PHONE_IS       F(0x82768c, void, u32)
#define SET_ADV        F(0x83c2e8, u32, u32, u32, u8 *)
#define PAGE_CHANGE    F(0x83a942, void, u32)
#define TOUCH ((volatile u8 *)0x2085f0)                                            /* +8 still pressed, +10 quarter seconds so far */
#define PAIRED_ORIG    F(0x82f506, u32, u32, u32)
#define REPLY2_ORIG    F(0x82a768, void, u32, u32)
#define REPLY_ORIG     F(0x82a6f8, void, u32, u8 *, u32)
#define CLIENT (*(volatile u8 *)0x2085e4)
#define SCREEN ((volatile u8 *)0x20ca48)

enum { NONE, SERVICE, CHARS, DESCS, SUB_DATA, SUB_NEWS, READY, PROBE, PAIRING };
enum { QUEUE = 4, TITLE = 40, APP = 24, STEP = 600, EDGE = 1500, RING = 90000 };

typedef struct {
    u32 timer;                                   /* must survive a new connection */
    volatile u8 silent, showing, calling, ok;    /* showing: 0 no, 1 message, 2 call */
    volatile u8 step, rounds, count; u8 label;
    u32 shown;
    u8 name[TITLE];
    u8 missed, kept, kept_label, known;          /* last message not seen yet; known: its uid is of this connection */
    u32 kept_uid;
    u8 keep[TITLE];
    u8 phase, conn, pairs, busy;                 /* from here cleared for every connection */
    u16 first, last, news, control, data, news_on, data_on, need;
    u32 call, uid[QUEUE], now;
    u8 is_call[QUEUE], waiting, now_call, field, at;
    u16 left; u8 titled, seen, acked, used;             /* used: this press already did its job */
    u8 app[APP], title[TITLE];
} State;
_Static_assert(sizeof(State) <= 252, "state too big");
#define S (*(State *volatile *)0x20ca38)

static const u8 ancs[16] = {0xD0,0x00,0x2D,0x12,0x1E,0x4B,0x0F,0xA4,0x99,0x4E,0xCE,0xB5,0x31,0xF4,0x05,0x79};
static const u8 labels[3][5] = {{0x39,0x77,0x38,0x38,0}, {0x6D,0x37,0x6D,0,0}, {0x39,0x76,0x77,0x78,0}};   /* CALL SMS CHAT */
static const u8 az[26] = {0x77,0x7C,0x39,0x5E,0x79,0x71,0x3D,0x76,0x06,0x1E,0x75,0x38,0x37,0x54,0x3F,0x73,0x67,0x50,0x6D,0x78,0x3E,0x1C,0x7E,0x76,0x6E,0x5B};
static const u8 digits[10] = {0x3F,0x06,0x5B,0x4F,0x66,0x6D,0x7D,0x07,0x7F,0x6F};
static const char accents[33] = "AAAAAAACEEEEIIIIDNOOOOO OUUUUYTS";
static const char sms[] = "com.apple.MobileSMS", whatsapp[] = "net.whatsapp.WhatsApp";

static inline u32 lock(void) { u32 p; __asm__ volatile("mrs %0, primask\n cpsid i" : "=r"(p) :: "memory"); return p; }
static inline void unlock(u32 p) { __asm__ volatile("msr primask, %0" :: "r"(p) : "memory"); }

static u32 rd32(const u8 *p) { return p[0] | p[1] << 8 | p[2] << 16 | (u32)p[3] << 24; }
static int starts(const u8 *p, u32 have, const char *s) {
    for (; *s; s++, p++, have--) if (!have || *p != (u8)*s) return 0;
    return 1;
}

/* ---- screen */
static void pump(State *s);
static void tick(void);

static void draw(const u8 *cells, u32 tenths) {
    u8 f[16] __attribute__((aligned(4)));
    if (SCREEN_BUSY()) return;
    for (u32 i = 0; i < 16; i++) { __asm__ volatile(""); f[i] = 0; }
    f[0] = 3; f[1] = 1;
    for (u32 i = 0; i < 5; i++) { __asm__ volatile(""); f[2 + i] = cells[i]; }
    f[7] = tenths; f[8] = SCREEN[3]; f[9] = SCREEN[4];
    SCREEN_SEND(f, 16);
}

/* Timer callback: label, then the name moving one cell at a time. */
static void tick(void) {
    State *s = S;
    if (!s) return;
    if (!s->showing) { if (s->busy) { s->busy = 0; pump(s); } return; }   /* no answer from the iPhone */
    u32 n = s->count, steps = !n ? 1 : n > 5 ? n - 3 : 2, at = s->step;
    if (at >= steps) {
        at = 0;
        s->rounds++;
        if (s->showing == 2 ? s->shown > RING : s->rounds >= 2) { s->showing = 0; pump(s); return; }
    }
    u8 w[5];
    for (u32 i = 0; i < 5; i++) w[i] = !at ? labels[s->label][i] : at - 1 + i < n ? s->name[at - 1 + i] : 0;
    u32 ms = at <= 1 || at == steps - 1 ? EDGE : STEP;
    draw(w, ms / 100 + 6);
    s->step = at + 1;
    s->shown += ms;
    TIMER_START(&s->timer, (void *)((u32)tick | 1), ms, 0);
}
/* UTF-8 text to screen segments; returns how many cells. */
static u32 cells(u8 *to, const u8 *t, u32 size) {
    u32 n = 0;
    for (u32 i = 0; i < size && n < TITLE; i++) {
        u32 c = t[i], v = 0;
        if ((c & 0xC0) == 0x80) continue;
        if (c == 0xC3 && i + 1 < size) c = accents[t[i + 1] & 31];
        if (c >= 'a' && c <= 'z') c -= 32;
        if (c >= 'A' && c <= 'Z') v = az[c - 'A'];
        else if (c >= '0' && c <= '9') v = digits[c - '0'];
        else if (c == '-') v = 0x40;
        if (!v && (!n || !to[n - 1])) continue;
        to[n++] = v;
    }
    while (n && !to[n - 1]) n--;
    return n;
}
static void show(State *s, u32 kind, u32 label, const u8 *from, u32 n) {
    u32 p = lock();
    for (u32 i = 0; i < n; i++) { __asm__ volatile(""); s->name[i] = from[i]; }
    s->count = n; s->label = label; s->step = 0; s->rounds = 0; s->shown = 0; s->showing = kind;
    unlock(p);
    /* The timer task does all drawing, so two tasks never draw at once. */
    TIMER_START(&s->timer, (void *)((u32)tick | 1), 20, 0);
}
static void show_kept(State *s) { show(s, 1, s->kept_label, s->keep, s->kept); }
static void stop(State *s) {
    static const u8 blank[5] = {0,0,0,0,0};
    if (s->showing) { s->showing = 0; draw(blank, 1); }
}

/* ---- asking for app and sender */
static void pump(State *s) {
    u32 p = lock(), uid, i;
    if (s->phase != READY || s->busy || !s->waiting || (s->showing && s->is_call[0] != 1)) { unlock(p); return; }
    s->now = uid = s->uid[0]; s->now_call = s->is_call[0];
    s->waiting--;
    for (i = 0; i < s->waiting; i++) { s->uid[i] = s->uid[i + 1]; s->is_call[i] = s->is_call[i + 1]; }
    s->busy = 1; s->field = 0; s->at = 0; s->titled = 0; s->seen = 0;
    unlock(p);
    u8 q[12] __attribute__((aligned(4))) = {0};                      /* command 0, uid, app id, title with its limit */
    q[1] = uid; q[2] = uid >> 8; q[3] = uid >> 16; q[4] = uid >> 24;
    q[5] = 0; q[6] = 1; q[7] = TITLE; q[8] = 0;
    if (WRITE(s->conn, CLIENT, 1, s->control, 9, q)) s->busy = 0;
    else if (!s->showing) TIMER_START(&s->timer, (void *)((u32)tick | 1), 3000, 0);
}

static void news(State *s, const u8 *d, u32 size) {
    if (size < 8) return;
    u32 uid = rd32(d + 4), call = d[2] == 1;                         /* is_call: 1 ringing, 2 missed call, 0 other */
    if (d[0] == 2) {                                                 /* removed: answered, ended or read */
        if (s->known && uid == s->kept_uid) s->missed = 0;
        if (s->calling && uid == s->call) { s->calling = 0; if (s->showing == 2) { stop(s); } pump(s); }
        return;
    }
    if (d[0] != 0 || (d[1] & 4)) return;                             /* only new ones, not those from before connecting */
    if (d[2] == 2 && s->acked) { s->acked = 0; return; }             /* missed, but seen: pressed while it rang */
    u32 p = lock();
    if (s->waiting == QUEUE) { s->waiting = QUEUE - 1; s->busy = 0; }/* the answer never came: do not stay stuck */
    u32 at = call ? 0 : s->waiting;
    for (u32 i = s->waiting; i > at; i--) { s->uid[i] = s->uid[i - 1]; s->is_call[i] = s->is_call[i - 1]; }
    s->uid[at] = uid; s->is_call[at] = call ? 1 : d[2] == 2 ? 2 : 0; s->waiting++;
    if (call) { s->call = uid; s->calling = 1; s->acked = 0; s->busy = 0; }
    unlock(p);
    if (call) show(s, 2, 0, 0, 0);
    pump(s);
}

static void answer_done(State *s) {
    s->busy = 0;
    if (s->now_call == 1) {
        if (s->calling && s->now == s->call) { u8 c[TITLE]; u32 n = cells(c, s->title, s->titled); show(s, 2, 0, c, n); }
    } else {
        u32 lost = s->now_call, label = starts(s->app, s->seen, sms) ? 1 : starts(s->app, s->seen, whatsapp) ? 2 : 0;
        if (lost) label = 0;                                         /* CALL, whatever app the call came from */
        if (label || lost) {
            s->kept = cells(s->keep, s->title, s->titled);
            s->kept_label = label; s->kept_uid = s->now; s->known = 1; s->missed = 1;
            if (!s->calling && !lost) show_kept(s);                  /* a missed call waits for a press: it was just on the screen */
        }
    }
    pump(s);
}
/* The answer comes in pieces: 0, uid(4), then for each field: id, size(2), text. */
static void answer(State *s, const u8 *d, u32 size) {
    if (!s->busy) return;
    for (; size; size--, d++) {
        u32 c = *d;
        if (!s->field) {
            if (c != (s->at ? (s->now >> (8 * (s->at - 1))) & 255 : 0)) { s->at = 0; return; }   /* not our answer */
            if (++s->at == 5) { s->field = 1; s->at = 0; }
            continue;
        }
        if (s->at == 0) { if (c != (u32)(s->field - 1)) { s->busy = 0; return; } s->at = 1; continue; }
        if (s->at == 1) { s->left = c; s->at = 2; continue; }
        if (s->at == 2) { s->left |= c << 8; s->at = 3; }
        else {
            if (s->field == 1) { if (s->seen < APP) s->app[s->seen++] = c; }
            else if (s->titled < TITLE) s->title[s->titled++] = c;
            s->left--;
        }
        if (!s->left) {
            s->at = 0;
            if (++s->field == 3) { answer_done(s); return; }
        }
    }
}

/* ---- connection */
static void begin(State *s) {
    s->first = s->last = s->news = s->control = s->data = s->news_on = s->data_on = 0;
    s->phase = SERVICE;
    if (FIND_SERVICE(s->conn, CLIENT, ancs)) s->phase = NONE;
}
static void pair(State *s) {
    if (s->pairs >= 2) { s->phase = NONE; return; }
    s->pairs++; s->phase = PAIRING;
    PAIR(s->conn);
}
static void enable(State *s, u32 phase, u32 handle) {
    static const u8 on[2] __attribute__((aligned(4))) = {1, 0};
    s->phase = phase;
    if (WRITE(s->conn, CLIENT, 1, handle, 2, on)) s->phase = NONE;
}
static void ask_time(State *s) { READ_UUID(s->conn, CLIENT, 1, 0xFFFF, 0x2A2B, 0); }

/* Called where the original started its own client, for every new connection. */
__attribute__((used)) u32 on_connect(u32 conn) {
    State *s = S;
    if (!s) return 0;
    s->showing = 0; s->calling = 0; s->silent = 0; s->known = 0;
    for (u8 *p = &s->phase; p < (u8 *)(s + 1); p++) { __asm__ volatile(""); *p = 0; }
    s->conn = conn;
    begin(s);
    return 1;
}
static void on_state(u32 conn, u32 state) {
    State *s = S;
    if (!s) return;
    if (s->phase == SERVICE && (state == 2 || state == 11)) {
        if (s->first && state == 2) {
            PHONE_IS(1);
            s->phase = CHARS;
            if (FIND_CHARS(s->conn, CLIENT, s->first, s->last)) s->phase = NONE;
        } else {                                                     /* not visible: an iPhone still shows it has a clock */
            s->phase = PROBE;
            ask_time(s);
        }
    } else if (s->phase == CHARS && (state == 6 || state == 11)) {
        s->phase = NONE;
        if (s->news && s->control && s->data) {
            s->phase = DESCS;
            if (FIND_DESCS(s->conn, CLIENT, s->first, s->last)) s->phase = NONE;
        }
    } else if (s->phase == DESCS && (state == 10 || state == 11)) {
        s->phase = NONE;
        if (s->news_on && s->data_on) enable(s, SUB_DATA, s->data_on);
    }
}
static void on_result(u32 conn, u32 type, const u16 *r) {
    State *s = S;
    if (!s) return;
    if (type == 2 && s->phase == SERVICE) { s->first = r[0]; s->last = r[1]; }
    else if (type == 4 && s->phase == CHARS) {
        const u8 *u = (const u8 *)r + 6;                             /* 128-bit id, last byte first */
        u32 id = u[15] << 8 | u[14];
        if (id == 0x9FBF) s->news = r[2];
        else if (id == 0x69D1) s->control = r[2];
        else if (id == 0x22EA) s->data = r[2];
    } else if (type == 5 && s->phase == DESCS && r[1] == 0x2902) {   /* the first switch after a value belongs to it */
        u32 h = r[0];
        if (h > s->news && (!s->news_on || h < s->news_on)) s->news_on = h;
        if (h > s->data && (!s->data_on || h < s->data_on)) s->data_on = h;
    }
}
static u32 bcd(u32 v) { u32 t = 0; while (v >= 10) { v -= 10; t += 16; } return t + v; }
static void on_read(u32 conn, u32 cause, u32 handle, u32 size, const u8 *v) {
    State *s = S;
    if (!s) return;
    if (!(cause & 0xFFFF) && size >= 7 && v) {
        u32 y = v[0] | v[1] << 8;
        if (y >= 2026 && y < 2100 && v[2] - 1u < 12 && v[3] - 1u < 31 && v[4] < 24 && v[5] < 60 && v[6] < 60) {
            u8 f[16] __attribute__((aligned(4)));
            u32 sum = 0;
            for (u32 i = 0; i < 16; i++) { __asm__ volatile(""); f[i] = 0; }
            f[0] = 1; f[1] = bcd(y - 2000); f[7] = 1;
            for (u32 i = 0; i < 5; i++) f[2 + i] = bcd(v[2 + i]);
            for (u32 i = 0; i < 15; i++) sum += f[i];
            f[15] = sum;
            s->silent = 1;
            COMMAND(f);                                              /* same path as the phone app's clock command */
        }
    }
    if (s->phase == PROBE) {
        u32 e = cause & 255;
        s->phase = NONE;
        if ((cause >> 8 & 255) == 4 && (e == 5 || e == 8 || e == 12 || e == 15)) pair(s);
    }
}
static void on_written(u32 conn, u32 type, u32 handle, u32 cause, u32 credits) {
    State *s = S;
    if (!s) return;
    cause &= 0xFFFF;
    if (s->phase == SUB_DATA) { if (cause) pair(s); else enable(s, SUB_NEWS, s->news_on); }
    else if (s->phase == SUB_NEWS) { if (cause) pair(s); else { s->phase = READY; ask_time(s); } }
    else if (s->phase == READY && cause && s->busy) { s->busy = 0; pump(s); }   /* the notification is already gone */
}
static u32 on_notify(u32 conn, u32 notify, u32 handle, u32 size, const u8 *v) {
    State *s = S;
    if (!s || !v) return 0;
    handle &= 0xFFFF; size &= 0xFFFF;
    if (s->phase != READY && s->phase != SUB_NEWS) return 0;
    if (handle == s->news) news(s, v, size); else if (handle == s->data) answer(s, v, size);
    return 0;
}
static void on_disconnect(u32 conn) {
    State *s = S;
    if (!s) return;
    s->phase = NONE; s->calling = 0; s->silent = 0; s->known = 0; s->waiting = 0; s->busy = 0;
    if (s->showing == 2) stop(s);
}
__attribute__((used, section(".table"))) const void *const table[6] = {on_state, on_result, on_read, on_written, on_notify, on_disconnect};

/* A press: takes a message or call off the screen, which then counts as seen; or shows the last message not seen yet; or, as before, clock and battery.
   A long press arrives several times, so the first one decides. */
__attribute__((used)) void on_touch(u32 event) {
    State *s = S;
    if (s) {
        u32 held = TOUCH[8], same = s->used && TOUCH[10];
        s->used = held ? same : 0;
        if (same) return;
        if (!SCREEN_BUSY()) {
            if (s->showing) {
                if (s->showing == 2) { s->acked = 1; s->calling = 0; } else s->missed = 0;
                s->used = held; stop(s); pump(s); return;
            }
            if (s->missed) { s->missed = 0; s->used = held; show_kept(s); return; }
        }
    }
    PAGE_CHANGE(event);
}
/* The light sensor: keep the original set-up (the charging light needs its settings), then really stop the chip. */
__attribute__((used)) void on_sensor(const void *mode) { F(0x834c56, void, const void *)(mode); F(0x8368e8, u32, u32)(0); }
/* Wraps the original's own work after successful pairing or encryption. */
__attribute__((used)) u32 on_paired(u32 conn, u32 out) {
    u32 r = PAIRED_ORIG(conn, out);
    State *s = S;
    if (s && (s->phase == PAIRING || s->phase == NONE)) begin(s);
    return r;
}
/* Adds "I want your notifications" to the announcement, so the iPhone lists the ring in Settings > Bluetooth. */
__attribute__((used)) u32 on_announce(u32 id, u32 size, u8 *d) {
    u32 at = 4 + d[3];
    if (at + 18 <= size) {
        d[at] = 17; d[at + 1] = 0x15;
        for (u32 i = 0; i < 16; i++) d[at + 2 + i] = ancs[i];
    }
    return SET_ADV(id, size, d);
}
/* The clock command answers the phone app; not when the time came from the iPhone. */
__attribute__((used)) void on_reply2(u32 a, u32 b) { State *s = S; if (!s || !s->silent) REPLY2_ORIG(a, b); }
__attribute__((used)) void on_reply(u32 a, u8 *b, u32 c) { State *s = S; if (s && s->silent) s->silent = 0; else REPLY_ORIG(a, b, c); }
