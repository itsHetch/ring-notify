package com.ringnotify;

import android.content.Context;
import java.io.*;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.file.Files;

/** Gets the original firmware from the maker's server once, checks it, and keeps it on the phone as the way back. */
final class Original {
    private static final String ADDRESS = "https://api2.qcwxkjvip.com/download/ota/RT11_V1.0/" + Update.FIRMWARE + ".bin";

    static byte[] get(Context c) throws IOException {
        File f = new File(c.getFilesDir(), "original.bin");
        if (f.exists()) {
            byte[] b = Files.readAllBytes(f.toPath());
            if (Update.sha(b).equals(Update.ORIGINAL_SHA)) return b;
        }
        HttpURLConnection h = (HttpURLConnection) new URL(ADDRESS).openConnection();
        h.setConnectTimeout(15000); h.setReadTimeout(15000);
        ByteArrayOutputStream o = new ByteArrayOutputStream();
        try (InputStream in = h.getInputStream()) {
            byte[] b = new byte[8192];
            for (int n; (n = in.read(b)) > 0 && o.size() < 1 << 20; ) o.write(b, 0, n);
        } finally { h.disconnect(); }
        byte[] b = o.toByteArray();
        if (!Update.sha(b).equals(Update.ORIGINAL_SHA)) throw new IOException("the maker's server sent a different file");
        File part = new File(c.getFilesDir(), "original.part");
        Files.write(part.toPath(), b);
        if (!part.renameTo(f)) throw new IOException("could not save the original firmware");
        return b;
    }
}
