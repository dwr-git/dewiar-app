package pro.dewiar.app;

import android.app.Notification;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.app.Service;
import android.content.Context;
import android.content.Intent;
import android.media.MediaRecorder;
import android.os.Build;
import android.os.Handler;
import android.os.IBinder;
import android.os.Looper;
import android.os.StatFs;
import java.io.File;
import java.lang.reflect.Constructor;
import java.text.SimpleDateFormat;
import java.util.Date;
import java.util.Locale;
import org.json.JSONObject;

/** Диктофон (1.1.93, владелец 16.12: «режим „диктофон“: записать аудио любой длины, хоть час, хоть три… и потом одним
 *  нажатием — расшифровка и выжимка»). Служба переднего плана с микрофоном: пишет и с погасшим экраном, и когда приложение
 *  свёрнуто; в шторке — «Идёт запись · 12:34» с «Пауза» и «Стоп». MediaRecorder: AAC в потоке ADTS (.aac), 16 кГц моно,
 *  32 кбит/с (~14 МБ в час; оборвись запись на третьем часу — записанное читается). Файлы — files/rec/ приложения; дальше их
 *  забирает интерфейс (21-rec.js): расшифровка (AudioFile), «Облако Лиры» (Bridge.fileChunk), выжимка.
 *  События в интерфейс (MainActivity.event): rec {state: rec|pause|idle, sec, level, done?, why?} ~10 раз в секунду.
 *  Сама останавливается: 6 часов, на телефоне меньше 150 МБ. */
public class RecService extends Service {
    static final int NOTE = 7310;
    static final String CH = "rec", ACT_START = "pro.dewiar.REC_START", ACT_PAUSE = "pro.dewiar.REC_PAUSE",
            ACT_RESUME = "pro.dewiar.REC_RESUME", ACT_STOP = "pro.dewiar.REC_STOP", ACT_CANCEL = "pro.dewiar.REC_CANCEL";
    static final long MAX_MS = 6L * 3600 * 1000, DISK_MIN = 150L * 1024 * 1024;

    static volatile MainActivity act;              // куда слать события (интерфейс открыт)
    static volatile MediaRecorder mr;
    static volatile File file;
    static volatile boolean paused;
    static volatile long t0, pausedMs, pauseAt;
    static volatile String lastErr = "";
    static volatile JSONObject lastDone;           // последняя сохранённая запись: интерфейс пересоздан — заберёт её из status()
    private Handler h;
    private int tick;

    static File dir(Context c) { File d = new File(c.getFilesDir(), "rec"); d.mkdirs(); return d; }

    static boolean active() { return mr != null; }

    static long elapsed() {
        if (!active()) return 0;
        long now = System.currentTimeMillis();
        return Math.max(0, (paused ? pauseAt : now) - t0 - pausedMs);
    }

    static JSONObject status() {
        JSONObject o = new JSONObject();
        try {
            o.put("active", active()).put("paused", paused).put("sec", elapsed() / 1000.0).put("name", file != null ? file.getName() : "");
            if (!active() && lastDone != null) o.put("done", lastDone);
        }
        catch (Exception ignored) { }
        return o;
    }

    /** Начать (из интерфейса). -> "" или почему нельзя. */
    static String start(MainActivity a) {
        act = a;
        if (active()) return "";
        if (!a.has("android.permission.RECORD_AUDIO")) return "perm";
        try {
            StatFs fs = new StatFs(a.getFilesDir().getPath());
            if (fs.getAvailableBytes() < DISK_MIN) return "на телефоне меньше 150 МБ свободного места — освободите, и запись начнётся";
        } catch (Throwable ignored) { }
        lastErr = "";
        send(a, ACT_START);
        return "";
    }

    static void send(Context c, String action) {
        Intent i = new Intent(c, RecService.class).setAction(action);
        try {
            try { c.startService(i); return; } catch (IllegalStateException bg) { /* фон — ниже */ }
            if (Build.VERSION.SDK_INT >= 26 && ACT_START.equals(action)) Context.class.getMethod("startForegroundService", Intent.class).invoke(c, i);
        } catch (Throwable ignored) { }
    }

    @Override public IBinder onBind(Intent i) { return null; }

    @Override public int onStartCommand(Intent intent, int flags, int startId) {
        String a = intent != null ? intent.getAction() : null;
        if (ACT_START.equals(a)) begin();
        else if (ACT_PAUSE.equals(a)) pause(true);
        else if (ACT_RESUME.equals(a)) pause(false);
        else if (ACT_STOP.equals(a)) finish("", false);
        else if (ACT_CANCEL.equals(a)) finish("", true);
        else if (!active()) stopSelf();
        return START_NOT_STICKY;
    }

    private void begin() {
        if (active()) return;
        channel(this);
        try { startForeground(NOTE, note("0:00")); } catch (Throwable e) { lastErr = "Android не дал начать запись: " + e.getMessage(); emitIdle(null, lastErr); stopSelf(); return; }
        String stem = "Запись " + new SimpleDateFormat("dd.MM HH-mm", Locale.US).format(new Date());
        File f = new File(dir(this), stem + ".aac");
        for (int n = 2; f.exists(); n++) f = new File(dir(this), stem + " (" + n + ").aac");
        MediaRecorder r = new MediaRecorder();
        try {
            r.setAudioSource(MediaRecorder.AudioSource.MIC);
            r.setOutputFormat(6 /* AAC_ADTS */);
            r.setAudioEncoder(MediaRecorder.AudioEncoder.AAC);
            r.setAudioChannels(1);
            r.setAudioSamplingRate(16000);
            r.setAudioEncodingBitRate(32000);
            r.setOutputFile(f.getPath());
            r.prepare();
            r.start();
        } catch (Throwable e) {
            try { r.release(); } catch (Throwable ignored) { }
            f.delete();
            lastErr = "микрофон занят другой программой или недоступен";
            emitIdle(null, lastErr);
            stopForeground(true); stopSelf();
            return;
        }
        file = f; mr = r; paused = false; t0 = System.currentTimeMillis(); pausedMs = 0; pauseAt = 0;
        h = new Handler(Looper.getMainLooper());
        h.post(ticker);
    }

    private final Runnable ticker = new Runnable() { @Override public void run() {
        if (!active()) return;
        float lvl = 0f;
        try { if (!paused) lvl = Math.min(1f, (float) Math.sqrt(mr.getMaxAmplitude() / 32767.0) * 1.15f); } catch (Throwable ignored) { }
        emit(paused ? "pause" : "rec", lvl);
        if (++tick % 10 == 0) {
            long s = elapsed() / 1000;
            try { ((NotificationManager) getSystemService(NOTIFICATION_SERVICE)).notify(NOTE, note(fmt(s))); } catch (Throwable ignored) { }
            if (elapsed() >= MAX_MS) { finish("запись длится 6 часов — остановила и сохранила", false); return; }
            try { if (new StatFs(getFilesDir().getPath()).getAvailableBytes() < DISK_MIN / 3) { finish("на телефоне заканчивается место — остановила и сохранила", false); return; } }
            catch (Throwable ignored) { }
        }
        h.postDelayed(this, 100);
    } };

    private void pause(boolean on) {
        if (!active() || paused == on) return;
        try {
            MediaRecorder.class.getMethod(on ? "pause" : "resume").invoke(mr);           // Android 7+ (minSdk 24)
            long now = System.currentTimeMillis();
            if (on) pauseAt = now; else pausedMs += now - pauseAt;
            paused = on;
        } catch (Throwable ignored) { }
        try { ((NotificationManager) getSystemService(NOTIFICATION_SERVICE)).notify(NOTE, note(fmt(elapsed() / 1000))); } catch (Throwable ignored) { }
        emit(paused ? "pause" : "rec", 0f);
    }

    private void finish(String why, boolean drop) {
        MediaRecorder r = mr; File f = file; long ms = elapsed();
        mr = null; paused = false;
        if (h != null) h.removeCallbacks(ticker);
        if (r != null) {
            try { r.stop(); } catch (Throwable e) { /* слишком коротко — файла нет */ }
            try { r.release(); } catch (Throwable ignored) { }
        }
        stopForeground(true);
        stopSelf();
        if (f == null) return;
        if (drop || ms < 1000 || !f.exists() || f.length() < 200) {
            f.delete();
            emitIdle(null, drop ? "запись удалена" : "запись короче секунды — не сохранена");
            return;
        }
        try {
            JSONObject d = new JSONObject().put("path", f.getPath()).put("name", f.getName()).put("sec", ms / 1000.0).put("size", f.length());
            lastDone = d;
            emitIdle(d, why);
        } catch (Exception ignored) { }
    }

    /** Живой интерфейс: Android мог пересоздать экран за время записи — шлём в новый, а не в закрытый. */
    private static MainActivity ui() { MainActivity a = MainActivity.live.get(); return a != null ? a : act; }

    private void emit(String state, float level) {
        MainActivity a = ui(); if (a == null) return;
        try { a.event("rec", new JSONObject().put("state", state).put("sec", elapsed() / 1000.0).put("level", level)); } catch (Exception ignored) { }
    }

    private static void emitIdle(JSONObject done, String why) {
        MainActivity a = ui(); if (a == null) return;
        try { JSONObject o = new JSONObject().put("state", "idle").put("why", why == null ? "" : why); if (done != null) o.put("done", done); a.event("rec", o); }
        catch (Exception ignored) { }
    }

    static String fmt(long s) { long hh = s / 3600, m = s % 3600 / 60, x = s % 60;
        return (hh > 0 ? hh + ":" + (m < 10 ? "0" : "") : "") + m + ":" + (x < 10 ? "0" : "") + x; }

    private Notification note(String t) {
        Notification.Builder b = Compat.builder(this, CH);
        PendingIntent open = PendingIntent.getActivity(this, 31, new Intent(this, MainActivity.class).setAction("pro.dewiar.REC"),
                PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT);
        PendingIntent pz = PendingIntent.getService(this, 32, new Intent(this, RecService.class).setAction(paused ? ACT_RESUME : ACT_PAUSE),
                PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT);
        PendingIntent st = PendingIntent.getService(this, 33, new Intent(this, RecService.class).setAction(ACT_STOP),
                PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT);
        b.setSmallIcon(R.drawable.ic_stat).setContentTitle(paused ? "Запись на паузе · " + t : "Идёт запись · " + t)
                .setContentText("Dewiar записывает — нажмите, чтобы открыть").setOngoing(true).setOnlyAlertOnce(true).setContentIntent(open)
                .addAction(0, paused ? "Продолжить" : "Пауза", pz).addAction(0, "Стоп", st);
        return b.build();
    }

    static void channel(Context c) {
        if (Build.VERSION.SDK_INT < 26) return;
        try {
            NotificationManager nm = (NotificationManager) c.getSystemService(Context.NOTIFICATION_SERVICE);
            Class<?> chc = Class.forName("android.app.NotificationChannel");
            Constructor<?> k = chc.getConstructor(String.class, CharSequence.class, int.class);
            Object ch = k.newInstance(CH, "Диктофон", 2 /* IMPORTANCE_LOW: без звука */);
            chc.getMethod("setShowBadge", boolean.class).invoke(ch, false);
            NotificationManager.class.getMethod("createNotificationChannel", chc).invoke(nm, ch);
        } catch (Throwable ignored) { }
    }
}
