package pro.dewiar.app;

import android.app.Notification;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.app.Service;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.media.AudioAttributes;
import android.media.RingtoneManager;
import android.net.Uri;
import android.os.Build;
import android.os.IBinder;
import java.lang.reflect.Constructor;
import java.net.HttpURLConnection;
import java.net.URL;
import org.json.JSONArray;
import org.json.JSONObject;

/** «Близкие» на связи, когда приложение свёрнуто или экран погас (отзыв 11.10: сообщения и звонки не доходили, пока
 *  приложение закрыто). Служба переднего плана с тихим значком «Dewiar на связи» держит к облаку длинный запрос
 *  (cloud.php ?p=/close/wait: ответ приходит сразу, как в ящике появилось новое, иначе через ~20 с — и снова):
 *  пришло сообщение — уведомление «💌 Анна: новое сообщение»; звонят (kind «ring» — открытый признак звонка, само
 *  предложение звонка зашифровано) — уведомление звонка на весь экран со звонком телефона и кнопками «Ответить» /
 *  «Отклонить». Сами сообщения служба не читает: ключи и расшифровка — в интерфейсе (app.js). Пока приложение на экране
 *  (visible), уведомлений нет — всё показывает оно. Что спрашивать (адрес, вход, курсор) — тот же close_watch, что у
 *  CloseWatch; включена ли — close_live (Bridge.closeLive). */
public class CloseLive extends Service {
    static final int NOTE = 7301, RING_NOTE = 7302, NEWS_NOTE = 7303;
    static final long QUIET_MS = 15000;                      // передышка при погасшем экране, если нового не было
    private volatile boolean empty;

    private boolean screenOn() {
        android.os.PowerManager pm = (android.os.PowerManager) getSystemService(Context.POWER_SERVICE);
        return pm == null || pm.isInteractive();
    }
    static final String CH_LIVE = "close_live", CH_CALL = "close_call", ACT_DECLINE = "pro.dewiar.CLOSE_DECLINE";
    static volatile boolean visible = false;
    private static volatile Thread loop;

    /** Включить или выключить по настройкам (close_live и close_watch). Запускать можно, пока приложение на экране
     *  или сразу после загрузки телефона — так требует Android. */
    static void apply(Context c) {
        SharedPreferences pr = c.getSharedPreferences("dewiar", Context.MODE_PRIVATE);
        if (Compat.build(c, "play")) return;                 // сборка для Google Play — без этой службы (её нет в манифесте)
        boolean on = pr.getBoolean("close_live", false) && !pr.getString("close_watch", "").isEmpty();
        Intent i = new Intent(c, CloseLive.class);
        try {
            if (!on) { c.stopService(i); return; }
            // отчёты №393, №401 (29.10): «Падение приложения» — ForegroundServiceDidNotStartInTimeException: после
            // startForegroundService у службы 10 с на startForeground, а на старте приложения главный поток занят
            // WebView дольше. Приложение на экране — обычный запуск, без срока (служба сама выйдет на передний план);
            // из фона (после загрузки телефона) обычный запуск запрещён — тогда как раньше.
            try { c.startService(i); return; } catch (IllegalStateException bg) { /* фон — ниже */ }
            if (Build.VERSION.SDK_INT >= 26) Context.class.getMethod("startForegroundService", Intent.class).invoke(c, i);
        } catch (Throwable ignored) { }
    }

    @Override public IBinder onBind(Intent i) { return null; }

    @Override public int onStartCommand(Intent intent, int flags, int startId) {
        if (intent != null && ACT_DECLINE.equals(intent.getAction())) {                      // «Отклонить» на уведомлении звонка
            ((NotificationManager) getSystemService(NOTIFICATION_SERVICE)).cancel(RING_NOTE);
            return START_STICKY;
        }
        channels(this);
        Notification.Builder b = Compat.builder(this, CH_LIVE);
        PendingIntent open = PendingIntent.getActivity(this, 6, new Intent(this, MainActivity.class).setAction("pro.dewiar.CLOSE"),
                PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT);
        android.graphics.Bitmap lg = Compat.logo(this);           // знак Dewiar крупно — значок слева система красит в свой цвет
        if (lg != null) b.setLargeIcon(lg);
        b.setSmallIcon(R.drawable.ic_stat).setContentTitle("Dewiar на связи").setContentText("Сообщения и звонки близких дойдут, даже когда приложение закрыто")
                .setOngoing(true).setContentIntent(open);
        try { startForeground(NOTE, b.build()); } catch (Throwable e) { stopSelf(); return START_NOT_STICKY; }
        if (loop == null || !loop.isAlive()) {
            loop = new Thread(new Runnable() { @Override public void run() { work(); } }, "close-live");
            loop.start();
        }
        return START_STICKY;
    }

    @Override public void onDestroy() {
        Thread t = loop; loop = null;
        if (t != null) t.interrupt();
        super.onDestroy();
    }

    /* «Канал Лиры» (1.1.28): облако даёт в ответе тему (chan); служба ждёт у ретранслятора сайта (dewiar-relay,
     * /dwrapp/relay/chan/wait — asyncio, а не обработчик PHP на каждый телефон, как /close/wait) и приходит в облако,
     * только когда разбудили, — сразу (now=1). Сообщение и звонок — за секунду, а не до ~35 с при погасшем экране; без
     * нового — один запрос в ~50 с. Нет канала (свой сайт, старый сервер, «полно») — как раньше, повтор через 1–10 мин. */
    static final long FULL_MS = 300000;                        // на канале — заглянуть в облако хоть раз в 5 мин (объявления)
    private String chanTopic = "", chanStamp = "";
    private long chanRetryAt = 0, chanBack = 60000, lastFetch = 0;

    static String relayUrl(String base) {
        int i = base == null ? -1 : base.indexOf("/dwrapp/");
        return i < 0 || !base.startsWith("http") ? "" : base.substring(0, i) + "/dwrapp/relay/chan/wait";
    }

    private void work() {
        long pause = 2000;
        while (loop == Thread.currentThread()) {
            try {
                if (!chanTopic.isEmpty() && System.currentTimeMillis() >= chanRetryAt) {
                    int r = chanWait();
                    if (r < 0) { chanTopic = ""; chanStamp = ""; chanRetryAt = System.currentTimeMillis() + chanBack; chanBack = Math.min(chanBack * 2, 600000); continue; }
                    chanBack = 60000;
                    if (r == 1 || System.currentTimeMillis() - lastFetch > FULL_MS) { if (!once(true)) { stopSelf(); return; } }
                    pause = 2000;
                    continue;
                }
                if (!once(false)) { stopSelf(); return; }
                pause = 2000;
                // экран погас, а нового не было — передышка между ожиданиями: раз в ~20 с без остановки (≈4 тыс. запросов
                // в сутки) Huawei считал «частым обновлением данных в фоне» (владелец 17.11); звонок дойдёт в пределах ~35 с
                if (empty && !screenOn() && (chanTopic.isEmpty() || System.currentTimeMillis() < chanRetryAt)) Thread.sleep(QUIET_MS);
            } catch (InterruptedException e) {
                return;
            } catch (Throwable e) {                                // нет сети, облако недоступно — подождать и снова
                try { Thread.sleep(pause); } catch (InterruptedException x) { return; }
                pause = Math.min(pause * 2, 60000);
            }
        }
    }

    /** Ждать будильник своей темы у ретранслятора. -> 1 — разбудили (заглянуть в облако), 0 — тихо, -1 — канала нет
     *  (повторить позже, пока — по-старому). Сеть пропала — исключение (как у облака: подождать и снова). */
    private int chanWait() throws Exception {
        SharedPreferences pr = getSharedPreferences("dewiar", Context.MODE_PRIVATE);
        String url = relayUrl(new JSONObject(pr.getString("close_watch", "{}")).optString("base"));
        if (url.isEmpty()) return -1;
        HttpURLConnection h = (HttpURLConnection) new URL(url + "?t=" + chanTopic + "&s=" + java.net.URLEncoder.encode(chanStamp, "UTF-8")).openConnection();
        h.setConnectTimeout(15000); h.setReadTimeout(75000);
        int code = h.getResponseCode();
        if (code != 200) { h.disconnect(); return -1; }       // 404 — нет службы, 503 — полно, 429 — много с одного адреса
        JSONObject d = new JSONObject(Net.readAll(h.getInputStream()));
        if (!d.optBoolean("ok")) return -1;
        chanStamp = d.optString("s");
        return d.optBoolean("wake") ? 1 : 0;
    }

    /** Один длинный запрос (now — сразу, без ожидания: разбудил канал). -> false — служба больше не нужна (выключили). */
    private boolean once(boolean now) throws Exception {
        SharedPreferences pr = getSharedPreferences("dewiar", Context.MODE_PRIVATE);
        JSONObject w = new JSONObject(pr.getString("close_watch", "{}"));
        String base = w.optString("base"), token = w.optString("token");
        if (!pr.getBoolean("close_live", false) || base.isEmpty() || token.isEmpty()) return false;
        long seen = Math.max(w.optLong("cursor"), pr.getLong("close_notified", 0));
        HttpURLConnection h = (HttpURLConnection) new URL(base + "?p=/close/wait&after=" + seen + (now ? "&now=1" : "")).openConnection();
        h.setConnectTimeout(15000); h.setReadTimeout(45000);
        h.setRequestProperty("Authorization", "Bearer " + token);
        if (!w.optString("link").isEmpty()) h.setRequestProperty("X-Sync-Link", w.optString("link"));
        int code = h.getResponseCode();
        if (code == 401 || code == 403) { Thread.sleep(60000); return true; }
        if (code != 200) throw new Exception("облако ответило " + code);
        JSONObject d = new JSONObject(Net.readAll(h.getInputStream()));
        lastFetch = System.currentTimeMillis();
        String ch = d.optString("chan");
        if (ch.matches("[0-9a-f]{40}") && !ch.equals(chanTopic) && System.currentTimeMillis() >= chanRetryAt) { chanTopic = ch; chanStamp = ""; }
        JSONArray items = d.optJSONArray("items");
        empty = items == null || items.length() == 0;
        long last = Math.max(seen, d.optLong("last"));
        boolean fresh = false;
        for (int i = 0; items != null && i < items.length(); i++) {
            JSONObject it = items.getJSONObject(i);
            fresh |= !it.optBoolean("out");
            if (it.optBoolean("out") || visible) continue;
            String kind = it.optString("kind"), name = it.optString("name", "Близкий");
            if ("msg".equals(kind)) message(name);
            else if ("grp".equals(kind)) message(name + (it.optString("gname").isEmpty() ? " в группе" : " в «" + it.optString("gname") + "»"));   // 30.10: группы — тоже
            else if ("work".equals(kind)) work(name);           // «Работа» (0.55): от руководителя
            else if ("ring".equals(kind) && System.currentTimeMillis() / 1000 - it.optLong("ts") < 60) {
                JSONObject env = it.optJSONObject("env");
                ring(name, it.optString("peer"), env != null && env.optBoolean("video"));
            }
        }
        pr.edit().putLong("close_notified", last).apply();
        MainActivity m = MainActivity.live.get();             // приложение на экране — пусть заберёт сразу, а не с обменом
        if (fresh && visible && m != null) m.event("close_new", new JSONObject());
        // объявление для всех (кабинет → «Объявления»): уведомление один раз по номеру; на экране — покажет само приложение
        JSONObject nw = d.optJSONObject("news");
        if (nw != null && nw.optLong("id") > pr.getLong("news_notified", 0)) {
            if (!visible) news(nw);
            pr.edit().putLong("news_notified", nw.optLong("id")).apply();
        }
        return true;
    }

    private void news(JSONObject nw) {
        PendingIntent pi = PendingIntent.getActivity(this, 11, new Intent(this, MainActivity.class).setAction("pro.dewiar.NEWS"),
                PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT);
        String title = nw.optString("title"), text = nw.optString("text");
        Notification.Builder b = Compat.builder(this, Compat.CH_INFO);
        android.graphics.Bitmap lg = Compat.logo(this);
        if (lg != null) b.setLargeIcon(lg);
        b.setSmallIcon(R.drawable.ic_stat).setContentTitle(("warn".equals(nw.optString("level")) ? "⚠️ " : "📣 ") + (title.isEmpty() ? "Dewiar" : title))
                .setContentText(text).setStyle(new Notification.BigTextStyle().bigText(text)).setAutoCancel(true).setContentIntent(pi);
        ((NotificationManager) getSystemService(NOTIFICATION_SERVICE)).notify(NEWS_NOTE, b.build());
    }

    private void message(String name) {
        PendingIntent pi = PendingIntent.getActivity(this, 5, new Intent(this, MainActivity.class).setAction("pro.dewiar.CLOSE"),
                PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT);
        Notification.Builder b = Compat.builder(this, Compat.CH_INFO);
        b.setSmallIcon(R.drawable.ic_stat).setContentTitle("💌 " + name).setContentText("новое сообщение").setAutoCancel(true).setContentIntent(pi);
        ((NotificationManager) getSystemService(NOTIFICATION_SERVICE)).notify(("close:" + name).hashCode(), b.build());
    }

    private void work(String name) {
        PendingIntent pi = PendingIntent.getActivity(this, 7, new Intent(this, MainActivity.class).setAction("pro.dewiar.WORK"),
                PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT);
        Notification.Builder b = Compat.builder(this, Compat.CH_INFO);
        b.setSmallIcon(R.drawable.ic_stat).setContentTitle("💼 Работа · " + name).setContentText("новое по поручениям — откройте «Работу»").setAutoCancel(true).setContentIntent(pi);
        ((NotificationManager) getSystemService(NOTIFICATION_SERVICE)).notify(("work:" + name).hashCode(), b.build());
    }

    /** Звонок: на весь экран (на заблокированном тоже), звонок телефона, «Ответить» — открыть Dewiar и сразу ответить. */
    private void ring(String name, String pid, boolean video) {
        Intent answer = new Intent(this, MainActivity.class).setAction("pro.dewiar.CLOSE_CALL").putExtra("pid", pid).putExtra("answer", true)
                .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
        Intent show = new Intent(this, MainActivity.class).setAction("pro.dewiar.CLOSE_CALL").putExtra("pid", pid).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
        int fl = PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT;
        PendingIntent pa = PendingIntent.getActivity(this, 8, answer, fl), ps = PendingIntent.getActivity(this, 9, show, fl);
        PendingIntent pd = PendingIntent.getService(this, 10, new Intent(this, CloseLive.class).setAction(ACT_DECLINE), fl);
        Notification.Builder b = Compat.builder(this, CH_CALL);
        b.setSmallIcon(R.drawable.ic_stat).setContentTitle("📞 " + name).setContentText(video ? "видеозвонок через Dewiar" : "звонит через Dewiar")
                .setCategory(Notification.CATEGORY_CALL).setPriority(Notification.PRIORITY_MAX).setAutoCancel(true)
                .setContentIntent(ps).setFullScreenIntent(ps, true)
                .addAction(new Notification.Action.Builder(R.drawable.ic_stat, "Ответить", pa).build())
                .addAction(new Notification.Action.Builder(R.drawable.ic_stat, "Отклонить", pd).build());
        if (Build.VERSION.SDK_INT < 26) b.setSound(RingtoneManager.getDefaultUri(RingtoneManager.TYPE_RINGTONE)).setVibrate(new long[] { 0, 800, 600, 800 });
        try { Notification.Builder.class.getMethod("setTimeoutAfter", long.class).invoke(b, 50000L); } catch (Throwable ignored) { }
        Notification n = b.build();
        n.flags |= Notification.FLAG_INSISTENT;                     // звонит, пока не ответят или не отклонят
        ((NotificationManager) getSystemService(NOTIFICATION_SERVICE)).notify(RING_NOTE, n);
    }

    static void cancelRing(Context c) {
        ((NotificationManager) c.getSystemService(NOTIFICATION_SERVICE)).cancel(RING_NOTE);
    }

    /** Каналы: «Dewiar на связи» — тихий, без значка в строке; «Звонки близких» — важный, со звонком телефона. */
    static void channels(Context c) {
        if (Build.VERSION.SDK_INT < 26) return;
        try {
            NotificationManager nm = (NotificationManager) c.getSystemService(Context.NOTIFICATION_SERVICE);
            Class<?> chc = Class.forName("android.app.NotificationChannel");
            Constructor<?> k = chc.getConstructor(String.class, CharSequence.class, int.class);
            java.lang.reflect.Method create = NotificationManager.class.getMethod("createNotificationChannel", chc);
            Object live = k.newInstance(CH_LIVE, "Dewiar на связи", 1 /* IMPORTANCE_MIN */);
            chc.getMethod("setShowBadge", boolean.class).invoke(live, false);
            create.invoke(nm, live);
            if (NotificationManager.class.getMethod("getNotificationChannel", String.class).invoke(nm, CH_CALL) == null) {
                Object call = k.newInstance(CH_CALL, "Звонки близких", 4 /* IMPORTANCE_HIGH */);
                Uri tone = RingtoneManager.getDefaultUri(RingtoneManager.TYPE_RINGTONE);
                AudioAttributes aa = new AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_NOTIFICATION_RINGTONE)
                        .setContentType(AudioAttributes.CONTENT_TYPE_SONIFICATION).build();
                chc.getMethod("setSound", Uri.class, AudioAttributes.class).invoke(call, tone, aa);
                chc.getMethod("enableVibration", boolean.class).invoke(call, true);
                chc.getMethod("setVibrationPattern", long[].class).invoke(call, (Object) new long[] { 0, 800, 600, 800 });
                create.invoke(nm, call);
            }
        } catch (Throwable ignored) { }
    }
}
