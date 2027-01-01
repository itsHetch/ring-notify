package com.ringnotify;

/** Ring protocol: 16-byte packets, byte 0 = command, byte 15 = low byte of the sum of bytes 0-14. No Android code here. */
final class Packets {
    static final int SET_TIME = 0x01, BATTERY = 0x03, CAPABILITY = 0x3C, SHOW = 0x72;

    private Packets() {}

    static byte[] packet(int command, int... data) {
        if (data.length > 14) throw new IllegalArgumentException("too long");
        byte[] p = new byte[16];
        p[0] = (byte) command;
        for (int i = 0; i < data.length; i++) p[i + 1] = (byte) data[i];
        p[15] = sum(p);
        return p;
    }

    static byte sum(byte[] p) {
        int s = 0;
        for (int i = 0; i < 15; i++) s += p[i];
        return (byte) s;
    }

    static boolean valid(byte[] p) { return p != null && p.length == 16 && p[15] == sum(p); }

    /** Our own firmware's command: five characters, lit for tenths of a second. The original firmware ignores it. */
    static byte[] show(int[] cells, int tenths) { return packet(SHOW, 0xA5, cells[0], cells[1], cells[2], cells[3], cells[4], tenths); }

    static byte[] time(int year, int month, int day, int hour, int minute, int second, int language) {
        return packet(SET_TIME, bcd(year % 100), bcd(month), bcd(day), bcd(hour), bcd(minute), bcd(second), language);
    }

    private static int bcd(int v) { return v / 10 << 4 | v % 10; }

    // Flags in the reply to CAPABILITY.
    static boolean hasScreen(byte[] p) { return (p[2] & 0x40) == 0; }
    static boolean needsAuthorization(byte[] p) { return (p[13] & 0x10) != 0; }

    static String hex(byte[] p) {
        StringBuilder s = new StringBuilder();
        for (byte b : p) s.append(String.format("%02x", b));
        return s.toString();
    }
}
