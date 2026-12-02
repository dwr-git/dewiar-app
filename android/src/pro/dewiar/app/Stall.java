package pro.dewiar.app;

import android.content.Context;
import android.os.Handler;
import android.os.Looper;
import android.os.SystemClock;
import android.webkit.ValueCallback;

import org.json.JSONObject;

/** Сторож «зависаний» (№1258, 02.12, OnePlus: «программа постоянно зависает… при нажатии „Обновить“ и при переходе между
 *  вкладками, приходится закрывать вручную»). В отчёте не было ни строчки: пока интерфейс стоит, он и в журнал не пишет.
 *  Теперь, пока окно на экране, отдельный поток раз в 2 с проверяет, отвечают ли главный поток Android и страница
 *  (WebView). Не отвечают дольше 3 с — запись в настройки «stall_last»: что стояло, с какого времени, сколько, и
 *  кончилось ли (или окно закрыли, пока стояло). Страница при следующем запуске пишет это в журнал вместе со своим
 *  последним действием — в следующем отчёте видно, что именно держит интерфейс. */
final class Stall {
    private static final long STEP = 2000, LIMIT = 3000;
    private static volatile Thread job;
    private static volatile long mainAt, pageAt, pageAsk;

    private Stall() { }

    static void start(final MainActivity a) {
        stop();
        final Handler h = new Handler(Looper.getMainLooper());
        final long t0 = SystemClock.uptimeMillis();
        mainAt = t0; pageAt = t0; pageAsk = 0;
        final Thread t = new Thread(new Runnable() { @Override public void run() {
            String kind = null; long since = 0, wall = 0;
            while (job == Thread.currentThread()) {
                final long now = SystemClock.uptimeMillis();
                h.post(new Runnable() { @Override public void run() {
                    mainAt = SystemClock.uptimeMillis();
                    if (pageAsk == 0 && a.web != null) {            // один вопрос странице за раз — пока ждём, новый не шлём
                        pageAsk = mainAt;
                        try {
                            a.web.evaluateJavascript("0", new ValueCallback<String>() {
                                @Override public void onReceiveValue(String v) { pageAt = SystemClock.uptimeMillis(); pageAsk = 0; }
                            });
                        } catch (Throwable e) { pageAsk = 0; }
                    }
                } });
                String k = now - mainAt > LIMIT ? "main" : pageAsk > 0 && now - pageAsk > LIMIT ? "page" : null;
                if (k != null && kind == null) { kind = k; since = k.equals("main") ? mainAt : pageAsk; wall = System.currentTimeMillis() - (now - since); }
                if (kind != null) save(a, kind, wall, now - since, k != null);
                if (k == null) kind = null;
                try { Thread.sleep(STEP); } catch (InterruptedException e) { return; }
            }
        } }, "dewiar-stall");
        t.setDaemon(true);
        job = t;
        t.start();
    }

    static void stop() { Thread t = job; job = null; if (t != null) t.interrupt(); }

    private static void save(Context c, String kind, long wall, long dur, boolean still) {
        try {
            String v = new JSONObject().put("kind", kind).put("at", wall).put("ms", dur).put("still", still).toString();
            c.getSharedPreferences("dewiar", Context.MODE_PRIVATE).edit().putString("stall_last", v).apply();
        } catch (Exception ignored) { }
    }
}
