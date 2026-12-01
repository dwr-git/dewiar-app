package pro.dewiar.app;

import android.content.ContentProvider;
import android.content.ContentValues;
import android.content.Context;
import android.database.Cursor;
import android.net.Uri;
import android.os.ParcelFileDescriptor;
import java.io.File;
import java.io.FileNotFoundException;

/** «📎 → Сфотографировать» (владелец 01.12: «думал, как в мессенджерах, можно сразу сфотографировать»): приложение камеры
 *  пишет снимок сюда — cache/shot/photo.jpg, один файл, только по выданному разрешению (FLAG_GRANT_WRITE_URI_PERMISSION),
 *  наружу не открыт; интерфейс читает его как вложение. */
public class ShotProvider extends ContentProvider {
    static final Uri URI = Uri.parse("content://pro.dewiar.app.shot/photo.jpg");

    static File file(Context c) {
        File d = new File(c.getCacheDir(), "shot");
        d.mkdirs();
        return new File(d, "photo.jpg");
    }

    @Override public boolean onCreate() { return true; }

    @Override public ParcelFileDescriptor openFile(Uri uri, String mode) throws FileNotFoundException {
        if (!"/photo.jpg".equals(uri.getPath())) throw new FileNotFoundException(uri.toString());
        File f = file(getContext());
        boolean w = mode != null && mode.contains("w");
        return ParcelFileDescriptor.open(f, w ? ParcelFileDescriptor.MODE_READ_WRITE | ParcelFileDescriptor.MODE_CREATE | ParcelFileDescriptor.MODE_TRUNCATE
                                              : ParcelFileDescriptor.MODE_READ_ONLY);
    }

    @Override public String getType(Uri uri) { return "image/jpeg"; }
    @Override public Cursor query(Uri u, String[] p, String s, String[] a, String o) {
        android.database.MatrixCursor m = new android.database.MatrixCursor(new String[]{"_display_name", "_size"});
        File f = file(getContext());
        m.addRow(new Object[]{"Снимок.jpg", f.length()});
        return m;
    }
    @Override public Uri insert(Uri u, ContentValues v) { return null; }
    @Override public int delete(Uri u, String s, String[] a) { return 0; }
    @Override public int update(Uri u, ContentValues v, String s, String[] a) { return 0; }
}
