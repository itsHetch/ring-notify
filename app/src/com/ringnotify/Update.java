package com.ringnotify;

import java.security.MessageDigest;
import java.util.Arrays;

/** The ring's own update steps, one frame at a time: start, size, data, check, restart. No Android code here. */
final class Update {
    static final String HARDWARE = "RT11_V1.0", FIRMWARE = "RT11_1.00.26_250514";
    static final String FULL_SHA = "cc4542e63f3771fefc5833611c44fac42f002da185aadf99d75382361b8f60d4";
    static final String LIGHT_SHA = "73fdc70f530f681e68c4d7ac7d54c6ab482622ffeff90392a919299f33a557e6";
    static final String ORIGINAL_SHA = "d0f35cb6439d7dc8b0ad0c5db2d9c8632f5bcf21cbc14bea33d1b3c4c53eaee4";
    static final int BLOCK = 1024, MIN_BATTERY = 50;

    private final byte[] data;
    private int command = 1, sent;

    Update(byte[] data, String sha) {
        if (!sha(data).equals(sha)) throw new IllegalArgumentException("The firmware file is damaged");
        this.data = data;
    }

    static String sha(byte[] data) {
        try { return Packets.hex(MessageDigest.getInstance("SHA-256").digest(data)); }
        catch (java.security.NoSuchAlgorithmException e) { throw new IllegalStateException(e); }
    }

    int percent() { return (int) (100L * Math.min(sent * BLOCK, data.length) / data.length); }
    /** True once the restart frame was handed out: from here the ring installs by itself. */
    boolean restarting() { return command == 5; }

    byte[] first() { return frame(1); }

    /** Call with every reply. Returns the next frame, or null if the reply was not for the current step. */
    byte[] reply(byte[] r) {
        if (r == null || r.length != 7 || (r[0] & 255) != 0xBC || r[2] != 1 || r[3] != 0 || restarting()) return null;
        int crc = crc(new byte[]{r[6]});
        if ((r[4] & 255) != (crc & 255) || (r[5] & 255) != crc >> 8) return null;
        if (r[6] != 0) throw new IllegalStateException("The ring refused step " + r[1] + ", code " + r[6]);
        if (r[1] != command) return null;
        if (command == 1) {
            int sum = 0, c = crc(data), n = data.length;
            for (byte b : data) sum += b & 255;
            command = 2;
            return frame(2, (byte) 1, (byte) n, (byte) (n >> 8), (byte) (n >> 16), (byte) (n >> 24), (byte) c, (byte) (c >> 8), (byte) sum, (byte) (sum >> 8));
        }
        if (command == 2 || command == 3) {
            int from = sent * BLOCK;
            if (from >= data.length) { command = 4; return frame(4); }
            byte[] block = Arrays.copyOfRange(data, from, Math.min(from + BLOCK, data.length)), p = new byte[block.length + 2];
            sent++;
            p[0] = (byte) sent; p[1] = (byte) (sent >> 8);
            System.arraycopy(block, 0, p, 2, block.length);
            command = 3;
            return frame(3, p);
        }
        command = 5;
        return frame(5);
    }

    static byte[] frame(int command, byte... p) {
        byte[] f = new byte[6 + p.length];
        int c = crc(p);
        f[0] = (byte) 0xBC; f[1] = (byte) command; f[2] = (byte) p.length; f[3] = (byte) (p.length >> 8); f[4] = (byte) c; f[5] = (byte) (c >> 8);
        System.arraycopy(p, 0, f, 6, p.length);
        return f;
    }

    /** CRC-16/MODBUS. */
    static int crc(byte[] b) {
        int c = 0xFFFF;
        for (byte x : b) { c ^= x & 255; for (int i = 0; i < 8; i++) c = (c & 1) != 0 ? c >> 1 ^ 0xA001 : c >> 1; }
        return c;
    }
}
