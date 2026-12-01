package pro.dewiar.app;

import android.app.NotificationManager;
import android.content.Context;
import android.content.SharedPreferences;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.util.Iterator;
import org.json.JSONArray;
import org.json.JSONObject;

/** «Услышали» напоминание — на всех своих устройствах (владелец 01.12: «на компьютере нажал „Сделано“, а телефон звенит,
 *  пока не разблокирую и не найду уведомление в шторке… и наоборот»).
 *  • Здесь нажали «Стоп», «Сделано», «Отложить» или смахнули — в синхронизацию уходит отметка reminder:ack-<id>
 *    ({kind: "ack", ack_of, acked, at: 0}; at=0 — прежние версии такую запись пропускают), компьютер замолкает сам.
 *  • Пока здесь звенит или висит уведомление (до 10 минут) — проверка раз в 20 с (RemWatch.check); пришла отметка
 *    с компьютера — звук смолкает, окно закрывается, уведомление уходит из шторки (ackedElsewhere).
 *  Отметка — без текста напоминания (только его id и время), поэтому идёт открытой и при шифровании синхронизации. */
final class RemAck {
    private RemAck() { }

    static final long WATCH_MS = 10 * 60000L, STEP_MS = 20000L;
    private static volatile boolean watching = false;

    static String base(String id) { return id == null ? "" : id.replaceAll("-s\\d+$", ""); }

    /** Здесь услышали — отметку в облако (в фоне; нет сети — не беда: звонок там смолкнет сам). */
    static void send(final Context c, final String id) {
        final String b = base(id);
        if (b.isEmpty() || b.startsWith("ack-")) return;
        shownForget(c, id);
        new Thread(new Runnable() { @Override public void run() {
            try {
                SharedPreferences pr = c.getSharedPreferences("dewiar", Context.MODE_PRIVATE);
                JSONObject w = new JSONObject(pr.getString("rem_watch", "{}"));
                String baseUrl = w.optString("base"), token = w.optString("token");
                if (baseUrl.isEmpty() || token.isEmpty()) return;
                long now = System.currentTimeMillis();
                JSONObject data = new JSONObject().put("text", "").put("at", 0).put("kind", "ack").put("ack_of", b).put("acked", now)
                        .put("repeat", JSONObject.NULL).put("paused", false);
                JSONObject ch = new JSONObject().put("kind", "reminder").put("id", "ack-" + b).put("data", data).put("updated", now);
                JSONObject body = new JSONObject().put("since", Math.max(w.optLong("since"), pr.getLong("rem_since", 0)))
                        .put("device", "").put("kinds", new JSONArray().put("reminder")).put("changes", new JSONArray().put(ch));
                HttpURLConnection h = (HttpURLConnection) new URL(baseUrl + "?p=/sync").openConnection();
                h.setConnectTimeout(8000); h.setReadTimeout(12000); h.setDoOutput(true); h.setRequestMethod("POST");
                h.setRequestProperty("Authorization", "Bearer " + token);
                h.setRequestProperty("Content-Type", "application/json");
                if (!w.optString("link").isEmpty()) h.setRequestProperty("X-Sync-Link", w.optString("link"));
                h.getOutputStream().write(body.toString().getBytes(StandardCharsets.UTF_8));
                h.getResponseCode();
                h.disconnect();
            } catch (Throwable ignored) { }
        } }).start();
    }

    // ---------- что показано (звенит или висит в шторке): SharedPreferences "alarms" → shown {id: fired} ----------
    private static SharedPreferences prefs(Context c) { return c.getSharedPreferences("alarms", Context.MODE_PRIVATE); }

    private static synchronized JSONObject shownAll(Context c) {
        try { return new JSONObject(prefs(c).getString("shown", "{}")); } catch (Exception e) { return new JSONObject(); }
    }

    /** Уведомление показано: запомнить и начать частую проверку «не услышали ли там». */
    static synchronized void shown(Context c, String id, long fired) {
        try {
            JSONObject all = shownAll(c);
            if (!all.has(id)) all.put(id, fired);
            long cut = System.currentTimeMillis() - 12 * 3600000L;
            for (Iterator<String> it = all.keys(); it.hasNext(); ) { String k = it.next(); if (all.optLong(k) < cut) it.remove(); }
            prefs(c).edit().putString("shown", all.toString()).apply();
        } catch (Exception ignored) { }
        watch(c.getApplicationContext());
    }

    static synchronized void shownForget(Context c, String id) {
        try {
            JSONObject all = shownAll(c);
            if (all.has(id)) { all.remove(id); prefs(c).edit().putString("shown", all.toString()).apply(); }
        } catch (Exception ignored) { }
    }

    /** Пришло «услышали» с другого устройства: всё, что здесь показано по этому напоминанию и сработало не позже, —
     *  замолкает и уходит из шторки. -> сколько сняли. */
    static int ackedElsewhere(Context c, String ackOf, long acked) {
        int n = 0;
        JSONObject all = shownAll(c);
        for (Iterator<String> it = all.keys(); it.hasNext(); ) {
            String id = it.next();
            if (!base(id).equals(ackOf) || all.optLong(id) > acked + 60000L) continue;      // сработало уже после — это новый раз
            AlarmReceiver.stopped(c, id);
            ((NotificationManager) c.getSystemService(Context.NOTIFICATION_SERVICE)).cancel(id.hashCode());
            AlarmActivity.closeIfOpen(id);
            shownForget(c, id);
            n++;
        }
        return n;
    }

    /** Частая проверка, пока что-то показано (не дольше WATCH_MS с последнего показа); одна на всё приложение. */
    private static void watch(final Context c) {
        if (watching) return;
        watching = true;
        new Thread(new Runnable() { @Override public void run() {
            try {
                while (true) {
                    try { Thread.sleep(STEP_MS); } catch (InterruptedException e) { break; }
                    JSONObject all = shownAll(c);
                    long newest = 0;
                    for (Iterator<String> it = all.keys(); it.hasNext(); ) newest = Math.max(newest, all.optLong(it.next()));
                    if (all.length() == 0 || System.currentTimeMillis() - newest > WATCH_MS) break;
                    try { RemWatch.check(c, 5000, 8000); } catch (Throwable ignored) { }
                }
            } finally { watching = false; }
        } }, "rem-ack").start();
    }
}
