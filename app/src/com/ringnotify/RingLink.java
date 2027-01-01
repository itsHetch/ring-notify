package com.ringnotify;

import android.annotation.SuppressLint;
import android.bluetooth.*;
import android.bluetooth.le.*;
import android.content.Context;
import android.content.SharedPreferences;
import android.content.pm.PackageManager;
import android.os.Build;
import android.os.Handler;
import android.os.Looper;
import android.os.SystemClock;
import java.text.SimpleDateFormat;
import java.util.*;

/** Bluetooth connection to the ring. All state is used on the main thread only. */
@SuppressLint("MissingPermission")
final class RingLink {
    private static final UUID SERVICE = UUID.fromString("6e40fff0-b5a3-f393-e0a9-e50e24dcca9e");
    private static final UUID WRITE = UUID.fromString("6e400002-b5a3-f393-e0a9-e50e24dcca9e");
    private static final UUID NOTIFY = UUID.fromString("6e400003-b5a3-f393-e0a9-e50e24dcca9e");
    private static final UUID CCCD = UUID.fromString("00002902-0000-1000-8000-00805f9b34fb");
    private static final UUID INFO = UUID.fromString("0000180a-0000-1000-8000-00805f9b34fb");
    private static final UUID[] VERSIONS = {UUID.fromString("00002a26-0000-1000-8000-00805f9b34fb"), UUID.fromString("00002a27-0000-1000-8000-00805f9b34fb")};
    private static final UUID UPDATE_SERVICE = UUID.fromString("de5bf728-d711-4e47-af26-65e3012a5dc7");
    private static final UUID UPDATE_NOTIFY = UUID.fromString("de5bf729-d711-4e47-af26-65e3012a5dc7");
    private static final UUID UPDATE_WRITE = UUID.fromString("de5bf72a-d711-4e47-af26-65e3012a5dc7");
    private static final int STEP_MS = 600, EDGE_MS = 1500, MAX_WAITING = 5, RING_MS = 90000;

    private static RingLink instance;
    static synchronized RingLink get(Context c) {
        if (instance == null) instance = new RingLink(c.getApplicationContext());
        return instance;
    }

    private final Context ctx;
    private final SharedPreferences prefs;
    private final Handler main = new Handler(Looper.getMainLooper());
    private static final class Item {
        final BluetoothGattCharacteristic to; final byte[] data;
        Item(BluetoothGattCharacteristic to, byte[] data) { this.to = to; this.data = data; }
    }
    private final ArrayDeque<Item> queue = new ArrayDeque<>();
    private final ArrayDeque<String> log = new ArrayDeque<>();
    private BluetoothGatt gatt;
    private BluetoothGattCharacteristic out;
    private ScanCallback scan;
    private boolean writing, ready, ours;
    private final String[] versions = {"", ""};
    String status = "Not connected", firmware = "Not checked yet";

    private RingLink(Context c) { ctx = c; prefs = c.getSharedPreferences("ring", 0); }

    void log(String s) {
        log.addFirst(new SimpleDateFormat("HH:mm:ss", Locale.US).format(new Date()) + "  " + s);
        while (log.size() > 60) log.removeLast();
    }
    String logText() { return String.join("\n", log); }
    boolean isReady() { return ready; }
    boolean isOurs() { return ready && ours; }

    static String[] permissions() {
        return Build.VERSION.SDK_INT >= 31
            ? new String[]{"android.permission.BLUETOOTH_CONNECT", "android.permission.BLUETOOTH_SCAN"}
            : new String[]{"android.permission.ACCESS_FINE_LOCATION"};
    }
    boolean permitted() {
        for (String p : permissions()) if (ctx.checkSelfPermission(p) != PackageManager.PERMISSION_GRANTED) return false;
        return true;
    }

    private static boolean isRing(String name) { return name != null && name.toUpperCase(Locale.US).startsWith("R11"); }

    private final Runnable retry = () -> connect(false);

    /** fromScreen: the app is open, so a first search without a saved address is allowed. */
    void connect(boolean fromScreen) {
        main.removeCallbacks(retry);
        if (gatt != null || scan != null) return;
        if (!permitted()) { status = "Bluetooth permission is missing"; return; }
        BluetoothManager bm = ctx.getSystemService(BluetoothManager.class);
        BluetoothAdapter a = bm.getAdapter();
        if (a == null || !a.isEnabled()) { status = "Bluetooth is off"; main.postDelayed(retry, 60000); return; }
        String saved = prefs.getString("address", null);
        // QRing may already hold the ring; Android lets two apps share one connection.
        List<BluetoothDevice> known = new ArrayList<>(bm.getConnectedDevices(BluetoothProfile.GATT));
        known.addAll(a.getBondedDevices());
        for (BluetoothDevice d : known)
            if (saved != null ? d.getAddress().equals(saved) : isRing(d.getName())) { open(d); return; }
        if (saved == null && !fromScreen) { status = "Open the app and tap Connect"; return; }
        search(a, saved);
    }

    private void search(BluetoothAdapter a, String saved) {
        BluetoothLeScanner s = a.getBluetoothLeScanner();
        if (s == null) return;
        status = "Searching for the ring…";
        List<ScanFilter> filters = new ArrayList<>();
        if (saved != null) filters.add(new ScanFilter.Builder().setDeviceAddress(saved).build());
        ScanCallback cb = new ScanCallback() {
            @Override public void onScanResult(int type, ScanResult r) {
                main.post(() -> {
                    if (scan != this) return;
                    ScanRecord rec = r.getScanRecord();
                    String name = rec == null ? null : rec.getDeviceName();
                    if (saved == null && !isRing(name)) return;
                    stopScan(s);
                    open(r.getDevice());
                });
            }
            @Override public void onScanFailed(int code) {
                main.post(() -> { log("Search failed, code " + code); if (scan == this) { scan = null; later(); } });
            }
        };
        scan = cb;
        s.startScan(filters, new ScanSettings.Builder().setScanMode(ScanSettings.SCAN_MODE_LOW_LATENCY).build(), cb);
        main.postDelayed(() -> { if (scan == cb) { stopScan(s); log("Ring not found"); later(); } }, 20000);
    }
    private void stopScan(BluetoothLeScanner s) {
        ScanCallback cb = scan; scan = null;
        try { if (cb != null) s.stopScan(cb); } catch (RuntimeException e) { log("Stop search: " + e.getMessage()); }
    }
    private void later() { status = "Ring not in reach, trying again in 2 minutes"; main.removeCallbacks(retry); main.postDelayed(retry, 120000); }

    private void open(BluetoothDevice d) {
        status = "Connecting…"; log("Connecting to " + d.getName());
        gatt = d.connectGatt(ctx, false, callback, BluetoothDevice.TRANSPORT_LE);
        if (gatt == null) later();
    }

    void disconnect() {
        if (update != null) return;
        main.removeCallbacks(retry);
        reset();
        if (gatt != null) { gatt.disconnect(); gatt.close(); gatt = null; }
        status = "Not connected";
    }
    private void reset() {
        ready = false; ours = false; writing = false; out = null; queue.clear(); stopShowing(); main.removeCallbacks(probeTimeout);
        firmware = "Not checked yet";
    }

    private final BluetoothGattCallback callback = new BluetoothGattCallback() {
        @Override public void onConnectionStateChange(BluetoothGatt g, int st, int state) { main.post(() -> {
            if (g != gatt) return;
            if (state == BluetoothProfile.STATE_CONNECTED) { status = "Connected, checking the ring…"; g.discoverServices(); return; }
            if (state != BluetoothProfile.STATE_DISCONNECTED) return;
            boolean was = ready;
            log("Disconnected (code " + st + ")");
            reset();
            if (update != null) {
                if (update.restarting()) { log("The ring is installing and restarting"); endUpdate(); }
                else failUpdate("The connection was lost");
            }
            // connect() waits in the background until the ring is back in reach.
            if (was && g.connect()) { status = "Waiting for the ring to come back"; return; }
            g.close(); gatt = null; later();
        }); }
        @Override public void onServicesDiscovered(BluetoothGatt g, int st) { main.post(() -> {
            if (g != gatt) return;
            BluetoothGattService s = g.getService(SERVICE);
            BluetoothGattCharacteristic in = s == null ? null : s.getCharacteristic(NOTIFY);
            BluetoothGattDescriptor d = in == null ? null : in.getDescriptor(CCCD);
            out = s == null ? null : s.getCharacteristic(WRITE);
            if (out == null || d == null) { status = "This device does not have the ring's service"; log(status); return; }
            g.setCharacteristicNotification(in, true);
            readVersion(g, 0);
        }); }
        @Override public void onCharacteristicRead(BluetoothGatt g, BluetoothGattCharacteristic c, int st) {
            byte[] v = c.getValue();
            String text = v == null ? "" : new String(v).trim();
            main.post(() -> {
                if (g != gatt) return;
                int i = c.getUuid().equals(VERSIONS[0]) ? 0 : 1;
                versions[i] = st == BluetoothGatt.GATT_SUCCESS ? text : "";
                log((i == 0 ? "Firmware: " : "Hardware: ") + (st == BluetoothGatt.GATT_SUCCESS ? text : "not readable"));
                readVersion(g, i + 1);
            });
        }
        @Override public void onDescriptorWrite(BluetoothGatt g, BluetoothGattDescriptor d, int st) { main.post(() -> {
            if (g != gatt) return;
            if (d.getCharacteristic().getUuid().equals(UPDATE_NOTIFY)) {
                if (update == null) return;
                if (st != BluetoothGatt.GATT_SUCCESS) failUpdate("The ring's update service did not answer, code " + st);
                else sendUpdate(update.first());
                return;
            }
            if (st != BluetoothGatt.GATT_SUCCESS) { log("Switching on replies failed, code " + st); return; }
            send(Packets.packet(Packets.CAPABILITY));
        }); }
        @Override public void onCharacteristicWrite(BluetoothGatt g, BluetoothGattCharacteristic c, int st) { main.post(() -> {
            if (g != gatt) return;
            writing = false;
            if (st != BluetoothGatt.GATT_SUCCESS) {
                log("Send failed, code " + st);
                if (update != null && !update.restarting()) { failUpdate("Sending failed"); return; }
            }
            pump();
        }); }
        @Override public void onCharacteristicChanged(BluetoothGatt g, BluetoothGattCharacteristic c) {
            byte[] p = c.getValue();
            byte[] copy = p == null ? null : p.clone();
            boolean updating = c.getUuid().equals(UPDATE_NOTIFY);
            main.post(() -> {
                if (g != gatt) return;
                if (updating) updateReply(copy); else if (Packets.valid(copy)) received(copy);
            });
        }
        @Override public void onMtuChanged(BluetoothGatt g, int mtu, int st) { main.post(() -> {
            if (g != gatt) return;
            log("Packet size " + mtu);
            RingLink.this.mtu = st == BluetoothGatt.GATT_SUCCESS ? mtu : 23;
            if (waitingForMtu) openUpdate();
        }); }
    };

    /** Reads firmware and hardware version, then switches replies on. */
    private void readVersion(BluetoothGatt g, int i) {
        BluetoothGattService info = g.getService(INFO);
        for (; info != null && i < VERSIONS.length; i++) {
            BluetoothGattCharacteristic c = info.getCharacteristic(VERSIONS[i]);
            if (c != null && g.readCharacteristic(c)) return;
        }
        BluetoothGattDescriptor d = g.getService(SERVICE).getCharacteristic(NOTIFY).getDescriptor(CCCD);
        d.setValue(BluetoothGattDescriptor.ENABLE_NOTIFICATION_VALUE);
        if (!g.writeDescriptor(d)) log("Could not switch on replies");
    }

    private void received(byte[] p) {
        int cmd = p[0] & 0x7F;
        boolean error = (p[0] & 0x80) != 0;
        if (cmd == Packets.CAPABILITY && !error) {
            if (ready) return;
            if (Packets.needsAuthorization(p)) { status = "The ring asks for the maker's authorization, stopped"; log(status); return; }
            Calendar c = Calendar.getInstance();
            send(Packets.time(c.get(Calendar.YEAR), c.get(Calendar.MONTH) + 1, c.get(Calendar.DAY_OF_MONTH),
                c.get(Calendar.HOUR_OF_DAY), c.get(Calendar.MINUTE), c.get(Calendar.SECOND), 1));
            ready = true; status = "Connected";
            prefs.edit().putString("address", gatt.getDevice().getAddress()).apply();
            log("Ring ready");
            // An empty screen for 0.1 s: only our firmware answers it.
            send(Packets.show(new int[Letters.CELLS], 1));
            main.postDelayed(probeTimeout, 5000);
        } else if (cmd == Packets.SHOW) {
            main.removeCallbacks(probeTimeout);
            if (!ours) { ours = true; firmware = "Ring Notify firmware"; log("The ring runs the Ring Notify firmware"); }
            if (error) { log("The ring's screen is busy (charging?)"); stopShowing(); }
        } else if (cmd == Packets.BATTERY && waitingForBattery) {
            waitingForBattery = false;
            int level = error ? 0 : p[1] & 255;
            log("Ring battery " + level + "%");
            if (level < Update.MIN_BATTERY || level > 100) { failUpdate("Charge the ring to at least " + Update.MIN_BATTERY + "% first"); return; }
            waitingForMtu = true;
            if (!gatt.requestMtu(247)) failUpdate("Could not set the packet size");
        }
    }
    private final Runnable probeTimeout = () -> { if (ready && !ours) { firmware = "Original firmware (cannot show names)"; log(firmware); } };

    // ---- showing names

    private static final class Show {
        final List<int[]> steps = new ArrayList<>(); final int label; final boolean call;
        Show(String label, String name, boolean call) {
            steps.addAll(Letters.steps(Letters.cells(label))); this.label = steps.size(); this.call = call;
            int[] c = Letters.cells(name);
            if (c.length > 0) steps.addAll(Letters.steps(c));
        }
    }
    private final ArrayDeque<Show> waiting = new ArrayDeque<>();
    private Show showing;
    private int step, rounds;
    private long started;

    /** Repeats the caller's name until the call is answered or stops. */
    void callStarted(String name) {
        log("Incoming call" + (isOurs() ? "" : ", not shown: ring not ready"));
        if (!isOurs() || update != null) return;
        if (showing != null && !showing.call) waiting.addFirst(showing);
        begin(new Show("CALL", name, true));
    }
    void callEnded() {
        waiting.removeIf(s -> s.call);
        if (showing != null && showing.call) { send(Packets.show(new int[Letters.CELLS], 1)); next(); }
    }
    void message(String label, String name) {
        log(label + (isOurs() ? " shown" : " not shown: ring not ready"));
        if (!isOurs() || update != null) return;
        if (waiting.size() >= MAX_WAITING) waiting.removeFirst();
        waiting.add(new Show(label, name, false));
        if (showing == null) next();
    }

    private void next() {
        main.removeCallbacks(showStep);
        showing = null;
        if (!waiting.isEmpty()) begin(waiting.remove());
        else if (gatt != null) gatt.requestConnectionPriority(BluetoothGatt.CONNECTION_PRIORITY_BALANCED);
    }
    private void begin(Show s) {
        main.removeCallbacks(showStep);
        showing = s; step = 0; rounds = 0; started = SystemClock.elapsedRealtime();
        gatt.requestConnectionPriority(BluetoothGatt.CONNECTION_PRIORITY_HIGH);
        showStep.run();
    }
    private void stopShowing() { main.removeCallbacks(showStep); showing = null; waiting.clear(); }

    private final Runnable showStep = new Runnable() { @Override public void run() {
        Show s = showing;
        if (s == null) return;
        if (step == s.steps.size()) {
            step = 0; rounds++;
            boolean done = s.call ? SystemClock.elapsedRealtime() - started > RING_MS : rounds == 2;
            if (done) { next(); return; }
        }
        // The first and last step of the label and of the name stay longer, so they can be read.
        boolean edge = step == 0 || step == s.label - 1 || step == s.label || step == s.steps.size() - 1;
        int ms = edge ? EDGE_MS : STEP_MS;
        // If the ring is behind, wait instead of piling up steps.
        if (queue.isEmpty()) { send(Packets.show(s.steps.get(step), ms / 100 + 6)); step++; }
        main.postDelayed(this, ms);
    } };

    void test() {
        callStarted("Ahmed 0123");
        main.postDelayed(this::callEnded, 15000);
        main.postDelayed(() -> message("SMS", "Mona"), 16000);
        main.postDelayed(() -> message("CHAT", "Omar Hassan"), 16500);
    }

    // ---- installing firmware; starts only from the button in the app

    private Update update;
    private boolean waitingForBattery, waitingForMtu;
    private int mtu = 23;
    String updateText = "";
    boolean isUpdating() { return update != null; }

    void install(byte[] file, String sha) {
        if (update != null) return;
        if (!ready) { updateText = "Connect the ring first"; return; }
        if (!versions[1].equals(Update.HARDWARE) || !versions[0].equals(Update.FIRMWARE)) {
            updateText = "Not started: this is not the ring this firmware was made for"; log(updateText); return;
        }
        try { update = new Update(file, sha); }
        catch (IllegalArgumentException e) { updateText = "Not started: " + e.getMessage(); log(updateText); return; }
        updateText = "Checking the ring…"; log("Firmware installation started");
        stopShowing(); queue.clear();
        gatt.requestConnectionPriority(BluetoothGatt.CONNECTION_PRIORITY_HIGH);
        waitingForBattery = true;
        watch();
        send(Packets.packet(Packets.BATTERY));
    }
    private void openUpdate() {
        waitingForMtu = false;
        if (update == null) return;
        if (mtu < 185 || mtu > 255) { failUpdate("Unsuitable packet size " + mtu); return; }
        BluetoothGattService s = gatt.getService(UPDATE_SERVICE);
        BluetoothGattCharacteristic in = s == null ? null : s.getCharacteristic(UPDATE_NOTIFY);
        BluetoothGattDescriptor d = in == null ? null : in.getDescriptor(CCCD);
        updateOut = s == null ? null : s.getCharacteristic(UPDATE_WRITE);
        if (updateOut == null || d == null) { failUpdate("The ring has no update service"); return; }
        gatt.setCharacteristicNotification(in, true);
        d.setValue(BluetoothGattDescriptor.ENABLE_NOTIFICATION_VALUE);
        watch();
        if (!gatt.writeDescriptor(d)) failUpdate("The ring's update service did not open");
    }
    private BluetoothGattCharacteristic updateOut;

    /** The ring takes at most 255 bytes at once; 244 is what its own link uses. */
    private void sendUpdate(byte[] frame) {
        watch();
        int size = Math.min(mtu - 3, 244);
        for (int i = 0; i < frame.length; i += size) queue.add(new Item(updateOut, Arrays.copyOfRange(frame, i, Math.min(i + size, frame.length))));
        pump();
    }
    private void updateReply(byte[] r) {
        if (update == null) return;
        byte[] next;
        try { next = update.reply(r); } catch (IllegalStateException e) { failUpdate(e.getMessage()); return; }
        if (next == null) return;
        updateText = update.restarting() ? "Sent. The ring checks it, installs it and restarts…" : "Sending " + update.percent() + "%";
        sendUpdate(next);
    }
    private final Runnable updateTimeout = () -> {
        if (update == null) return;
        if (update.restarting()) { log("No restart seen after 30 seconds"); updateText = "The ring did not restart as expected. Tell Claude before trying again."; clearUpdate(); }
        else failUpdate("The ring stopped answering");
    };
    private void watch() { main.removeCallbacks(updateTimeout); main.postDelayed(updateTimeout, 30000); }
    private void clearUpdate() { main.removeCallbacks(updateTimeout); update = null; waitingForBattery = waitingForMtu = false; }
    private void endUpdate() { clearUpdate(); updateText = "The ring is restarting. Wait a minute; the line \"Firmware\" then shows the result."; }
    /** Only before the restart step, so the ring has not switched firmware. */
    private void failUpdate(String why) {
        clearUpdate(); queue.clear();
        updateText = "Stopped: " + why + ". The ring keeps its present firmware."; log(updateText);
    }

    private void send(byte[] p) { if (out != null) { queue.add(new Item(out, p)); pump(); } }
    private final Runnable pumpLater = this::pump;
    private void pump() {
        if (writing || gatt == null || out == null || queue.isEmpty()) return;
        Item i = queue.peek();
        i.to.setWriteType((i.to.getProperties() & BluetoothGattCharacteristic.PROPERTY_WRITE) != 0
            ? BluetoothGattCharacteristic.WRITE_TYPE_DEFAULT : BluetoothGattCharacteristic.WRITE_TYPE_NO_RESPONSE);
        i.to.setValue(i.data);
        if (gatt.writeCharacteristic(i.to)) { queue.remove(); writing = true; }
        else { main.removeCallbacks(pumpLater); main.postDelayed(pumpLater, 200); }
    }
}
