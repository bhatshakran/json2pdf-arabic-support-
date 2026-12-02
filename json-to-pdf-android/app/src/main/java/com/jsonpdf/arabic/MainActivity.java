package com.jsonpdf.arabic;

import android.app.Activity;
import android.content.ClipData;
import android.content.Intent;
import android.graphics.Bitmap;
import android.graphics.Color;
import android.graphics.pdf.PdfRenderer;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.ParcelFileDescriptor;
import android.provider.OpenableColumns;
import android.database.Cursor;
import android.view.View;
import android.view.WindowInsets;
import android.view.WindowManager;
import android.webkit.JavascriptInterface;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.FrameLayout;
import android.widget.Toast;

import androidx.core.content.FileProvider;
import androidx.webkit.WebViewAssetLoader;
import org.json.JSONObject;

import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.ByteBuffer;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.util.Collections;
import java.util.UUID;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public final class MainActivity extends Activity {
    private static final String HOST = "appassets.androidplatform.net";
    private static final String HOME = "https://" + HOST + "/assets/index.html";
    private static final int OPEN_JSON = 101, SAVE_PDF = 102;
    private static final int MAX_BYTES = 5_000_000;
    private WebView web;
    private FrameLayout root;
    private File exportRoot;
    private final ExecutorService worker = Executors.newSingleThreadExecutor();
    private volatile Export latest;
    private boolean busy;
    private boolean pickerOpen;
    private String pendingId;
    private File pendingFile;

    private static final class Export {
        final String token, payload, name;
        final File file;
        final int pages;
        Export(String token, String payload, String name, File file, int pages) {
            this.token = token; this.payload = payload; this.name = name; this.file = file; this.pages = pages;
        }
    }

    @Override public void onCreate(Bundle saved) {
        super.onCreate(saved);
        exportRoot = new File(getCacheDir(), "pdf_exports");
        exportRoot.mkdirs();
        // The Storage Access Framework may recreate the activity while the save picker is open.
        if (saved != null) {
            String path = saved.getString("pendingFile");
            if (path != null) {
                File f = new File(path);
                try { if (f.getCanonicalPath().startsWith(exportRoot.getCanonicalPath() + File.separator) && f.isFile()) pendingFile = f; }
                catch (IOException ignored) { }
            }
            pendingId = saved.getString("pendingId");
            pickerOpen = saved.getBoolean("pickerOpen");
        }
        worker.execute(this::cleanOldExports);
        configureWindow();
        web = new WebView(this);
        web.setBackgroundColor(Color.rgb(247, 247, 252));
        root.addView(web, new FrameLayout.LayoutParams(-1, -1));
        WebSettings settings = web.getSettings();
        settings.setJavaScriptEnabled(true);
        settings.setDomStorageEnabled(true);
        settings.setAllowFileAccess(false);
        settings.setAllowContentAccess(false);
        settings.setAllowFileAccessFromFileURLs(false);
        settings.setAllowUniversalAccessFromFileURLs(false);
        settings.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        settings.setJavaScriptCanOpenWindowsAutomatically(false);
        settings.setSupportMultipleWindows(false);
        settings.setMediaPlaybackRequiresUserGesture(true);
        settings.setTextZoom(100);
        settings.setDefaultTextEncodingName("UTF-8");
        settings.setBuiltInZoomControls(false);
        settings.setDisplayZoomControls(false);
        if (Build.VERSION.SDK_INT >= 26) settings.setSafeBrowsingEnabled(true);
        // Only bundled assets and generated preview images are served from this local HTTPS origin.
        final WebViewAssetLoader loader = new WebViewAssetLoader.Builder()
                .addPathHandler("/assets/", new WebViewAssetLoader.AssetsPathHandler(this)).build();
        web.setWebViewClient(new WebViewClient() {
            @Override public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
                Uri uri = request.getUrl();
                return !isLocal(uri) || !"/assets/index.html".equals(uri.getPath());
            }
            @Override public WebResourceResponse shouldInterceptRequest(WebView view, WebResourceRequest request) {
                Uri uri = request.getUrl();
                if (!isLocal(uri)) return errorResponse(403, "Forbidden");
                String path = uri.getPath();
                if (path != null && path.startsWith("/preview/")) return previewImage(uri);
                if (path != null && (path.equals("/assets/index.html") || path.equals("/assets/app.css") || path.equals("/assets/app.js") || path.equals("/assets/favicon.svg"))) {
                    WebResourceResponse response = loader.shouldInterceptRequest(uri);
                    if (response != null) return response;
                }
                return errorResponse(404, "Not Found");
            }
        });
        web.addJavascriptInterface(new Bridge(), "AndroidPdf");
        setContentView(root);
        web.loadUrl(HOME);
    }

    private static boolean isLocal(Uri uri) {
        return "https".equals(uri.getScheme()) && HOST.equals(uri.getHost()) && (uri.getPort() == -1 || uri.getPort() == 443);
    }
    private void configureWindow() {
        root = new FrameLayout(this);
        root.setBackgroundColor(Color.rgb(247, 247, 252));
        getWindow().setSoftInputMode(WindowManager.LayoutParams.SOFT_INPUT_ADJUST_RESIZE);
        if (Build.VERSION.SDK_INT >= 30) {
            getWindow().setDecorFitsSystemWindows(false);
            root.setOnApplyWindowInsetsListener((v, insets) -> {
                android.graphics.Insets sys = insets.getInsets(WindowInsets.Type.systemBars() | WindowInsets.Type.displayCutout());
                android.graphics.Insets ime = insets.getInsets(WindowInsets.Type.ime());
                v.setPadding(sys.left, sys.top, sys.right, Math.max(sys.bottom, ime.bottom));
                return WindowInsets.CONSUMED;
            });
        }
        setNativeTheme(false);
    }
    private void setNativeTheme(boolean dark) {
        int background = dark ? 0xff171622 : 0xfff7f7fc;
        root.setBackgroundColor(background);
        getWindow().setStatusBarColor(background);
        getWindow().setNavigationBarColor(background);
        if (Build.VERSION.SDK_INT >= 30 && getWindow().getInsetsController() != null) {
            int mask = android.view.WindowInsetsController.APPEARANCE_LIGHT_STATUS_BARS | android.view.WindowInsetsController.APPEARANCE_LIGHT_NAVIGATION_BARS;
            getWindow().getInsetsController().setSystemBarsAppearance(dark ? 0 : mask, mask);
        } else getWindow().getDecorView().setSystemUiVisibility(dark ? 0 : View.SYSTEM_UI_FLAG_LIGHT_STATUS_BAR | View.SYSTEM_UI_FLAG_LIGHT_NAVIGATION_BAR);
    }
    private void cleanOldExports() {
        File[] dirs = exportRoot.listFiles();
        if (dirs == null) return;
        long cutoff = System.currentTimeMillis() - 24L * 60 * 60 * 1000;
        for (File dir : dirs) if (dir.isDirectory() && dir.lastModified() < cutoff) {
            File[] files = dir.listFiles(); if (files != null) for (File f : files) if (f.isFile()) f.delete();
            dir.delete();
        }
    }
    private void callback(String function, String value) {
        runOnUiThread(() -> {
            if (!isFinishing() && !isDestroyed() && web != null) {
                // Fixed callback names and JSON-quoted data prevent script injection.
                web.evaluateJavascript("window." + function + " && window." + function + "(" + JSONObject.quote(value) + ")", null);
            }
        });
    }
    private void result(String id, String status, String message, Export export) {
        try {
            JSONObject j = new JSONObject(); j.put("id", id); j.put("status", status); j.put("message", message);
            if (export != null) { j.put("token", export.token); j.put("pages", export.pages); j.put("name", export.name); }
            callback("onNativePdfResult", j.toString());
        } catch (Exception ignored) { }
    }
    private void toast(String text) { runOnUiThread(() -> { if (!isDestroyed()) Toast.makeText(this, text, Toast.LENGTH_LONG).show(); }); }
    private static String message(Throwable error) { return error.getMessage() == null ? "Operation failed. Please try again." : error.getMessage(); }

    /** Only callable by our bundled WebView. All document IO is performed on the executor. */
    public final class Bridge {
        @JavascriptInterface public void openJson() { runOnUiThread(MainActivity.this::openJsonPicker); }
        @JavascriptInterface public void setDarkMode(boolean dark) { runOnUiThread(() -> setNativeTheme(dark)); }
        @JavascriptInterface public void generate(String id, String payload, boolean save) {
            runOnUiThread(() -> startGeneration(id, payload, save));
        }
        @JavascriptInterface public void share(String token) { runOnUiThread(() -> sharePdf(token)); }
    }
    private void openJsonPicker() {
        if (pickerOpen || busy) return;
        Intent intent = new Intent(Intent.ACTION_OPEN_DOCUMENT).setType("*/*").addCategory(Intent.CATEGORY_OPENABLE);
        // Providers may label JSON as text/plain or application/octet-stream, so validate after reading.
        try { pickerOpen = true; startActivityForResult(intent, OPEN_JSON); }
        catch (Exception e) { pickerOpen = false; toast("No file picker available."); }
    }
    private void startGeneration(String id, String payload, boolean save) {
        if (busy || pickerOpen) { result(id, "error", "Finish the current operation first.", null); return; }
        if (payload == null || payload.length() > 12_000_000) { result(id, "error", "Choose JSON smaller than 5 MB.", null); return; }
        busy = true;
        worker.execute(() -> {
            try {
                JSONObject request = new JSONObject(payload);
                String raw = request.getString("json_text");
                if (raw.getBytes(StandardCharsets.UTF_8).length > MAX_BYTES) throw new IllegalArgumentException("Choose JSON smaller than 5 MB.");
                Export current = latest;
                if (current == null || !current.payload.equals(payload) || !current.file.isFile()) {
                    PdfOptions options = new PdfOptions(request);
                    String token = UUID.randomUUID().toString();
                    File dir = new File(exportRoot, token);
                    if (!dir.mkdirs()) throw new IOException("Could not create a PDF cache directory.");
                    File file = new File(dir, options.name);
                    int pages;
                    try { pages = PdfExporter.write(file, raw, options); }
                    catch (Exception ex) { file.delete(); dir.delete(); throw ex; }
                    current = new Export(token, payload, options.name, file, pages);
                    latest = current;
                }
                final Export generated = current;
                runOnUiThread(() -> {
                    busy = false;
                    if (isDestroyed() || isFinishing()) return;
                    if (save) showSavePicker(id, generated); else result(id, "preview", "Preview generated.", generated);
                });
            } catch (Exception e) { runOnUiThread(() -> { busy = false; result(id, "error", message(e), null); }); }
        });
    }
    private void showSavePicker(String id, Export export) {
        pendingFile = export.file; pendingId = id; pickerOpen = true;
        Intent intent = new Intent(Intent.ACTION_CREATE_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE)
                .setType("application/pdf").putExtra(Intent.EXTRA_TITLE, export.name);
        try { startActivityForResult(intent, SAVE_PDF); }
        catch (Exception e) { pickerOpen = false; pendingFile = null; pendingId = null; result(id, "error", "No PDF save picker available.", null); }
    }
    private void sharePdf(String token) {
        Export export = latest;
        if (export == null || !export.token.equals(token) || !export.file.isFile()) { toast("Generate a fresh preview before sharing."); return; }
        try {
            Uri uri = FileProvider.getUriForFile(this, getPackageName() + ".files", export.file);
            Intent intent = new Intent(Intent.ACTION_SEND).setType("application/pdf").putExtra(Intent.EXTRA_STREAM, uri)
                    .addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
            intent.setClipData(ClipData.newUri(getContentResolver(), export.name, uri));
            startActivity(Intent.createChooser(intent, "Share PDF"));
        } catch (Exception e) { toast("Unable to share the PDF: " + message(e)); }
    }

    @Override protected void onActivityResult(int request, int code, Intent data) {
        super.onActivityResult(request, code, data);
        if (request != OPEN_JSON && request != SAVE_PDF) return;
        pickerOpen = false;
        Uri uri = data == null ? null : data.getData();
        if (request == OPEN_JSON) {
            if (code != RESULT_OK || uri == null) return;
            busy = true;
            worker.execute(() -> {
                try {
                    String name = displayName(uri);
                    try (InputStream in = getContentResolver().openInputStream(uri)) {
                        if (in == null) throw new IOException("Cannot open file.");
                        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
                        byte[] buf = new byte[8192]; int n;
                        while ((n = in.read(buf)) != -1) {
                            if (bytes.size() + n > MAX_BYTES) throw new IOException("Choose a JSON file smaller than 5 MB.");
                            bytes.write(buf, 0, n);
                        }
                        String text = StandardCharsets.UTF_8.newDecoder().onMalformedInput(CodingErrorAction.REPORT)
                                .onUnmappableCharacter(CodingErrorAction.REPORT).decode(ByteBuffer.wrap(bytes.toByteArray())).toString();
                        if (text.startsWith("\ufeff")) text = text.substring(1);
                        JSONObject payload = new JSONObject(); payload.put("text", text); payload.put("name", name);
                        callback("onNativeJson", payload.toString());
                    }
                } catch (Exception e) { toast("Import failed: " + message(e)); }
                finally { runOnUiThread(() -> busy = false); }
            });
        } else {
            final String id = pendingId;
            final File file = pendingFile;
            pendingId = null; pendingFile = null;
            if (code != RESULT_OK || uri == null) { result(id, "cancelled", "Export cancelled.", null); return; }
            if (file == null || !file.isFile()) { result(id, "error", "The cached PDF was lost. Generate it again.", null); return; }
            busy = true;
            worker.execute(() -> {
                try (InputStream in = new FileInputStream(file); OutputStream out = getContentResolver().openOutputStream(uri, "w")) {
                    if (out == null) throw new IOException("Cannot open the selected destination.");
                    byte[] buf = new byte[16384]; int n;
                    while ((n = in.read(buf)) != -1) out.write(buf, 0, n);
                    out.flush();
                } catch (Exception e) {
                    runOnUiThread(() -> busy = false);
                    result(id, "error", "Export failed: " + message(e), null);
                    toast("PDF could not be saved.");
                    return;
                }
                runOnUiThread(() -> busy = false);
                result(id, "saved", "PDF saved successfully.", latest);
                toast("PDF saved successfully.");
            });
        }
    }
    private String displayName(Uri uri) {
        try (Cursor cursor = getContentResolver().query(uri, new String[]{OpenableColumns.DISPLAY_NAME}, null, null, null)) {
            if (cursor != null && cursor.moveToFirst()) { String s = cursor.getString(0); if (s != null) return s; }
        } catch (Exception ignored) { }
        return "import.json";
    }
    private WebResourceResponse previewImage(Uri uri) {
        Export export = latest;
        java.util.List<String> segments = uri.getPathSegments();
        if (segments.size() != 3 || export == null || !segments.get(1).equals(export.token) || !segments.get(2).matches("[0-9]+\\.png")) return errorResponse(404, "Not Found");
        Bitmap bitmap = null;
        try {
            int number = Integer.parseInt(segments.get(2).replace(".png", ""));
            if (number < 0 || number >= export.pages) return errorResponse(404, "Not Found");
            try (PdfRenderer renderer = new PdfRenderer(ParcelFileDescriptor.open(export.file, ParcelFileDescriptor.MODE_READ_ONLY)); PdfRenderer.Page page = renderer.openPage(number)) {
                float scale = Math.min(1400f / page.getWidth(), 1900f / page.getHeight());
                bitmap = Bitmap.createBitmap(Math.max(1, Math.round(page.getWidth() * scale)), Math.max(1, Math.round(page.getHeight() * scale)), Bitmap.Config.ARGB_8888);
                bitmap.eraseColor(Color.WHITE);
                page.render(bitmap, null, null, PdfRenderer.Page.RENDER_MODE_FOR_DISPLAY);
                ByteArrayOutputStream bytes = new ByteArrayOutputStream(); bitmap.compress(Bitmap.CompressFormat.PNG, 100, bytes);
                return new WebResourceResponse("image/png", null, 200, "OK", Collections.singletonMap("Cache-Control", "no-store"), new ByteArrayInputStream(bytes.toByteArray()));
            }
        } catch (Exception ex) { return errorResponse(500, "Preview Failed"); }
        finally { if (bitmap != null) bitmap.recycle(); }
    }
    private static WebResourceResponse errorResponse(int code, String reason) {
        return new WebResourceResponse("text/plain", "UTF-8", code, reason, Collections.emptyMap(), new ByteArrayInputStream(reason.getBytes(StandardCharsets.UTF_8)));
    }
    @Override protected void onSaveInstanceState(Bundle out) {
        super.onSaveInstanceState(out);
        out.putString("pendingFile", pendingFile == null ? null : pendingFile.getAbsolutePath());
        out.putString("pendingId", pendingId); out.putBoolean("pickerOpen", pickerOpen);
    }
    @Override public void onBackPressed() {
        if (web != null) web.evaluateJavascript("window.handleAndroidBack ? window.handleAndroidBack() : false", value -> {
            if (!"true".equals(value)) super.onBackPressed();
        }); else super.onBackPressed();
    }
    @Override protected void onDestroy() {
        if (web != null) { web.removeJavascriptInterface("AndroidPdf"); root.removeView(web); web.destroy(); web = null; }
        worker.shutdown(); super.onDestroy();
    }
}
