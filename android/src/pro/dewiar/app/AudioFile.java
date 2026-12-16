package pro.dewiar.app;

import android.content.Context;
import android.database.Cursor;
import android.media.MediaCodec;
import android.media.MediaExtractor;
import android.media.MediaFormat;
import android.net.Uri;
import android.provider.OpenableColumns;

import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.util.ArrayList;

/** 1.0.94 (человек 28.11: «записываю разговоры, потом расшифровываю — файлом записи с телефона в Dewiar не поделиться;
 *  с компьютера можно»). Запись разговора из «Поделиться» -> 16 кГц моно, куски до ~4,8 минуты (режем в самом тихом месте
 *  последних 15 с, чтобы не рвать слово), каждый — на сервер распознавания (тот же, что слушает голос). WAV, а не исходный
 *  mp3/m4a: сервер считает минуты по WAV точно, а по сжатому — на глаз (и брал бы лишнее). События странице:
 *  audio_progress {id, part, parts?}, audio_text {id, text, sec, name}, audio_error {id, error}. */
final class AudioFile {
    static final int RATE = 16000;
    static final int PART = 290 * RATE;                // ~4,8 мин на кусок (~9 МБ)
    static final int LOOK = 15 * RATE;                 // где искать тихое место для разреза
    static final int MAX_SEC = 6 * 3600;               // 1.1.93: диктофон пишет до 6 часов

    private AudioFile() { }

    /** Имя файла из «Поделиться» (для заметки) или "". */
    static String name(Context ctx, Uri u) {
        try (Cursor c = ctx.getContentResolver().query(u, new String[]{OpenableColumns.DISPLAY_NAME}, null, null, null)) {
            if (c != null && c.moveToFirst()) return String.valueOf(c.getString(0));
        } catch (Throwable ignored) { }
        String p = u.getLastPathSegment();
        return p == null ? "" : p;
    }

    static void transcribe(final MainActivity a, final Uri u, final String url, final String key, final String model, final String id) {
        new Thread(new Runnable() { @Override public void run() {
            try {
                final StringBuilder all = new StringBuilder();
                final int[] parts = {0};
                final long[] total = {0};
                decode(a, u, new Part() { @Override public void take(short[] pcm, int n) throws Exception {
                    parts[0]++;
                    final long from = total[0] / RATE;          // 1.1.93: метка начала куска — «[12:40] …» (выжимка, заметка)
                    total[0] += n;
                    a.event("audio_progress", new JSONObject().put("id", id).put("part", parts[0]).put("sec", total[0] / RATE));
                    JSONObject f = new JSONObject().put("model", model == null || model.isEmpty() ? "gigaam" : model).put("language", "ru");
                    String r = Net.postMultipart(url, key, wav(pcm, n), "part" + parts[0] + ".wav", "audio/wav", f);
                    String t = "";
                    try { t = new JSONObject(r).optString("text", ""); } catch (Exception e) { t = r; }
                    if (!t.trim().isEmpty()) all.append(all.length() > 0 ? "\n" : "").append("[").append(RecService.fmt(from)).append("] ").append(t.trim());
                } });
                a.event("audio_text", new JSONObject().put("id", id).put("text", all.toString()).put("sec", total[0] / RATE).put("name", name(a, u)));
            } catch (Throwable e) {
                try { a.event("audio_error", new JSONObject().put("id", id).put("error", String.valueOf(e.getMessage()))); } catch (Exception ignored) { }
            }
        } }, "audio-file").start();
    }

    interface Part { void take(short[] pcm, int n) throws Exception; }

    /** Звук любого формата, что умеет телефон (mp3, m4a/aac, amr, ogg/opus, wav) -> куски PCM 16 кГц моно. */
    static void decode(Context ctx, Uri u, Part sink) throws Exception {
        MediaExtractor ex = new MediaExtractor();
        ex.setDataSource(ctx, u, null);
        int tr = -1;
        MediaFormat f = null;
        for (int i = 0; i < ex.getTrackCount(); i++) {
            MediaFormat x = ex.getTrackFormat(i);
            String m = x.getString(MediaFormat.KEY_MIME);
            if (m != null && m.startsWith("audio/")) { tr = i; f = x; break; }
        }
        if (tr < 0) { ex.release(); throw new Exception("в файле нет звука"); }
        ex.selectTrack(tr);
        MediaCodec dec = MediaCodec.createDecoderByType(f.getString(MediaFormat.KEY_MIME));
        dec.configure(f, null, null, 0);
        dec.start();
        int src = f.containsKey(MediaFormat.KEY_SAMPLE_RATE) ? f.getInteger(MediaFormat.KEY_SAMPLE_RATE) : RATE;
        int ch = f.containsKey(MediaFormat.KEY_CHANNEL_COUNT) ? f.getInteger(MediaFormat.KEY_CHANNEL_COUNT) : 1;
        boolean flt = false;
        short[] buf = new short[PART + LOOK];
        int n = 0;
        long done = 0;
        double step = src / (double) RATE, t = 0;
        long k = 0;
        float prev = 0;
        boolean inEnd = false, outEnd = false;
        MediaCodec.BufferInfo bi = new MediaCodec.BufferInfo();
        try {
            while (!outEnd) {
                if (!inEnd) {
                    int ii = dec.dequeueInputBuffer(10000);
                    if (ii >= 0) {
                        ByteBuffer ib = dec.getInputBuffer(ii);
                        int sz = ex.readSampleData(ib, 0);
                        if (sz < 0) { dec.queueInputBuffer(ii, 0, 0, 0, MediaCodec.BUFFER_FLAG_END_OF_STREAM); inEnd = true; }
                        else { dec.queueInputBuffer(ii, 0, sz, ex.getSampleTime(), 0); ex.advance(); }
                    }
                }
                int oi = dec.dequeueOutputBuffer(bi, 10000);
                if (oi == MediaCodec.INFO_OUTPUT_FORMAT_CHANGED) {
                    MediaFormat of = dec.getOutputFormat();
                    if (of.containsKey(MediaFormat.KEY_SAMPLE_RATE)) { src = of.getInteger(MediaFormat.KEY_SAMPLE_RATE); step = src / (double) RATE; }
                    if (of.containsKey(MediaFormat.KEY_CHANNEL_COUNT)) ch = of.getInteger(MediaFormat.KEY_CHANNEL_COUNT);
                    if (of.containsKey("pcm-encoding")) flt = of.getInteger("pcm-encoding") == 4;   // KEY_PCM_ENCODING, ENCODING_PCM_FLOAT (API 24)
                } else if (oi >= 0) {
                    ByteBuffer ob = dec.getOutputBuffer(oi);
                    if (ob != null && bi.size > 0) {
                        ob.position(bi.offset);
                        ob.limit(bi.offset + bi.size);
                        ob.order(ByteOrder.LITTLE_ENDIAN);
                        int frames = bi.size / ((flt ? 4 : 2) * Math.max(1, ch));
                        for (int fr = 0; fr < frames; fr++) {
                            float s = 0;
                            for (int c = 0; c < ch; c++) s += flt ? ob.getFloat() * 32767f : ob.getShort();
                            s /= Math.max(1, ch);
                            while (t <= k) {                       // линейная передискретизация в 16 кГц
                                float v = prev + (s - prev) * (float) (t - (k - 1));
                                buf[n++] = (short) Math.max(-32768, Math.min(32767, Math.round(v)));
                                t += step;
                                if (n >= buf.length) {
                                    int cut = quiet(buf, PART, n);
                                    sink.take(buf, cut);
                                    done += cut;
                                    System.arraycopy(buf, cut, buf, 0, n - cut);
                                    n -= cut;
                                    if (done > (long) MAX_SEC * RATE) throw new Exception("запись длиннее шести часов — разделите её");
                                }
                            }
                            prev = s;
                            k++;
                        }
                    }
                    dec.releaseOutputBuffer(oi, false);
                    if ((bi.flags & MediaCodec.BUFFER_FLAG_END_OF_STREAM) != 0) outEnd = true;
                }
            }
            if (n > RATE / 2) sink.take(buf, n);
            else if (done == 0) throw new Exception("запись пустая или слишком короткая");
        } finally {
            try { dec.stop(); } catch (Throwable ignored) { }
            dec.release();
            ex.release();
        }
    }

    /** Самое тихое место (по 100 мс) между from-LOOK и from — там и режем кусок. */
    static int quiet(short[] b, int from, int n) {
        int best = Math.min(from, n), win = RATE / 10;
        long bestE = Long.MAX_VALUE;
        for (int p = Math.max(win, from - LOOK); p + win <= Math.min(n, from + win); p += win / 2) {
            long e = 0;
            for (int i = p; i < p + win; i++) e += Math.abs(b[i]);
            if (e < bestE) { bestE = e; best = p + win / 2; }
        }
        return Math.max(RATE, Math.min(best, n));
    }

    /** PCM 16 кГц моно -> WAV. */
    static byte[] wav(short[] pcm, int n) throws Exception {
        ByteArrayOutputStream o = new ByteArrayOutputStream(44 + n * 2);
        ByteBuffer h = ByteBuffer.allocate(44).order(ByteOrder.LITTLE_ENDIAN);
        h.put("RIFF".getBytes("US-ASCII")).putInt(36 + n * 2).put("WAVE".getBytes("US-ASCII")).put("fmt ".getBytes("US-ASCII"))
         .putInt(16).putShort((short) 1).putShort((short) 1).putInt(RATE).putInt(RATE * 2).putShort((short) 2).putShort((short) 16)
         .put("data".getBytes("US-ASCII")).putInt(n * 2);
        o.write(h.array());
        ByteBuffer d = ByteBuffer.allocate(n * 2).order(ByteOrder.LITTLE_ENDIAN);
        for (int i = 0; i < n; i++) d.putShort(pcm[i]);
        o.write(d.array());
        return o.toByteArray();
    }
}
