package com.ringnotify;
import java.io.PrintWriter;
import java.nio.file.*;
import java.util.*;
public class PacketsTest {
    static void eq(Object a, Object b) { if (!a.equals(b)) throw new AssertionError(a + " != " + b); }
    static byte[] ok(int cmd, int st) { return Update.frame(cmd, (byte) st); }
    static String s(String t) { return Arrays.toString(Letters.cells(t)); }
    static byte[] file(String name) throws Exception {
        byte[] o = Files.readAllBytes(Paths.get("../original/RT11_1.00.26_250514.bin"));
        return name.equals("original") ? o : Patch.apply(o, Files.readAllBytes(Paths.get("assets/" + name + ".ips")));
    }
    static void dump(PrintWriter w, String name, String sha) throws Exception {
        Update u = new Update(file(name), sha);
        w.println("# " + name);
        int cmd = 1;
        for (byte[] f = u.first(); f != null; f = u.reply(ok(cmd, 0))) {
            w.println(Packets.hex(f)); cmd = f[1];
            eq(u.reply(null) == null, true); eq(u.reply(ok(9, 0)) == null, true);
            byte[] bad = ok(cmd, 0); bad[4] ^= 1; eq(u.reply(bad) == null, true);
            if (cmd == 5) break;
        }
        eq(u.restarting(), true); eq(u.percent(), 100); eq(u.reply(ok(5, 0)) == null, true);
    }
    public static void main(String[] a) throws Exception {
        eq(Packets.hex(Packets.packet(0x3C)), "3c00000000000000000000000000003c");
        eq(Packets.hex(Packets.time(2026, 12, 31, 23, 59, 8, 1)).startsWith("01261231235908" + "01"), true);
        eq(s("CALL"), Arrays.toString(new int[]{0x39, 0x77, 0x38, 0x38}));
        eq(s("  Élie—7 "), s("elie 7")); eq(s("٠١٢"), s("012")); eq(s("محمد"), "[]"); eq(s("👍"), "[]"); eq(s(""), "[]");
        eq(Letters.cells("x".repeat(500)).length, Letters.MAX);
        eq(s("\u200e+20 100"), s("20 100"));
        for (int n = 0; n < 40; n++) {
            int[] t = Letters.cells("A".repeat(n)); List<int[]> w = Letters.steps(t);
            eq(w.size(), Math.max(1, n - 4)); for (int[] c : w) eq(c.length, 5);
        }
        for (int c = 0; c < 26; c++) eq(Letters.cells("" + (char) ('A' + c))[0] > 0, true);
        for (int st = 1; st < 7; st++) {
            Update u = new Update(file("full"), Update.FULL_SHA); u.first();
            try { u.reply(ok(1, st)); throw new AssertionError("refusal ignored"); } catch (IllegalStateException e) { }
        }
        byte[] hurt = file("full"); hurt[99] ^= 1;
        try { new Update(hurt, Update.FULL_SHA); throw new AssertionError("damage ignored"); } catch (IllegalArgumentException e) { }
        byte[] p = Files.readAllBytes(Paths.get("assets/full.ips"));
        for (int n = 0; n < p.length; n += 7) { boolean good = false; try { good = Update.sha(Patch.apply(file("original"), Arrays.copyOf(p, n))).equals(Update.FULL_SHA); } catch (IllegalArgumentException e) { } eq(good, false); }
        try (PrintWriter w = new PrintWriter(a[0])) {
            dump(w, "full", Update.FULL_SHA); dump(w, "light", Update.LIGHT_SHA); dump(w, "original", Update.ORIGINAL_SHA);
            w.println("# show");
            for (String t : new String[]{"CALL", "Ahmed 0123", "SMS", "Mona", "CHAT", "Omar Hassan"})
                for (int[] c : Letters.steps(Letters.cells(t))) w.println(Packets.hex(Packets.show(c, 18)));
        }
        System.out.println("app packet tests passed");
    }
}
