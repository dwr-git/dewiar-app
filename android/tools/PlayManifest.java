import com.android.aapt.Resources;
import java.nio.file.*;

/** Атрибуты Android 13–16, которых нет в framework-res сборки (Android 11), — в манифест AAB (он в protobuf, а не в двоичном
 *  XML, поэтому fgs_type.py здесь не подходит). enableOnBackInvokedCallback=false: для целевого Android 16 система иначе не
 *  зовёт onBackPressed, и «Назад» закрывала бы приложение вместо панели. Запуск — build_aab.sh, классы — из bundletool. */
public class PlayManifest {
    public static void main(String[] a) throws Exception {
        Path f = Paths.get(a[0]);
        Resources.XmlNode.Builder root = Resources.XmlNode.parseFrom(Files.readAllBytes(f)).toBuilder();
        int n = 0;
        for (Resources.XmlNode.Builder c : root.getElementBuilder().getChildBuilderList()) {
            if (!c.hasElement() || !c.getElement().getName().equals("application")) continue;
            c.getElementBuilder().addAttribute(Resources.XmlAttribute.newBuilder()
                .setNamespaceUri("http://schemas.android.com/apk/res/android").setName("enableOnBackInvokedCallback").setValue("false")
                .setResourceId(0x0101066c)
                .setCompiledItem(Resources.Item.newBuilder().setPrim(Resources.Primitive.newBuilder().setBooleanValue(false))));
            n++;
        }
        if (n != 1) { System.err.println("в манифесте не нашлось <application>"); System.exit(1); }
        Files.write(f, root.build().toByteArray());
    }
}
