package com.ringnotify;

import java.util.Arrays;

/** Applies an IPS patch: the patch holds only our changes, the maker's firmware is not part of this project. */
final class Patch {
    static byte[] apply(byte[] original, byte[] p) {
        if (p.length < 8 || !new String(p, 0, 5, java.nio.charset.StandardCharsets.US_ASCII).equals("PATCH")) throw new IllegalArgumentException("The patch is damaged");
        byte[] out = original.clone();
        for (int i = 5; ; ) {
            int at = n(p, i, 3); i += 3;
            if (at == 0x454F46 && i == p.length) return out;
            int size = n(p, i, 2); i += 2;
            if (size == 0 || i + size > p.length) throw new IllegalArgumentException("The patch is damaged");
            if (at + size > out.length) out = Arrays.copyOf(out, at + size);
            System.arraycopy(p, i, out, at, size); i += size;
        }
    }
    private static int n(byte[] p, int i, int count) {
        if (i + count > p.length) throw new IllegalArgumentException("The patch is damaged");
        int v = 0;
        for (int k = 0; k < count; k++) v = v << 8 | p[i + k] & 255;
        return v;
    }
}
