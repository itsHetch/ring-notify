package com.ringnotify;

import android.app.Notification;
import android.os.Bundle;
import android.provider.Telephony;
import android.service.notification.NotificationListenerService;
import android.service.notification.StatusBarNotification;
import java.util.HashMap;
import java.util.Map;

/** Android gives every new notification to this service; calls, SMS and WhatsApp go to the ring, by name only. */
public final class NotifyService extends NotificationListenerService {
    private final Map<String, String> sent = new HashMap<>();
    private String ringingKey;

    @Override public void onListenerConnected() { RingLink.get(this).connect(false); }

    @Override public void onNotificationPosted(StatusBarNotification n) {
        Notification x = n.getNotification();
        RingLink ring = RingLink.get(this);
        Bundle e = x.extras;
        String title = str(e, Notification.EXTRA_TITLE);
        if (Notification.CATEGORY_CALL.equals(x.category)) {
            // Android marks incoming calls with type 1; older dialers only open a full screen.
            int type = e.getInt("android.callType", 0);
            boolean incoming = type == 1 || type == 0 && x.fullScreenIntent != null;
            if (incoming && ringingKey == null) { ringingKey = n.getKey(); ring.callStarted(title); }
            else if (!incoming && n.getKey().equals(ringingKey)) endCall();
            return;
        }
        String pkg = n.getPackageName(), label;
        if (pkg.equals("com.whatsapp") || pkg.equals("com.whatsapp.w4b")) label = "CHAT";
        else if (pkg.equals(Telephony.Sms.getDefaultSmsPackage(this))) label = "SMS";
        else return;
        if (n.isOngoing() || (x.flags & Notification.FLAG_GROUP_SUMMARY) != 0) return;
        String text = title + "\n" + str(e, Notification.EXTRA_TEXT);
        if (title.isEmpty() || text.equals(sent.put(n.getKey(), text))) return;
        ring.message(label, title);
    }

    @Override public void onNotificationRemoved(StatusBarNotification n) {
        sent.remove(n.getKey());
        if (n.getKey().equals(ringingKey)) endCall();
    }

    private void endCall() { ringingKey = null; RingLink.get(this).callEnded(); }

    private static String str(Bundle b, String key) { CharSequence c = b.getCharSequence(key); return c == null ? "" : c.toString().trim(); }
}
