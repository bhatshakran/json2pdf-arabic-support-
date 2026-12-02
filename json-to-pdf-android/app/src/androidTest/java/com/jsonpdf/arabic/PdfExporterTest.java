package com.jsonpdf.arabic;

import android.content.Context;
import android.graphics.Bitmap;
import android.graphics.Color;
import android.graphics.pdf.PdfRenderer;
import android.os.ParcelFileDescriptor;
import androidx.test.ext.junit.runners.AndroidJUnit4;
import androidx.test.platform.app.InstrumentationRegistry;
import org.json.JSONObject;
import org.junit.Test;
import org.junit.runner.RunWith;
import java.io.File;
import java.io.FileInputStream;
import java.nio.charset.StandardCharsets;
import java.util.UUID;
import static org.junit.Assert.*;

/** Run on a physical Android phone/emulator: ./gradlew connectedDebugAndroidTest. */
@RunWith(AndroidJUnit4.class)
public class PdfExporterTest {
    private final Context context = InstrumentationRegistry.getInstrumentation().getTargetContext();
    private static final String ARABIC = "{\"title\":\"\u0627\u0644\u0644\u064f\u063a\u064e\u0629 \u0627\u0644\u0639\u064e\u0631\u064e\u0628\u0650\u064a\u064e\u0651\u0629\",\"rows\":[{\"name\":\"\u0633\u0644\u0627\u0645\",\"amount\":90071992547409931234567},{\"name\":\"Order 123 - \u0645\u0631\u062d\u0628\u0627\",\"amount\":100.25}]}";

    private PdfOptions options(String layout) throws Exception {
        JSONObject settings = new JSONObject(); settings.put("layout", layout); settings.put("direction", "auto"); settings.put("title", "Arabic and English");
        return new PdfOptions(new JSONObject().put("settings", settings).put("file_name", "test.pdf"));
    }
    @Test public void generatesAndOpensEveryLayout() throws Exception {
        for (String layout : new String[]{"report", "outline", "table", "cards", "source", "ledger"}) {
            File file = new File(context.getCacheDir(), UUID.randomUUID() + ".pdf");
            try {
                int pages = PdfExporter.write(file, ARABIC, options(layout));
                assertTrue(layout, pages >= 1); assertTrue(file.length() > 100);
                byte[] prefix = new byte[4];
                try (FileInputStream in = new FileInputStream(file)) { assertEquals(4, in.read(prefix)); }
                assertEquals("%PDF", new String(prefix, StandardCharsets.US_ASCII));
                try (PdfRenderer renderer = new PdfRenderer(ParcelFileDescriptor.open(file, ParcelFileDescriptor.MODE_READ_ONLY)); PdfRenderer.Page page = renderer.openPage(0)) {
                    assertEquals(pages, renderer.getPageCount());
                    Bitmap bitmap = Bitmap.createBitmap(page.getWidth(), page.getHeight(), Bitmap.Config.ARGB_8888);
                    try {
                        bitmap.eraseColor(Color.WHITE); page.render(bitmap, null, null, PdfRenderer.Page.RENDER_MODE_FOR_DISPLAY);
                        int colored = 0;
                        for (int y = 0; y < bitmap.getHeight(); y += 4) for (int x = 0; x < bitmap.getWidth(); x += 4) if (bitmap.getPixel(x, y) != Color.WHITE) colored++;
                        assertTrue("Rendered page must not be blank: " + layout, colored > 10);
                    } finally { bitmap.recycle(); }
                }
            } finally { file.delete(); }
        }
    }
    @Test public void longArabicTextPaginates() throws Exception {
        StringBuilder text = new StringBuilder("{").append("\"text\":\"");
        for (int i = 0; i < 1200; i++) text.append("\u0645\u0631\u062d\u0628\u0627 \u0628\u0627\u0644\u0639\u0627\u0644\u0645 ");
        text.append("\"}");
        File file = new File(context.getCacheDir(), UUID.randomUUID() + ".pdf");
        try { assertTrue(PdfExporter.write(file, text.toString(), options("report")) > 1); }
        finally { file.delete(); }
    }
    @Test public void safeUnicodeFilename() {
        assertEquals("\u062a\u0642\u0631\u064a\u0631.pdf", PdfOptions.safeName("\u062a\u0642\u0631\u064a\u0631"));
        assertFalse(PdfOptions.safeName("../../name.pdf").contains("/"));
    }
}
