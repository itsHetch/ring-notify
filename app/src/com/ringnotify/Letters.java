package com.ringnotify;

import java.text.Normalizer;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;

/** Turns text into calculator-style characters for the ring's five cells. No Android code here. */
final class Letters {
    static final int CELLS = 5, MAX = 40;
    // Bits: a=01 top, b=02, c=04, d=08 bottom, e=10, f=20, g=40 middle. K, M, V, W and X are only look-alikes.
    private static final int[] AZ = {0x77, 0x7C, 0x39, 0x5E, 0x79, 0x71, 0x3D, 0x76, 0x06, 0x1E, 0x75, 0x38, 0x37,
        0x54, 0x3F, 0x73, 0x67, 0x50, 0x6D, 0x78, 0x3E, 0x1C, 0x7E, 0x76, 0x6E, 0x5B};
    private static final int[] DIGITS = {0x3F, 0x06, 0x5B, 0x4F, 0x66, 0x6D, 0x7D, 0x07, 0x7F, 0x6F};

    private Letters() {}

    /** Characters that cannot be drawn become a single space. An empty result means nothing could be drawn. */
    static int[] cells(String text) {
        String s = Normalizer.normalize(text, Normalizer.Form.NFKD).toUpperCase(Locale.ROOT);
        List<Integer> out = new ArrayList<>();
        for (int i = 0; i < s.length() && out.size() < MAX; i++) {
            char c = s.charAt(i);
            int type = Character.getType(c);
            if (type == Character.NON_SPACING_MARK || type == Character.FORMAT) continue;
            int digit = Character.digit(c, 10);
            int v = c >= 'A' && c <= 'Z' ? AZ[c - 'A'] : digit >= 0 ? DIGITS[digit] : c == '-' ? 0x40 : 0;
            if (v == 0 && (out.isEmpty() || out.get(out.size() - 1) == 0)) continue;
            out.add(v);
        }
        while (!out.isEmpty() && out.get(out.size() - 1) == 0) out.remove(out.size() - 1);
        int[] r = new int[out.size()];
        for (int i = 0; i < r.length; i++) r[i] = out.get(i);
        return r;
    }

    /** What the screen shows step by step: short text stands still, longer text moves one cell at a time. */
    static List<int[]> steps(int[] text) {
        List<int[]> out = new ArrayList<>();
        for (int at = 0; at == 0 || at + CELLS <= text.length; at++) {
            int[] w = new int[CELLS];
            for (int i = 0; i < CELLS && at + i < text.length; i++) w[i] = text[at + i];
            out.add(w);
        }
        return out;
    }
}
