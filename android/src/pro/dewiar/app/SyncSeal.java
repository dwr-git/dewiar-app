package pro.dewiar.app;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

/** Открыть запись синхронизации, зашифрованную на устройстве (тот же формат, что ui/assets/closecrypto.js и
 *  core/closecrypto.py): blob = nonce(16) · шифротекст · тег(32); поток — HMAC-SHA256(kenc, nonce · номер блока),
 *  тег — HMAC-SHA256(kmac, nonce · шифротекст), kenc/kmac — HMAC ключа со словами «dewiar-enc» / «dewiar-mac».
 *  №1202 (30.11): нужен фоновой проверке напоминаний (RemWatch) — с шифрованием она их пропускала, и напоминание с
 *  компьютера доходило до телефона, только когда открывали приложение. Без Android: проверяется обычной Java. */
final class SyncSeal {
    private SyncSeal() { }

    static byte[] hmac(byte[] key, byte[] msg) throws Exception {
        Mac m = Mac.getInstance("HmacSHA256");
        m.init(new SecretKeySpec(key, "HmacSHA256"));
        return m.doFinal(msg);
    }

    /** Base64 как у closecrypto (b64e — «url-safe» без «=»; ключ в приложении — тоже так): своим кодом — java.util.Base64
     *  есть только с Android 8, а приложение ставится с 7. */
    static byte[] b64d(String s) {
        String t = String.valueOf(s == null ? "" : s).trim();
        int[] v = new int[t.length()];
        int n = 0;
        for (int i = 0; i < t.length(); i++) {
            char c = t.charAt(i);
            int x = c >= 'A' && c <= 'Z' ? c - 'A' : c >= 'a' && c <= 'z' ? c - 'a' + 26 : c >= '0' && c <= '9' ? c - '0' + 52
                    : c == '+' || c == '-' ? 62 : c == '/' || c == '_' ? 63 : -1;
            if (c == '=') break;
            if (x < 0) { if (Character.isWhitespace(c)) continue; throw new IllegalArgumentException("не base64"); }
            v[n++] = x;
        }
        byte[] out = new byte[n * 6 / 8];
        int o = 0, acc = 0, bits = 0;
        for (int i = 0; i < n; i++) {
            acc = (acc << 6) | v[i]; bits += 6;
            if (bits >= 8) { bits -= 8; if (o < out.length) out[o++] = (byte) (acc >> bits); acc &= (1 << bits) - 1; }
        }
        return out;
    }

    /** -> открытые байты; не тот ключ или испорчено — исключение. */
    static byte[] open(byte[] key, byte[] blob) throws Exception {
        if (key == null || key.length != 32 || blob == null || blob.length < 48) throw new IllegalArgumentException("повреждённые данные");
        int n = blob.length - 48;
        byte[] nonce = new byte[16], ct = new byte[n], tag = new byte[32];
        System.arraycopy(blob, 0, nonce, 0, 16);
        System.arraycopy(blob, 16, ct, 0, n);
        System.arraycopy(blob, 16 + n, tag, 0, 32);
        byte[] kenc = hmac(key, "dewiar-enc".getBytes(StandardCharsets.UTF_8)), kmac = hmac(key, "dewiar-mac".getBytes(StandardCharsets.UTF_8));
        byte[] nc = new byte[16 + n];
        System.arraycopy(nonce, 0, nc, 0, 16);
        System.arraycopy(ct, 0, nc, 16, n);
        if (!MessageDigest.isEqual(hmac(kmac, nc), tag)) throw new SecurityException("не сходится подпись — ключ не тот");
        byte[] out = new byte[n], m = new byte[20];
        System.arraycopy(nonce, 0, m, 0, 16);
        for (int i = 0, o = 0; o < n; i++, o += 32) {
            m[16] = (byte) (i >>> 24); m[17] = (byte) (i >>> 16); m[18] = (byte) (i >>> 8); m[19] = (byte) i;
            byte[] ks = hmac(kenc, m);
            for (int j = 0; j < 32 && o + j < n; j++) out[o + j] = (byte) (ct[o + j] ^ ks[j]);
        }
        return out;
    }
}
