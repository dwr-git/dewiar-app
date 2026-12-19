package pro.dewiar.app;

import android.app.Notification;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.os.Build;
import android.os.Vibrator;
import android.webkit.JavascriptInterface;
import android.widget.Toast;
import java.io.File;
import java.io.FileInputStream;
import org.json.JSONArray;
import org.json.JSONObject;

/** Мост WebView → телефон: всё, что интерфейс может попросить, — window.Dewiar.<метод>(…) в app.js (там же заглушка
 *  с теми же именами для проверки в браузере — новый метод добавляй в обе стороны). Методы зовутся из потока JavaBridge,
 *  не из главного: что трогает экран — через runOnUiThread. Короткое отвечает сразу строкой (JSON — строкой, "" — нет),
 *  долгое (сеть, слух, голос, радио) — позже событиями window.N.ev({type, …}) через MainActivity.event. */
public final class Bridge {
    private final MainActivity a;
    private final SharedPreferences prefs;

    Bridge(MainActivity a) {
        this.a = a;
        this.prefs = a.getSharedPreferences("dewiar", Context.MODE_PRIVATE);
    }

    // ---------- общее ----------

    /** Версия, устройство, есть ли распознавание и синтез речи и текст последнего падения (crash.txt пишет App.java). */
    @JavascriptInterface public String info() {
        try {
            String crash = "";
            File f = new File(a.getFilesDir(), "crash.txt");
            if (f.exists()) crash = Net.readAll(new FileInputStream(f));
            return new JSONObject().put("version", BuildInfo.VERSION).put("sdk", Build.VERSION.SDK_INT)
                    .put("android", Build.VERSION.RELEASE).put("device", Build.MANUFACTURER + " " + Build.MODEL)
                    .put("recognizer", Speech.systemAvailable(a)).put("tts", a.tts.ready()).put("crash", crash).put("aid", joinAid())
                    .put("store", store()).toString();
        } catch (Exception e) { return "{}"; }
    }

    /** Сборка для магазинов (Dewiar-X-store.apk, build_apk.sh): метка pro.dewiar.store в манифесте — обновляет магазин,
     *  приложение само обновлений не ищет (в этой сборке нет и разрешения ставить пакеты). */
    private boolean store() {
        try {
            android.content.pm.ApplicationInfo ai = a.getPackageManager().getApplicationInfo(a.getPackageName(), android.content.pm.PackageManager.GET_META_DATA);
            return ai.metaData != null && ai.metaData.get("pro.dewiar.store") != null;
        } catch (Exception e) { return false; }
    }

    /** 0.82.1 (владелец 04.11: «Забыть ключ» и переустановка давали новый подарок): номер этого телефона для сайта — хэш
     *  ANDROID_ID (у каждого приложения свой и переживает переустановку); сам ANDROID_ID наружу не уходит. Нет — "". */
    private String joinAid() {
        try {
            String id = android.provider.Settings.Secure.getString(a.getContentResolver(), android.provider.Settings.Secure.ANDROID_ID);
            if (id == null || id.isEmpty()) return "";
            byte[] h = java.security.MessageDigest.getInstance("SHA-256").digest(("dewiar-join|" + id).getBytes("UTF-8"));
            StringBuilder sb = new StringBuilder("an-");
            for (int i = 0; i < 20; i++) sb.append(String.format("%02x", h[i]));
            return sb.toString();
        } catch (Exception e) { return ""; }
    }

    // ---------- обновление внутри приложения (Update.java) ----------
    @JavascriptInterface public void updateGet(String url, String sha256) { Update.download(a, url, sha256); }
    @JavascriptInterface public String updateInstall() { return Update.install(a); }
    @JavascriptInterface public boolean updateCanInstall() { return Update.canInstall(a); }
    @JavascriptInterface public boolean updateReady() { return Update.apk(a).isFile(); }
    /** «Загрузки» системы — убрать старые Dewiar-….apk, скачанные раньше браузером. */
    @JavascriptInterface public boolean openDownloads() {
        try { a.startActivity(new Intent("android.intent.action.VIEW_DOWNLOADS").addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)); return true; }
        catch (Exception e) { return false; }
    }

    // ---------- «освободи место» (18.10): системное «Хранилище», размер Dewiar и свой кэш ----------
    private static long du(File f) {
        if (f == null || !f.exists()) return 0;
        if (f.isFile()) return f.length();
        long n = 0; File[] l = f.listFiles();
        if (l != null) for (File x : l) n += du(x);
        return n;
    }
    /** Сколько занимает Dewiar: {cache, data} в байтах (кэш — голоса, страницы, скачанное обновление; данные — заметки,
     *  настройки, журнал). */
    @JavascriptInterface public String appSize() {
        try {
            long cache = du(a.getCacheDir()) + du(a.getExternalCacheDir());
            long data = du(a.getFilesDir()) + du(new File(a.getApplicationInfo().dataDir, "app_webview")) + du(a.getExternalFilesDir(null));
            return new JSONObject().put("cache", cache).put("data", data).toString();
        } catch (Exception e) { return "{}"; }
    }
    private static void wipe(File d) {
        File[] l = d == null ? null : d.listFiles();
        if (l != null) for (File x : l) { if (x.isDirectory()) wipe(x); //noinspection ResultOfMethodCallIgnored
            x.delete(); }
    }
    /** Почистить свой кэш (голоса заново скачаются при надобности). -> сколько байт освобождено. */
    @JavascriptInterface public long clearOwnCache() {
        long before = du(a.getCacheDir()) + du(a.getExternalCacheDir());
        wipe(a.getCacheDir()); wipe(a.getExternalCacheDir());
        a.runOnUiThread(new Runnable() { @Override public void run() { try { a.clearWebCache(); } catch (Throwable ignored) { } } });
        return Math.max(0, before - du(a.getCacheDir()) - du(a.getExternalCacheDir()));
    }
    /** Системное «Хранилище»: Android сам покажет, что занимает место, и предложит очистку. */
    @JavascriptInterface public boolean openStorage() {
        try { a.startActivity(new Intent("android.settings.INTERNAL_STORAGE_SETTINGS").addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)); return true; }
        catch (Exception e) {
            try { a.startActivity(new Intent(android.provider.Settings.ACTION_SETTINGS).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)); return true; }
            catch (Exception x) { return false; }
        }
    }

    /** Сила телефона для «лёгкого режима» (app.js liteWhy): память, «маломощный» по мнению Android, ядра, экономия батареи. */
    @JavascriptInterface public String deviceClass() {
        try {
            android.app.ActivityManager am = (android.app.ActivityManager) a.getSystemService(Context.ACTIVITY_SERVICE);
            android.app.ActivityManager.MemoryInfo mi = new android.app.ActivityManager.MemoryInfo();
            am.getMemoryInfo(mi);
            android.os.PowerManager pm = (android.os.PowerManager) a.getSystemService(Context.POWER_SERVICE);
            return new JSONObject().put("ram_mb", mi.totalMem / (1024 * 1024)).put("low_ram", am.isLowRamDevice())
                    .put("cores", Runtime.getRuntime().availableProcessors()).put("power_save", pm != null && pm.isPowerSaveMode()).toString();
        } catch (Exception e) { return "{}"; }
    }

    @JavascriptInterface public void clearCrash() {
        //noinspection ResultOfMethodCallIgnored
        new File(a.getFilesDir(), "crash.txt").delete();
    }

    /** Что пришло до загрузки страницы (кнопка помощника, ярлык, ссылка dewiar://, «Поделиться») — забрать один раз. */
    @JavascriptInterface public String takeIntent() { return a.takePending(); }

    /* «Для старших» при закрытом приложении (0.65): план заранее зашифрованных сообщений присматривающим (senior.js srArm). */
    @JavascriptInterface public void srPlan(String json) { SeniorGuard.plan(a, json); }

    /* «Дома по Wi-Fi» (0.65): свои адреса в домашней сети [{ip, wifi}] — найти компьютер, если роутер дал ему другой адрес.
       Разрешений не нужно: только адреса своих сетевых интерфейсов. */
    @JavascriptInterface public String lanIps() {
        JSONArray out = new JSONArray();
        try {
            java.util.Enumeration<java.net.NetworkInterface> it = java.net.NetworkInterface.getNetworkInterfaces();
            while (it != null && it.hasMoreElements()) {
                java.net.NetworkInterface ni = it.nextElement();
                if (!ni.isUp() || ni.isLoopback()) continue;
                String nm = String.valueOf(ni.getName());
                boolean wifi = nm.startsWith("wlan") || nm.startsWith("eth") || nm.startsWith("ap") || nm.startsWith("swlan");
                for (java.net.InterfaceAddress ia : ni.getInterfaceAddresses()) {
                    java.net.InetAddress ad = ia.getAddress();
                    if (ad instanceof java.net.Inet4Address && ad.isSiteLocalAddress()) {
                        JSONObject o = new JSONObject(); o.put("ip", ad.getHostAddress()); o.put("wifi", wifi); out.put(o);
                    }
                }
            }
        } catch (Exception e) { /* нет сети — пусто */ }
        return out.toString();
    }

    // настройки и состояние интерфейса: ключ → строка в SharedPreferences "dewiar" (в браузерной заглушке app.js — localStorage)
    @JavascriptInterface public String pref(String key) { return prefs.getString(key, ""); }

    @JavascriptInterface public void setPref(String key, String value) {
        prefs.edit().putString(key, value).apply();
        if ("look_body".equals(key) || "widget_look".equals(key)) CaptureWidget.refresh(a);   // сменили тему или вид значка — значок «Записать» на экране тоже
    }

    @JavascriptInterface public void toast(final String t) {
        a.runOnUiThread(new Runnable() { @Override public void run() { Toast.makeText(a, t, Toast.LENGTH_SHORT).show(); } });
    }

    @JavascriptInterface public void vibrate(int ms) {
        try { ((Vibrator) a.getSystemService(Context.VIBRATOR_SERVICE)).vibrate(Math.max(10, Math.min(ms, 1000))); } catch (Throwable ignored) { }
    }

    @JavascriptInterface public void share(String text) {
        Intent i = new Intent(Intent.ACTION_SEND).setType("text/plain").putExtra(Intent.EXTRA_TEXT, text);
        a.startActivity(Intent.createChooser(i, "Отправить").addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
    }

    /** Цвет строки состояния и панели жестов под тему оформления (светлые темы — тёмные значки). color — "#rrggbb". */
    @JavascriptInterface public void bars(final String color, final boolean light) {
        a.runOnUiThread(new Runnable() { @Override public void run() {
            try {
                int c = android.graphics.Color.parseColor(color);
                android.view.Window w = a.getWindow();
                w.setStatusBarColor(c);
                w.setNavigationBarColor(c);
                a.web.setBackgroundColor(c);
                if (a.root != null) a.root.setBackgroundColor(c);   // Android 15+: цвет под панелями — это фон корня
                android.view.View v = w.getDecorView();
                int f = v.getSystemUiVisibility() & ~(0x2000 | 0x10);   // LIGHT_STATUS_BAR (API 23), LIGHT_NAVIGATION_BAR (API 26)
                if (light) f |= 0x2000 | (Build.VERSION.SDK_INT >= 26 ? 0x10 : 0);
                v.setSystemUiVisibility(f);
            } catch (Throwable e) { }
        } });
    }

    /** «Близкие» в фоне (CloseWatch): что спрашивать у облака — {base, token, link, cursor} строкой JSON; "" — выключить. */
    @JavascriptInterface public void closeWatch(String json) {
        prefs.edit().putString("close_watch", json == null ? "" : json).apply();
        CloseWatch.schedule(a, json != null && !json.isEmpty());
        CloseLive.apply(a);
    }

    /** Напоминания с других устройств в фоне (RemWatch, 1.0.36): {base, token, link, since, sid} строкой JSON; "" — выключить. */
    /** «Услышали» напоминание на компьютере (синхронизация, app.js syncApply): здесь замолкнуть и убрать из шторки (01.12). */
    @JavascriptInterface public void remAcked(String id, String acked) {
        try { RemAck.ackedElsewhere(a, id, Long.parseLong(acked)); } catch (Throwable ignored) { }
    }

    @JavascriptInterface public void remWatch(String json) {
        prefs.edit().putString("rem_watch", json == null ? "" : json).apply();
        RemWatch.schedule(a, json != null && !json.isEmpty());
    }

    /** «Лира заметила» (Notice, 0.97): что смотреть в фоне — {on, lat, lon, place, who, days} строкой JSON; "" — выключить. */
    @JavascriptInterface public void notice(String json) {
        prefs.edit().putString("notice", json == null ? "" : json).apply();
        boolean on = false; try { on = json != null && !json.isEmpty() && new org.json.JSONObject(json).optBoolean("on"); } catch (Throwable ignored) { }
        Notice.schedule(a, on);
    }

    /** Сколько раз «Лира заметила» уже говорила (для счётчика «чем пользуются» и проверки). */
    @JavascriptInterface public int noticeCount() { return prefs.getInt("notice_n", 0); }

    /** «Близкие» на связи, когда приложение закрыто (служба CloseLive): включить или выключить. */
    @JavascriptInterface public void closeLive(boolean on) {
        prefs.edit().putBoolean("close_live", on).apply();
        CloseLive.apply(a);
    }

    /** Системный размер шрифта (Настройки → Экран → Размер шрифта): 1.0 — обычный. №813 (пакет 17.11): «нет возможности
     *  изменить размер текста — неудобно тем, у кого проблемы со зрением»; приложение увеличивается целиком (app.js). */
    @JavascriptInterface public float fontScale() {
        try { return a.getResources().getConfiguration().fontScale; } catch (Throwable e) { return 1f; }
    }

    /** Не усыпляет ли система Dewiar в фоне (экономия батареи). До Android 6 — не усыпляет. */
    @JavascriptInterface public boolean batteryOk() {
        if (Build.VERSION.SDK_INT < 23) return true;
        try {
            android.os.PowerManager pm = (android.os.PowerManager) a.getSystemService(Context.POWER_SERVICE);
            return (Boolean) android.os.PowerManager.class.getMethod("isIgnoringBatteryOptimizations", String.class).invoke(pm, a.getPackageName());
        } catch (Throwable e) { return true; }
    }

    /** Попросить систему не усыплять Dewiar: окно Android «Разрешить работу в фоне?». Не вышло — настройки батареи. */
    @JavascriptInterface public void askBattery() {
        a.runOnUiThread(new Runnable() { @Override public void run() {
            try {
                a.startActivity(new Intent("android.settings.REQUEST_IGNORE_BATTERY_OPTIMIZATIONS", android.net.Uri.parse("package:" + a.getPackageName())));
            } catch (Throwable e) {
                try { a.startActivity(new Intent("android.settings.IGNORE_BATTERY_OPTIMIZATION_SETTINGS")); } catch (Throwable ignored) { }
            }
        } });
    }

    // ---------- звук напоминаний (Sounds) ----------
    private android.media.MediaPlayer trying;
    private String tryingId = "";

    /** Выбранный звук и название своего файла: {"id": "chime", "custom": "моя мелодия.mp3"}. */
    @JavascriptInterface public String alarmSound() {
        try {
            return new JSONObject().put("id", Sounds.current(a)).put("custom", Sounds.customFile(a).isFile() ? prefs.getString("alarm_custom_name", "Свой звук") : "")
                    .put("soft", Sounds.softOn(a)).toString();
        } catch (Exception e) { return "{}"; }
    }

    /** Идея №72: напоминания о делах — громкостью уведомлений (кнопки громкости телефона), будильник — по-прежнему своей. */
    @JavascriptInterface public boolean alarmSoundSoft(boolean on) {
        Sounds.setSoft(a, on);
        return Sounds.softOn(a);
    }

    @JavascriptInterface public boolean alarmSoundSet(String id) {
        if (Sounds.res(id) == 0 && !"system".equals(id) && !("custom".equals(id) && Sounds.customFile(a).isFile())) return false;
        Sounds.set(a, id);
        return true;
    }

    /** Послушать: играет один раз; тот же звук ещё раз — стоп. -> играет ли сейчас. */
    @JavascriptInterface public synchronized boolean alarmSoundTry(String id) {
        boolean same = id.equals(tryingId) && trying != null;
        try { if (trying != null) { trying.stop(); trying.release(); } } catch (Throwable ignored) { }
        trying = null; tryingId = "";
        if (same || id.isEmpty()) return false;
        trying = Sounds.play(a, id, false, 0.8f);
        if (trying == null) return false;
        tryingId = id;
        final android.media.MediaPlayer p = trying;
        p.setOnCompletionListener(new android.media.MediaPlayer.OnCompletionListener() { @Override public void onCompletion(android.media.MediaPlayer m) {
            synchronized (Bridge.this) { if (trying == p) { trying = null; tryingId = ""; } }
            try { m.release(); } catch (Throwable ignored) { }
            a.event("sound_end", new JSONObject());
        } });
        return true;
    }

    /** Свой звук: файл из выбора (base64) → files/alarm_custom, сразу выбран. Не звучит (не аудио) — ошибка текстом, "" — ок. */
    @JavascriptInterface public String alarmSoundCustom(String b64, String name) {
        try {
            byte[] data = android.util.Base64.decode(b64, android.util.Base64.DEFAULT);
            if (data.length > 12 * 1024 * 1024) return "файл больше 12 МБ";
            java.io.File tmp = new java.io.File(a.getFilesDir(), "alarm_custom.new");
            java.io.FileOutputStream o = new java.io.FileOutputStream(tmp);
            o.write(data); o.close();
            android.media.MediaPlayer test = new android.media.MediaPlayer();
            try { test.setDataSource(tmp.getAbsolutePath()); test.prepare(); }
            catch (Throwable e) { //noinspection ResultOfMethodCallIgnored
                tmp.delete(); return "этот файл телефон не может проиграть"; }
            finally { try { test.release(); } catch (Throwable ignored) { } }
            java.io.File dst = Sounds.customFile(a);
            //noinspection ResultOfMethodCallIgnored
            dst.delete();
            if (!tmp.renameTo(dst)) return "не удалось сохранить файл";
            prefs.edit().putString("alarm_custom_name", name == null || name.isEmpty() ? "Свой звук" : name).apply();
            Sounds.set(a, "custom");
            return "";
        } catch (Throwable e) { return "не удалось сохранить файл"; }
    }

    /** Скопировать текст в буфер обмена (кнопка «Копировать» под ответом). -> удалось ли. */
    @JavascriptInterface public boolean copy(final String text) {
        final boolean[] ok = {false};
        final java.util.concurrent.CountDownLatch done = new java.util.concurrent.CountDownLatch(1);
        a.runOnUiThread(new Runnable() { @Override public void run() {
            try {
                android.content.ClipboardManager cm = (android.content.ClipboardManager) a.getSystemService(android.content.Context.CLIPBOARD_SERVICE);
                cm.setPrimaryClip(android.content.ClipData.newPlainText("Dewiar", text));
                ok[0] = true;
            } catch (Throwable e) { ok[0] = false; }
            done.countDown();
        } });
        try { done.await(1, java.util.concurrent.TimeUnit.SECONDS); } catch (InterruptedException e) { }
        return ok[0];
    }

    /** Пароль из «Сейфа» (safe.js, 03.11): в буфер с пометкой «секрет» (Android 13+ не показывает его во всплывающем
     *  превью и клавиатурах) и через seconds секунд — стереть, если там всё ещё он. Не дали прочитать буфер (приложение
     *  в фоне, Android 10+) — стираем всё равно: пароль в буфере не должен жить дольше обещанного. -> удалось ли. */
    private int secretSeq = 0;
    @JavascriptInterface public boolean copySecret(final String text, final int seconds) {
        final boolean[] ok = {false};
        final java.util.concurrent.CountDownLatch done = new java.util.concurrent.CountDownLatch(1);
        a.runOnUiThread(new Runnable() { @Override public void run() {
            try {
                final android.content.ClipboardManager cm = (android.content.ClipboardManager) a.getSystemService(android.content.Context.CLIPBOARD_SERVICE);
                android.content.ClipData clip = android.content.ClipData.newPlainText("Dewiar", text);
                try {                                          // ClipDescription.setExtras — API 24, сборка — против API 23
                    android.os.PersistableBundle ex = new android.os.PersistableBundle();
                    ex.putBoolean("android.content.extra.IS_SENSITIVE", true);
                    android.content.ClipDescription.class.getMethod("setExtras", android.os.PersistableBundle.class).invoke(clip.getDescription(), ex);
                } catch (Throwable e) { /* старый Android — без пометки */ }
                cm.setPrimaryClip(clip);
                final int my = ++secretSeq;
                new android.os.Handler(android.os.Looper.getMainLooper()).postDelayed(new Runnable() { @Override public void run() {
                    if (my != secretSeq) return;                  // скопировали другой пароль — сотрёт его таймер
                    try {
                        android.content.ClipData c = cm.getPrimaryClip();
                        if (c != null && c.getItemCount() > 0) {
                            CharSequence t = c.getItemAt(0).getText();
                            if (t != null && !text.contentEquals(t)) return;   // в буфере уже другое — не трогаем
                        }
                    } catch (Throwable e) { /* нет доступа — стираем */ }
                    try {
                        if (android.os.Build.VERSION.SDK_INT >= 28) android.content.ClipboardManager.class.getMethod("clearPrimaryClip").invoke(cm);
                        else cm.setPrimaryClip(android.content.ClipData.newPlainText("", ""));
                    } catch (Throwable e) {
                        try { cm.setPrimaryClip(android.content.ClipData.newPlainText("", "")); } catch (Throwable e2) { }
                    }
                } }, Math.max(5, Math.min(300, seconds)) * 1000L);
                ok[0] = true;
            } catch (Throwable e) { ok[0] = false; }
            done.countDown();
        } });
        try { done.await(1, java.util.concurrent.TimeUnit.SECONDS); } catch (InterruptedException e) { }
        return ok[0];
    }

    /** Открыт «Сейф» — экран без снимков: ни скриншота, ни картинки в «недавних приложениях» (FLAG_SECURE). */
    /** Сейф отпечатком (SafeKey): none | off | on. */
    @JavascriptInterface public String safeBioState() { return SafeKey.state(a); }
    /** Включить: ключ сейфа (base64) — под защиту экрана блокировки; ответ — событием safebio {op: save}. */
    @JavascriptInterface public void safeBioSave(final String keyB64) {
        a.runOnUiThread(new Runnable() { @Override public void run() { SafeKey.save(a, keyB64); } });
    }
    /** Открыть: системное подтверждение (отпечаток, лицо, PIN) → событие safebio {op: open, ok, key}. */
    @JavascriptInterface public void safeBioOpen() {
        a.runOnUiThread(new Runnable() { @Override public void run() { SafeKey.open(a); } });
    }
    @JavascriptInterface public void safeBioForget() { SafeKey.forget(a); }

    @JavascriptInterface public void secureScreen(final boolean on) {
        a.runOnUiThread(new Runnable() { @Override public void run() {
            try {
                if (on) a.getWindow().addFlags(android.view.WindowManager.LayoutParams.FLAG_SECURE);
                else a.getWindow().clearFlags(android.view.WindowManager.LayoutParams.FLAG_SECURE);
            } catch (Throwable e) { }
        } });
    }

    /** Текст — прямо в нужный мессенджер (MAX, Telegram…): получателя выбирает человек. Нет приложения — false. */
    @JavascriptInterface public boolean shareTo(String pkg, String text) {
        try {
            Intent i = new Intent(Intent.ACTION_SEND).setType("text/plain").putExtra(Intent.EXTRA_TEXT, text)
                    .setPackage(pkg).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
            a.startActivity(i);
            return true;
        } catch (Throwable e) { return false; }
    }

    @JavascriptInterface public void keepScreen(boolean on) { a.keepScreen(on); }
    @JavascriptInterface public void immersive(boolean on) { a.immersive(on); }

    @JavascriptInterface public boolean has(String perm) { return a.has(perm); }

    /** Открыть экран настроек Android: assistant — помощник по умолчанию, alarms — точные будильники, tts — синтез речи,
     *  voice — голосовой ввод, иначе — страница приложения (там уведомления и разрешения). Пробует по порядку: у разных
     *  производителей нет то одного, то другого экрана. false — не открылся ни один. */
    @JavascriptInterface public boolean openSettings(String what) {
        String[] acts;
        if ("assistant".equals(what)) acts = new String[]{"android.settings.MANAGE_DEFAULT_APPS_SETTINGS", "android.settings.VOICE_INPUT_SETTINGS"};
        else if ("alarms".equals(what)) acts = new String[]{"android.settings.REQUEST_SCHEDULE_EXACT_ALARM", "android.settings.APPLICATION_DETAILS_SETTINGS"};
        // 0.87: окно напоминания поверх блокировки (Android 14+ — отдельное разрешение) и автозапуск у оболочек телефонов
        else if ("fullscreen".equals(what)) acts = new String[]{"android.settings.MANAGE_APP_USE_FULL_SCREEN_INTENT", "android.settings.APP_NOTIFICATION_SETTINGS", "android.settings.APPLICATION_DETAILS_SETTINGS"};
        else if ("notifications".equals(what)) acts = new String[]{"android.settings.APP_NOTIFICATION_SETTINGS", "android.settings.APPLICATION_DETAILS_SETTINGS"};
        else if ("autostart".equals(what)) { if (openAutostart()) return true; acts = new String[]{"android.settings.APPLICATION_DETAILS_SETTINGS"}; }
        else if ("tts".equals(what)) acts = new String[]{"com.android.settings.TTS_SETTINGS"};
        else if ("voice".equals(what)) acts = new String[]{"android.settings.VOICE_INPUT_SETTINGS"};
        else if ("accessibility".equals(what)) acts = new String[]{"android.settings.ACCESSIBILITY_SETTINGS"};
        // экраны для «включи Bluetooth» и т. п. (отзыв 19.10, Android 13: «попросил включить блютуз, а она на вкладку вайфай»):
        // сам переключить их Android приложениям не даёт — открываем нужный экран сразу, дальше руки или человек жмут переключатель.
        // panel.action.* — шторка с переключателем (Android 10+), на старых — обычный экран настроек
        else if ("bluetooth".equals(what)) acts = new String[]{"android.settings.BLUETOOTH_SETTINGS"};
        else if ("wifi".equals(what)) acts = new String[]{"android.settings.panel.action.WIFI", "android.settings.WIFI_SETTINGS"};
        else if ("internet".equals(what)) acts = new String[]{"android.settings.panel.action.INTERNET_CONNECTIVITY", "android.settings.WIRELESS_SETTINGS"};
        else if ("nfc".equals(what)) acts = new String[]{"android.settings.panel.action.NFC", "android.settings.NFC_SETTINGS"};
        else if ("airplane".equals(what)) acts = new String[]{"android.settings.AIRPLANE_MODE_SETTINGS", "android.settings.WIRELESS_SETTINGS"};
        else if ("display".equals(what)) acts = new String[]{"android.settings.DISPLAY_SETTINGS"};
        else if ("sound".equals(what)) acts = new String[]{"android.settings.panel.action.VOLUME", "android.settings.SOUND_SETTINGS"};
        else if ("data".equals(what)) acts = new String[]{"android.settings.DATA_ROAMING_SETTINGS", "android.settings.WIRELESS_SETTINGS"};
        else if ("hotspot".equals(what)) acts = new String[]{"android.settings.WIRELESS_SETTINGS"};
        else if ("location".equals(what)) acts = new String[]{"android.settings.LOCATION_SOURCE_SETTINGS"};
        else acts = new String[]{"android.settings.APPLICATION_DETAILS_SETTINGS"};
        for (String act : acts) {
            try {
                Intent i = new Intent(act).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                if (act.endsWith("APPLICATION_DETAILS_SETTINGS") || act.endsWith("SCHEDULE_EXACT_ALARM") || act.endsWith("FULL_SCREEN_INTENT"))
                    i.setData(android.net.Uri.parse("package:" + a.getPackageName()));
                if (act.endsWith("APP_NOTIFICATION_SETTINGS")) i.putExtra("android.provider.extra.APP_PACKAGE", a.getPackageName());
                a.startActivity(i);
                return true;
            } catch (Throwable ignored) { }
        }
        return false;
    }

    /** «Автозапуск» у оболочек телефонов — экраны, которых нет в обычном Android: Xiaomi/Redmi/POCO (MIUI, HyperOS),
     *  Huawei/Honor («Запуск приложений»), Tecno/Infinix/itel (Phone Master), OPPO/realme/OnePlus (ColorOS), vivo.
     *  Без него оболочка снимает напоминания вместе с приложением при «очистке» и после перезагрузки. false — не открылось. */
    private boolean openAutostart() {
        // {пакет, экран, чьи телефоны}
        String X = ".*(xiaomi|redmi|poco).*", H = ".*(huawei|honor).*", T = ".*(tecno|infinix|itel).*", O = ".*(oppo|realme|oneplus).*", V = ".*(vivo|iqoo).*";
        String[][] screens = {
            {"com.miui.securitycenter", "com.miui.permcenter.autostart.AutoStartManagementActivity", X},
            {"com.huawei.systemmanager", "com.huawei.systemmanager.startupmgr.ui.StartupNormalAppListActivity", H},
            {"com.huawei.systemmanager", "com.huawei.systemmanager.optimize.process.ProtectActivity", H},
            {"com.hihonor.systemmanager", "com.hihonor.systemmanager.startupmgr.ui.StartupNormalAppListActivity", H},
            {"com.transsion.phonemaster", "com.cyin.himgr.autostart.AutoStartActivity", T},
            {"com.coloros.safecenter", "com.coloros.safecenter.permission.startup.StartupAppListActivity", O},
            {"com.coloros.safecenter", "com.coloros.safecenter.startupapp.StartupAppListActivity", O},
            {"com.oplus.safecenter", "com.oplus.safecenter.permission.startup.StartupAppListActivity", O},
            {"com.vivo.permissionmanager", "com.vivo.permissionmanager.activity.BgStartUpManagerActivity", V},
            {"com.iqoo.secure", "com.iqoo.secure.ui.phoneoptimize.BgStartUpManager", V},
        };
        String maker = Build.MANUFACTURER == null ? "" : Build.MANUFACTURER.toLowerCase(java.util.Locale.ROOT);
        for (String[] s : screens) {
            if (!maker.matches(s[2])) continue;
            try {
                a.startActivity(new Intent().setClassName(s[0], s[1]).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
                return true;
            } catch (Throwable ignored) { }
        }
        return false;
    }

    /** «Напоминания вовремя» (0.87, владелец 11.11: «приходят на час позже»): что мешает напоминаниям звонить в срок —
     *  {exact, fullscreen, notify, battery, sdk, maker, mode, late: [{due, late, kind, how}] за 14 дней (без текста)}.
     *  Интерфейс рисует по этому карточку с кнопками (app.js remHealthCard) и пишет строку в журнал отчёта. */
    @JavascriptInterface public String alarmHealth() {
        try {
            JSONObject o = new JSONObject()
                    .put("exact", Compat.canExact((android.app.AlarmManager) a.getSystemService(Context.ALARM_SERVICE)))
                    .put("fullscreen", Compat.canFullScreen(a)).put("notify", Compat.notifyOn(a)).put("battery", batteryOk())
                    .put("sdk", Build.VERSION.SDK_INT).put("maker", Build.MANUFACTURER == null ? "" : Build.MANUFACTURER.toLowerCase(java.util.Locale.ROOT))
                    .put("mode", a.getSharedPreferences("alarms", Context.MODE_PRIVATE).getString("mode", ""));
            org.json.JSONArray h = new org.json.JSONArray(Alarms.history(a)), late = new org.json.JSONArray();
            long since = System.currentTimeMillis() - 14 * 86400000L;
            for (int i = 0; i < h.length(); i++) {
                JSONObject e = h.optJSONObject(i);
                if (e == null || e.optLong("time") < since || e.optLong("late") < AlarmTime.LATE_MS) continue;
                late.put(new JSONObject().put("due", e.optLong("due")).put("late", e.optLong("late")).put("kind", e.optString("kind"))
                        .put("how", e.optString("how")).put("mode", e.optString("mode")).put("time", e.optLong("time")));
            }
            return o.put("late", late).toString();
        } catch (Exception e) { return "{}"; }
    }

    // ---------- руки в других приложениях (Hands.java — служба специальных возможностей) ----------

    /** "on" — служба подключена; "pending" — включена в настройках, Android её ещё подключает; "" — выключена. */
    /** "on" — руки работают; "pending" — включены в настройках, подключаются; "" — выключены; "none" — в этой сборке их нет
     *  (основной Dewiar.apk без службы специальных возможностей: такие приложения Android при установке не с магазина
     *  блокирует или пугает предупреждением; руки — в Dewiar-hands.apk, см. android/tools/build_apk.sh). */
    @JavascriptInterface public String handsState() {
        // 19.12 (человек: «с десяток раз ставил версию с руками — после обновлений „у тебя не установлена версия с руками“»):
        // сборку узнаём по метке в манифесте, а не по ответу Android о службе — сразу после обновления он отвечал «службы
        // нет» (№1501), выключенную службу тоже не отдаёт; три таких запуска — и телефон забывал руки, следующее обновление
        // ставило обычную сборку. Служба выключена — включаем свою же службу обратно (разрешение в «Спец. возможностях» — человеку)
        android.content.ComponentName cn = new android.content.ComponentName(a, Hands.class);
        android.content.pm.PackageManager pm = a.getPackageManager();
        boolean built = false;
        try {
            android.content.pm.ApplicationInfo ai = pm.getApplicationInfo(a.getPackageName(), android.content.pm.PackageManager.GET_META_DATA);
            built = ai.metaData != null && ai.metaData.get("pro.dewiar.hands") != null;
        } catch (Exception ignored) { }
        try {
            pm.getServiceInfo(cn, 0);
        } catch (Exception e) {
            if (!built) {
                try { pm.getServiceInfo(cn, 0x200 /* MATCH_DISABLED_COMPONENTS */); built = true; } catch (Exception e2) { return "none"; }
            }
            try {
                if (pm.getComponentEnabledSetting(cn) == android.content.pm.PackageManager.COMPONENT_ENABLED_STATE_DISABLED)
                    pm.setComponentEnabledSetting(cn, android.content.pm.PackageManager.COMPONENT_ENABLED_STATE_DEFAULT, android.content.pm.PackageManager.DONT_KILL_APP);
            } catch (Throwable ignored) { }
        }
        return Hands.on() ? "on" : Hands.enabledInSettings(a) ? "pending" : "";
    }

    @JavascriptInterface public String handsScreen() { return Hands.screen(); }

    @JavascriptInterface public String handsTap(int id, boolean longPress) { return Hands.tap(id, longPress); }

    @JavascriptInterface public String handsTapText(String text) { return Hands.tapText(text); }

    @JavascriptInterface public String handsType(int id, String text, boolean submit) { return Hands.type(id, text, submit); }

    @JavascriptInterface public String handsScroll(int id, String dir) { return Hands.scroll(id, dir); }

    @JavascriptInterface public String handsNav(String what) { return Hands.nav(what); }

    /** Вернуть Dewiar на экран (после работы в другом приложении). */
    @JavascriptInterface public void toFront() {
        try {
            a.startActivity(new Intent(a, MainActivity.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_REORDER_TO_FRONT));
        } catch (Throwable ignored) { }
    }

    /** Где телефон (радар «Рядом», Loc.java): ответ событием loc {lat, lon, acc, ts} или {error}. */
    @JavascriptInterface public void locate(int maxAgeSec) { Loc.once(a, Math.max(0, maxAgeSec) * 1000L, a); }

    /** Настройки местоположения системы — когда оно выключено. */
    @JavascriptInterface public boolean locSettings() {
        try { a.startActivity(new Intent(android.provider.Settings.ACTION_LOCATION_SOURCE_SETTINGS).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)); return true; }
        catch (Exception e) { return false; }
    }

    /** Спросить разрешение; ответ — событием perm {name, granted}. */
    @JavascriptInterface public void perm(final String perm) {
        a.runOnUiThread(new Runnable() { @Override public void run() { a.askPermission(perm); } });
    }

    /** Сообщение ассистента в шторку — от лица текущего персонажа (Faces): заголовок — его имя, текст — «title — text». */
    @JavascriptInterface public void notify(String title, String text) {
        try {
            PendingIntent p = PendingIntent.getActivity(a, 3, new Intent(a, MainActivity.class), PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT);
            Notification.Builder b = Compat.builder(a, Compat.CH_INFO);
            String name = Faces.dress(a, b, "");
            String body = name.isEmpty() ? text : title + (text == null || text.isEmpty() ? "" : " — " + text);
            Notification n = b.setContentTitle(name.isEmpty() ? title : name).setContentText(body)
                    .setStyle(new Notification.BigTextStyle().bigText(body))
                    .setAutoCancel(true).setContentIntent(p).build();
            ((NotificationManager) a.getSystemService(Context.NOTIFICATION_SERVICE)).notify((int) (System.currentTimeMillis() % 100000), n);   // свой номер — уведомления не заменяют друг друга
        } catch (Throwable ignored) { }
    }

    // ---------- сеть ----------

    /** Запрос в обход CORS; ответ — событиями http_chunk / http_done / http_error с этим id (см. Net.java). */
    @JavascriptInterface public void http(String id, String method, String url, String headers, String body, boolean stream, int timeoutMs) {
        Net.request(id, method, url, headers, body, stream, timeoutMs, a);
    }

    @JavascriptInterface public void abort(String id) { Net.abort(id); }

    /** Прокси для серверов Dewiar — на случай, если провайдер блокирует dewiar.pro (NetProxy.java). "" — принят,
     *  иначе текст ошибки для человека. */
    @JavascriptInterface public String setProxy(String spec, String hostsCsv) {
        try { NetProxy.set(spec, hostsCsv); return ""; } catch (Throwable e) { return String.valueOf(e.getMessage()); }
    }

    // ---------- слух и голос ----------

    // события слуха: stt_start, stt_level, stt_partial, stt_end, stt_result, stt_error (Speech.java); голоса: tts_* (Tts.java)
    @JavascriptInterface public boolean recognizer() { return Speech.systemAvailable(a); }

    @JavascriptInterface public void listen(int g) { a.speech.longPause = false; a.speech.listenSystem(g); }

    /** «Удерживайте и говорите»: то же распознавание, но пауза конца фразы — подольше. */
    @JavascriptInterface public void listenHold(int g) { a.speech.longPause = true; a.speech.listenSystem(g); }

    /** Пока держат кнопку — без «тринька» распознавателя на каждом перезапуске (Speech.quiet). */
    @JavascriptInterface public void sttQuiet(boolean on) { a.speech.quiet(on); }

    /** 1.0.94: расшифровать запись из «Поделиться» сервером распознавания (url — …/audio/transcriptions). */
    @JavascriptInterface public void transcribeShared(String id, String url, String key, String model) {
        android.net.Uri u = a.sharedAudio;
        if (u == null) { try { a.event("audio_error", new org.json.JSONObject().put("id", id).put("error", "запись не найдена — поделитесь ею ещё раз")); } catch (Exception ignored) { } return; }
        AudioFile.transcribe(a, u, url, key, model, id);
    }
    /* ---------- диктофон и записи (1.1.93, RecService, AudioFile, 21-rec.js) ---------- */
    /** -> "" (пошла запись), "perm" (нужен микрофон — спросите разрешение) или почему нельзя. */
    @JavascriptInterface public String recStart() { return RecService.start(a); }
    @JavascriptInterface public void recPause(boolean on) { RecService.act = a; RecService.send(a, on ? RecService.ACT_PAUSE : RecService.ACT_RESUME); }
    @JavascriptInterface public void recStop() { RecService.act = a; RecService.send(a, RecService.ACT_STOP); }
    @JavascriptInterface public void recCancel() { RecService.act = a; RecService.send(a, RecService.ACT_CANCEL); }
    @JavascriptInterface public String recStatus() { RecService.act = a; return RecService.status().toString(); }
    /** «Аудиофайл» в скрепке: выбор системы -> копия в files/rec -> событие audio_picked {id, path, name, size} / audio_error. */
    @JavascriptInterface public void pickAudio(final String id) { a.runOnUiThread(new Runnable() { @Override public void run() { a.pickAudio(id); } }); }
    /** Запись телефона (files/rec/…) -> расшифровка, как запись из «Поделиться» (события audio_progress / audio_text). */
    @JavascriptInterface public void transcribeFile(String id, String path, String url, String key, String model) {
        java.io.File f = recFile(path);
        if (f == null) { try { a.event("audio_error", new org.json.JSONObject().put("id", id).put("error", "запись не найдена")); } catch (Exception ignored) { } return; }
        AudioFile.transcribe(a, android.net.Uri.fromFile(f), url, key, model, id);
    }
    /** {size, sha} записи (sha — первые 32 знака sha256, как у «Облака Лиры») или {} — файла нет. */
    @JavascriptInterface public String fileInfo(String path) {
        java.io.File f = recFile(path);
        org.json.JSONObject o = new org.json.JSONObject();
        if (f == null) return o.toString();
        try (java.io.InputStream in = new java.io.FileInputStream(f)) {
            java.security.MessageDigest md = java.security.MessageDigest.getInstance("SHA-256");
            byte[] buf = new byte[1 << 16]; int n;
            while ((n = in.read(buf)) > 0) md.update(buf, 0, n);
            StringBuilder sb = new StringBuilder(); for (byte b : md.digest()) sb.append(String.format("%02x", b));
            o.put("size", f.length()).put("sha", sb.substring(0, 32));
        } catch (Exception ignored) { }
        return o.toString();
    }
    /** Кусок записи base64 (для «Облака Лиры» — по 2 МБ). */
    @JavascriptInterface public String fileChunk(String path, long off, int len) {
        java.io.File f = recFile(path);
        if (f == null || off < 0 || len <= 0 || len > 4 << 20) return "";
        try (java.io.RandomAccessFile r = new java.io.RandomAccessFile(f, "r")) {
            r.seek(off);
            byte[] b = new byte[(int) Math.min(len, Math.max(0, f.length() - off))];
            r.readFully(b);
            return android.util.Base64.encodeToString(b, android.util.Base64.NO_WRAP);
        } catch (Exception e) { return ""; }
    }
    /** Удалить запись телефона (после «Удалить» в карточке). */
    @JavascriptInterface public boolean recDelete(String path) { java.io.File f = recFile(path); return f != null && f.delete(); }
    /** Только файлы files/rec/ приложения — страница не читает и не удаляет чужое. */
    private java.io.File recFile(String path) {
        try {
            java.io.File d = RecService.dir(a).getCanonicalFile(), f = new java.io.File(String.valueOf(path)).getCanonicalFile();
            return f.getParentFile() != null && f.getParentFile().equals(d) && f.isFile() ? f : null;
        } catch (Exception e) { return null; }
    }
    @JavascriptInterface public void listenServer(int g, String url, String key, String model) { a.speech.holdRec = false; a.speech.listenServer(g, url, key, model); }

    /** «Удерживайте и говорите» через сервер: запись, пока держат, целиком — на распознавание (Speech.holdRec). */
    @JavascriptInterface public void listenServerHold(int g, String url, String key, String model) { a.speech.holdRec = true; a.speech.listenServer(g, url, key, model); }

    @JavascriptInterface public void stopListen() { a.speech.stop(); }

    /** Добавка к паузе конца фразы (0…900 мс) — app.js учит её под манеру речи человека. */
    /** Слушать микрофоном Bluetooth-наушников, когда они подключены (настройка «Микрофон наушников»). */
    @JavascriptInterface public void btMic(boolean on) { a.speech.btMic = on; if (!on) BtMic.offNow(a); }
    @JavascriptInterface public boolean btMicAvailable() { return BtMic.available(a); }
    /** №820 (17.11: «нет звука — ни радио, ни голоса Лиры» в Bluetooth-наушниках): в отчёт — громкость, режим звука и куда
     *  он идёт, чтобы видеть, не застрял ли голосовой канал гарнитуры. */
    @JavascriptInterface public String audioInfo() { return BtMic.info(a); }
    @JavascriptInterface public void pauseExtra(int ms) { a.speech.extraMs = Math.max(0, Math.min(900, ms)); }

    @JavascriptInterface public void cancelListen() { a.speech.cancel(); }

    @JavascriptInterface public void speak(String id, String text, float rate, float pitch, String voice, boolean add) {
        a.tts.speak(id, text, rate, pitch, voice, add);
    }

    /** Фраза на другом языке (en-US): голос телефона этого языка, если он есть; нет — обычный (Tts.speak). */
    @JavascriptInterface public void speakLang(String id, String text, float rate, float pitch, String voice, boolean add, String lang) {
        a.tts.speak(id, text, rate, pitch, voice, add, lang);
    }

    /** Второй язык распознавания: "en" — распознаватель сам узнаёт язык фразы (русский или английский), "" — только русский. */
    @JavascriptInterface public void sttLang2(String l) { a.speech.lang2 = l == null ? "" : l; }
    @JavascriptInterface public void sttLang1(String l) { a.speech.lang1 = "en".equals(l) ? "en" : "ru"; }

    @JavascriptInterface public void speakRemote(String id, String url, String key, String body) { a.tts.speakRemote(id, url, key, body); }
    /** То же, но с запасным голосом телефона внутри очереди (fb — {text, rate, pitch, voice}): без двух голосов разом. */
    @JavascriptInterface public void speakRemoteFb(String id, String url, String key, String body, String fb) { a.tts.speakRemote(id, url, key, body, fb); }

    @JavascriptInterface public void stopSpeak() { a.tts.stop(); }

    @JavascriptInterface public String voices() { return a.tts.voices(); }

    @JavascriptInterface public boolean ttsReady() { return a.tts.ready(); }
    @JavascriptInterface public boolean ttsReadyLang(String l) { return a.tts.ready(l); }

    // ---------- напоминания ----------

    /** Поставить или заменить (тот же id) напоминание; формат — в Alarms.put. -> сохранённое с id или "" при ошибке. */
    /** Облик персонажа для уведомлений (см. Faces): png — картинка base64, рисует faceFor в app.js. */
    @JavascriptInterface public void setFace(String pid, String name, String color, String png) {
        Faces.save(a, pid, name, color, png);
    }

    @JavascriptInterface public String alarmSet(String json) {
        try {
            JSONObject x = new JSONObject(json);
            if (!x.has("id")) x.put("id", "a" + System.currentTimeMillis());
            Alarms.put(a, x);
            return x.toString();
        } catch (Exception e) { return ""; }
    }

    @JavascriptInterface public boolean alarmCancel(String id) { return Alarms.remove(a, id); }

    @JavascriptInterface public String alarms() { return Alarms.list(a).toString(); }

    @JavascriptInterface public String alarmHistory() { return Alarms.history(a); }

    // значок «Записать» на рабочем столе (CaptureWidget): состояние, вкл/выкл, добавить на экран; home — свернуть приложение
    @JavascriptInterface public String widgetState() { return CaptureWidget.state(a).toString(); }

    @JavascriptInterface public void widgetSet(boolean on) { CaptureWidget.set(a, on); }

    @JavascriptInterface public boolean widgetPin() { return CaptureWidget.pin(a); }

    @JavascriptInterface public void home() { a.runOnUiThread(new Runnable() { @Override public void run() { a.moveTaskToBack(true); } }); }

    @JavascriptInterface public boolean exactAlarms() {
        return Compat.canExact((android.app.AlarmManager) a.getSystemService(Context.ALARM_SERVICE));
    }

    // ---------- телефон ----------

    /** Контакт по имени (Phone.contact) или "" — не нашли. Без разрешения — {"need": разрешение}: интерфейс спросит его. */
    @JavascriptInterface public String contact(String who) {
        if (!a.has(android.Manifest.permission.READ_CONTACTS)) return "{\"need\":\"android.permission.READ_CONTACTS\"}";
        JSONObject c = Phone.contact(a, who);
        return c == null ? "" : c.toString();
    }

    // ---------- календарь (Cal.java) ----------

    /** Встречи за период: {"from": мс, "to": мс} → {"events": [...]}; без разрешения — {"need": READ_CALENDAR}. */
    @JavascriptInterface public String calEvents(String json) {
        if (!a.has(android.Manifest.permission.READ_CALENDAR)) return "{\"need\":\"android.permission.READ_CALENDAR\"}";
        try {
            JSONObject q = new JSONObject(json);
            return new JSONObject().put("events", Cal.events(a.getContentResolver(), q.getLong("from"), q.getLong("to"))).toString();
        } catch (Throwable e) {
            return "{\"error\":" + JSONObject.quote(String.valueOf(e.getMessage())) + "}";
        }
    }

    /** Записать встречу (app.js уже спросил «записать?»): {title, begin, end, all_day, location} → {id, calendar} | {error} | {need}. */
    @JavascriptInterface public String calAdd(String json) {
        if (!a.has(android.Manifest.permission.WRITE_CALENDAR)) return "{\"need\":\"android.permission.WRITE_CALENDAR\"}";
        try {
            return Cal.add(a.getContentResolver(), new JSONObject(json)).toString();
        } catch (Throwable e) {
            return "{\"error\":" + JSONObject.quote(String.valueOf(e.getMessage())) + "}";
        }
    }

    /** Окно новой встречи в приложении «Календарь» — сохранит человек. */
    @JavascriptInterface public boolean calOpenInsert(String json) {
        try { return Cal.openInsert(a, new JSONObject(json)); } catch (Throwable e) { return false; }
    }

    // есть разрешение CALL_PHONE — звоним сразу, нет — открываем набор номера, нажать «вызов» человек может сам
    @JavascriptInterface public boolean call(String number) {
        return Phone.call(a, number, a.has(android.Manifest.permission.CALL_PHONE));
    }

    @JavascriptInterface public boolean sms(String number, String text) { return Phone.sms(a, number, text); }

    @JavascriptInterface public String openApp(String name) { return Phone.openApp(a, name); }

    @JavascriptInterface public String apps() { return Phone.apps(a).toString(); }

    @JavascriptInterface public boolean openUrl(String url) { return Phone.openUrl(a, url); }

    // радио: состояние приходит событием radio (Radio.java)
    @JavascriptInterface public void radioPlay(String url, String name) { a.radio.play(url, name); }

    @JavascriptInterface public void radioPause() { a.radio.pause(); }

    @JavascriptInterface public void radioResume() { a.radio.resume(); }

    @JavascriptInterface public void radioStop() { a.radio.stop(); }

    @JavascriptInterface public void radioDuck(boolean on) { a.radio.duck(on); }

    @JavascriptInterface public void radioVolume(float v) { a.radio.volume(v); }

    @JavascriptInterface public String radioState() { return a.radio.state(); }

    @JavascriptInterface public boolean torch(boolean on) { return Phone.torch(a, on); }

    @JavascriptInterface public int volume(String op, int value) { return Phone.volume(a, op, value); }
    /** Медиа-клавиша для плеера другого приложения (идея №170): next | prev | play | pause | toggle -> JSON {sent, active}. */
    @JavascriptInterface public String mediaKey(String act) { return Phone.mediaKey(a, act).toString(); }
    @JavascriptInterface public boolean musicActive() { return Phone.musicActive(a); }

    @JavascriptInterface public String battery() { return Phone.battery(a).toString(); }

    // files/saveFile — данные интерфейса (заметки, деньги…) файлами во внутренней памяти приложения. Имя проходит через
    // safe(): из JavaScript нельзя выйти из папки приложения («../»). Запись — во временный файл и переименование, чтобы
    // сбой посреди записи не оставил половину файла.
    @JavascriptInterface public String files(String name) {
        try {
            File f = new File(a.getFilesDir(), safe(name));
            return f.exists() ? Net.readAll(new FileInputStream(f)) : "";
        } catch (Exception e) { return ""; }
    }

    @JavascriptInterface public boolean saveFile(String name, String text) {
        try {
            File f = new File(a.getFilesDir(), safe(name));
            File tmp = new File(f.getPath() + ".tmp");
            java.io.FileOutputStream o = new java.io.FileOutputStream(tmp);
            o.write(text.getBytes("UTF-8"));
            o.close();
            return tmp.renameTo(f);
        } catch (Exception e) { return false; }
    }

    /** Сохранить сделанное ассистентом (страница, мини-программа) в «Загрузки/Dewiar» — его видно в «Файлах» телефона.
     *  Android 10+: через MediaStore без разрешений; старее — в папку приложения на карте памяти (Android/data/…/Download).
     *  -> путь для показа человеку или "" при ошибке. */
    /** Показать чужой HTML (сделанное моделью, файлы задач) в отдельном окне без моста — см. HtmlView. */
    @JavascriptInterface public boolean viewHtml(String title, String html) {
        try {
            java.io.File f = new java.io.File(a.getCacheDir(), "htmlview.html");
            try (java.io.FileOutputStream o = new java.io.FileOutputStream(f)) { o.write((html == null ? "" : html).getBytes("UTF-8")); }
            final android.content.Intent i = new android.content.Intent(a, HtmlView.class).putExtra("path", f.getAbsolutePath()).putExtra("title", title);
            a.runOnUiThread(new Runnable() { @Override public void run() { a.startActivityForResult(i, HtmlView.REQ); } });
            return true;
        } catch (Exception e) { return false; }
    }

    @JavascriptInterface public String saveDownload(String name, String mime, String text) {
        try {
            return saveBytes(name, mime, text.getBytes("UTF-8"));
        } catch (Exception e) { return ""; }
    }

    /** Снимок экрана приложения для жалобы разработчику (только своё окно — не другие приложения): JPEG в base64,
     *  уменьшенный до ~1080 точек по длинной стороне; не вышло — "". Android 8+ — PixelCopy: то, что правда на экране
     *  (отзыв 11.10: прежний снимок через View.draw не видел облик и слои с ускорением — жалоба приходила с пустым местом
     *  вместо облика и полосой сверху). Старше или не вышло — как раньше, рисованием окна в главном потоке. */
    @JavascriptInterface public String snapshot() {
        String px = pixelCopy();
        return px.isEmpty() ? drawSnapshot() : px;
    }

    private String pixelCopy() {
        if (Build.VERSION.SDK_INT < 26) return "";
        android.os.HandlerThread ht = new android.os.HandlerThread("snap");
        try {
            final android.view.Window win = a.getWindow();
            android.view.View v = win.getDecorView();
            int w = v.getWidth(), h = v.getHeight();
            if (w <= 0 || h <= 0) return "";
            final android.graphics.Bitmap full = android.graphics.Bitmap.createBitmap(w, h, android.graphics.Bitmap.Config.ARGB_8888);
            final int[] res = { -1 };
            final java.util.concurrent.CountDownLatch done = new java.util.concurrent.CountDownLatch(1);
            Class<?> pc = Class.forName("android.view.PixelCopy");
            Class<?> lis = Class.forName("android.view.PixelCopy$OnPixelCopyFinishedListener");
            Object l = java.lang.reflect.Proxy.newProxyInstance(lis.getClassLoader(), new Class<?>[] { lis }, new java.lang.reflect.InvocationHandler() {
                @Override public Object invoke(Object proxy, java.lang.reflect.Method m, Object[] args) {
                    if ("onPixelCopyFinished".equals(m.getName()) && args != null && args.length > 0) { res[0] = (Integer) args[0]; done.countDown(); }
                    return null;
                }
            });
            ht.start();
            pc.getMethod("request", android.view.Window.class, android.graphics.Bitmap.class, lis, android.os.Handler.class)
                    .invoke(null, win, full, l, new android.os.Handler(ht.getLooper()));
            if (!done.await(2, java.util.concurrent.TimeUnit.SECONDS) || res[0] != 0) { full.recycle(); return ""; }   // 0 — PixelCopy.SUCCESS
            return jpeg(full);
        } catch (Throwable e) {
            return "";
        } finally {
            ht.quitSafely();
        }
    }

    /** Картинка -> JPEG base64, не больше 1080 точек по длинной стороне; исходник освобождается. */
    private static String jpeg(android.graphics.Bitmap src) {
        float k = Math.min(1f, 1080f / Math.max(src.getWidth(), src.getHeight()));
        android.graphics.Bitmap bm = k < 1f ? android.graphics.Bitmap.createScaledBitmap(src, Math.max(1, (int) (src.getWidth() * k)), Math.max(1, (int) (src.getHeight() * k)), true) : src;
        java.io.ByteArrayOutputStream o = new java.io.ByteArrayOutputStream();
        bm.compress(android.graphics.Bitmap.CompressFormat.JPEG, 78, o);
        if (bm != src) bm.recycle();
        src.recycle();
        return android.util.Base64.encodeToString(o.toByteArray(), android.util.Base64.NO_WRAP);
    }

    private String drawSnapshot() {
        final String[] out = {""};
        final java.util.concurrent.CountDownLatch done = new java.util.concurrent.CountDownLatch(1);
        a.runOnUiThread(new Runnable() { @Override public void run() {
            try {
                android.view.View v = a.getWindow().getDecorView().getRootView();
                int w = v.getWidth(), h = v.getHeight();
                if (w > 0 && h > 0) {
                    float k = Math.min(1f, 1080f / Math.max(w, h));
                    android.graphics.Bitmap bm = android.graphics.Bitmap.createBitmap(Math.max(1, (int) (w * k)), Math.max(1, (int) (h * k)),
                            android.graphics.Bitmap.Config.RGB_565);
                    android.graphics.Canvas c = new android.graphics.Canvas(bm);
                    c.scale(k, k);
                    v.draw(c);
                    java.io.ByteArrayOutputStream o = new java.io.ByteArrayOutputStream();
                    bm.compress(android.graphics.Bitmap.CompressFormat.JPEG, 78, o);
                    bm.recycle();
                    out[0] = android.util.Base64.encodeToString(o.toByteArray(), android.util.Base64.NO_WRAP);
                }
            } catch (Throwable e) { out[0] = ""; }
            done.countDown();
        } });
        try { done.await(2, java.util.concurrent.TimeUnit.SECONDS); } catch (InterruptedException e) { }
        return out[0];
    }

    /** Двоичный файл (base64) — в «Загрузки/Dewiar»: файлы результатов задач (PDF, PPTX, картинки). -> путь или "". */
    @JavascriptInterface public String saveDownloadB64(String name, String mime, String b64) {
        try {
            return saveBytes(name, mime, android.util.Base64.decode(b64, android.util.Base64.DEFAULT));
        } catch (Exception e) { return ""; }
    }

    /** «Облако Лиры» (1.0.23): файл из облака — в «Загрузки/Dewiar» и сразу открыть приложением телефона (PDF — читалкой,
     *  Word — редактором). Открыть не вышло (нет приложения для этого вида, Android 9 и старше) — файл всё равно сохранён. */
    @JavascriptInterface public String saveOpenB64(String name, String mime, String b64) {
        String w = saveDownloadB64(name, mime, b64);
        if (w.isEmpty()) return "";
        try {
            if (Build.VERSION.SDK_INT >= 29 && lastSaved != null) {
                Intent i = new Intent(Intent.ACTION_VIEW);
                i.setDataAndType(lastSaved, mime);
                i.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION | Intent.FLAG_ACTIVITY_NEW_TASK);
                a.startActivity(Intent.createChooser(i, name).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
            } else openDownloads();
        } catch (Exception e) { /* нет приложения для такого файла — он в «Загрузках» */ }
        return w;
    }

    private android.net.Uri lastSaved;

    private String saveBytes(String name, String mime, byte[] b) {
        String n = name.replaceAll("[\\\\/:*?\"<>|\\x00-\\x1f]", "_");
        try {
            if (Build.VERSION.SDK_INT >= 29) {
                android.content.ContentValues v = new android.content.ContentValues();
                v.put("_display_name", n);
                v.put("mime_type", mime);
                v.put("relative_path", "Download/Dewiar");
                android.net.Uri u = a.getContentResolver().insert(android.net.Uri.parse("content://media/external/downloads"), v);
                if (u == null) return "";
                java.io.OutputStream o = a.getContentResolver().openOutputStream(u);
                o.write(b);
                o.close();
                lastSaved = u;
                return "Загрузки/Dewiar/" + n;
            }
            File d = new File(a.getExternalFilesDir(android.os.Environment.DIRECTORY_DOWNLOADS), "Dewiar");
            d.mkdirs();
            java.io.FileOutputStream o = new java.io.FileOutputStream(new File(d, n));
            o.write(b);
            o.close();
            return "Android/data/" + a.getPackageName() + "/files/Download/Dewiar/" + n;
        } catch (Exception e) { return ""; }
    }

    private static String safe(String n) { return n.replaceAll("[^\\w.-]", "_"); }

    @SuppressWarnings("unused") private static JSONArray none() { return new JSONArray(); }
}
