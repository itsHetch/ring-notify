package com.ringnotify;

import android.app.Activity;
import android.app.NotificationManager;
import android.content.ComponentName;
import android.content.Intent;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.provider.Settings;
import android.view.View;
import android.widget.*;

public final class MainActivity extends Activity {
    private final Handler tick = new Handler(Looper.getMainLooper());
    private TextView state, log;
    private Button access, test, disconnect, full, light, original;
    private RingLink ring;
    private boolean preparing;

    @Override protected void onCreate(Bundle b) {
        super.onCreate(b);
        ring = RingLink.get(this);
        LinearLayout box = new LinearLayout(this);
        box.setOrientation(LinearLayout.VERTICAL);
        int pad = (int) (16 * getResources().getDisplayMetrics().density);
        box.setPadding(pad, pad, pad, pad);
        state = text(box, 16);
        access = button(box, "", v -> startActivity(new Intent(Settings.ACTION_NOTIFICATION_LISTENER_SETTINGS)));
        button(box, "Connect", v -> connect());
        disconnect = button(box, "Disconnect", v -> ring.disconnect());
        test = button(box, "Test: call, SMS, WhatsApp (40 seconds)", v -> ring.test());
        full = button(box, "Install FULL (messages + heart rate + steps)…", v -> ask("Install the FULL firmware?", "full.ips", Update.FULL_SHA));
        light = button(box, "Install LIGHT (messages + clock + battery)…", v -> ask("Install the LIGHT firmware?", "light.ips", Update.LIGHT_SHA));
        original = button(box, "Put the original firmware back…", v -> ask("Put the original firmware back?", null, Update.ORIGINAL_SHA));
        log = text(box, 12);
        log.setTextIsSelectable(true);
        ScrollView s = new ScrollView(this);
        s.setFitsSystemWindows(true);
        s.addView(box);
        setContentView(s);
    }

    private void ask(String title, String patch, String sha) {
        new android.app.AlertDialog.Builder(this).setTitle(title)
            .setMessage("This can permanently break (brick) your ring. There is no repair if it does not start afterwards. You do this entirely at your own risk; the authors accept no responsibility for any damage or loss.\n\n"
                + "Before you start: close QRing completely, take the ring off the charger, keep it next to the phone and keep this app open. The phone needs internet the first time.")
            .setNegativeButton("Cancel", null)
            .setPositiveButton("I accept the risk", (d, w) -> prepare(patch, sha)).show();
    }

    /** Gets the original firmware and adds our changes to it; the result is checked again before anything is sent. */
    private void prepare(String patch, String sha) {
        if (preparing || ring.isUpdating()) return;
        preparing = true; ring.updateText = "Getting the original firmware from the maker…";
        new Thread(() -> {
            byte[] file = null; String problem = null;
            try {
                file = Original.get(getApplicationContext());
                if (patch != null) try (java.io.InputStream in = getAssets().open(patch)) {
                    java.io.ByteArrayOutputStream o = new java.io.ByteArrayOutputStream();
                    byte[] b = new byte[8192];
                    for (int n; (n = in.read(b)) > 0; ) o.write(b, 0, n);
                    file = Patch.apply(file, o.toByteArray());
                }
            } catch (java.io.IOException | IllegalArgumentException e) { problem = "Not started: " + e.getMessage(); }
            byte[] ready = file; String bad = problem;
            tick.post(() -> { preparing = false; if (bad != null) { ring.updateText = bad; ring.log(bad); } else ring.install(ready, sha); });
        }).start();
    }

    private void connect() { if (ring.permitted()) ring.connect(true); else requestPermissions(RingLink.permissions(), 1); }
    @Override public void onRequestPermissionsResult(int c, String[] p, int[] r) { if (ring.permitted()) ring.connect(true); }

    private TextView text(LinearLayout box, int size) { TextView t = new TextView(this); t.setTextSize(size); box.addView(t); return t; }
    private Button button(LinearLayout box, String label, View.OnClickListener l) {
        Button v = new Button(this); v.setText(label); v.setAllCaps(false); v.setOnClickListener(l); box.addView(v); return v;
    }

    private final Runnable refresh = new Runnable() { @Override public void run() {
        boolean on = getSystemService(NotificationManager.class)
            .isNotificationListenerAccessGranted(new ComponentName(MainActivity.this, NotifyService.class));
        state.setText(ring.status + "\nFirmware: " + ring.firmware + (ring.updateText.isEmpty() ? "" : "\n\n" + ring.updateText));
        boolean busy = ring.isUpdating() || preparing;
        disconnect.setEnabled(!busy);
        full.setEnabled(ring.isReady() && !busy);
        light.setEnabled(ring.isReady() && !busy);
        original.setEnabled(ring.isReady() && !busy);
        if (busy) getWindow().addFlags(android.view.WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        else getWindow().clearFlags(android.view.WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        access.setText(on ? "Notification access: on" : "Allow notification access");
        test.setEnabled(ring.isOurs() && !busy);
        String t = ring.logText();
        if (!t.contentEquals(log.getText())) log.setText(t);
        tick.postDelayed(this, 1000);
    } };
    @Override protected void onResume() { super.onResume(); refresh.run(); }
    @Override protected void onPause() { super.onPause(); tick.removeCallbacks(refresh); }
}
