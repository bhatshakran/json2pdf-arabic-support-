package com.jsonpdf.arabic;

import org.json.JSONObject;
import android.graphics.Color;
import java.util.Arrays;

/** Android equivalent of the web app's export-settings contract. */
final class PdfOptions {
    final String title, subtitle, layout, direction, header, footer, watermark, name;
    final int width, height, font, margin, accent;
    final boolean pageNumbers, timestamp, zebra;

    PdfOptions(JSONObject payload) {
        JSONObject s = payload.optJSONObject("settings");
        if (s == null) s = new JSONObject();
        title = field(s, "title", "JSON Document", 160);
        subtitle = field(s, "subtitle", "", 240);
        layout = choice(s.optString("layout", "report"), Arrays.asList("report", "outline", "table", "cards", "source", "ledger"), "report");
        direction = choice(s.optString("direction", "auto"), Arrays.asList("auto", "rtl", "ltr"), "auto");
        header = field(s, "header_text", "", 140);
        footer = field(s, "footer_text", "", 180);
        watermark = field(s, "watermark", "", 80);
        name = safeName(payload.optString("file_name", "json-document.pdf"));
        int w = 595, h = 842;
        switch (s.optString("page_size", "A4")) {
            case "A5" -> { w = 420; h = 595; }
            case "Letter" -> { w = 612; h = 792; }
            case "Legal" -> { w = 612; h = 1008; }
        }
        boolean landscape = "landscape".equals(s.optString("orientation"));
        width = landscape ? h : w; height = landscape ? w : h;
        font = clamp(s.optInt("font_size", 11), 8, 18);
        margin = Math.round(clamp(s.optInt("margin_mm", 16), 8, 32) * 72f / 25.4f);
        String color = s.optString("accent_color", "#6757f5");
        accent = Color.parseColor(color.matches("#[0-9a-fA-F]{6}") ? color : "#6757f5");
        pageNumbers = s.optBoolean("include_page_numbers", true);
        timestamp = s.optBoolean("include_timestamp", true);
        zebra = s.optBoolean("zebra_rows", true);
    }
    private static String field(JSONObject s, String key, String fallback, int max) {
        String value = s.optString(key, fallback).trim();
        if (value.isEmpty()) value = fallback;
        return value.length() <= max ? value : value.substring(0, max);
    }
    private static String choice(String v, java.util.List<String> options, String fallback) { return options.contains(v) ? v : fallback; }
    private static int clamp(int v, int min, int max) { return Math.max(min, Math.min(max, v)); }
    static String safeName(String name) {
        String clean = name.replaceAll("[\\x00-\\x1f\\x7f<>:\"/\\\\|?*]", "-").trim().replaceAll("^[ .-]+|[ .-]+$", "");
        if (clean.toLowerCase(java.util.Locale.ROOT).endsWith(".pdf")) clean = clean.substring(0, clean.length() - 4);
        if (clean.trim().isEmpty()) clean = "json-document";
        // Limit UTF-8 length for Android/Linux filesystems, without splitting surrogate pairs.
        StringBuilder b = new StringBuilder();
        int bytes = 0;
        for (int offset = 0; offset < clean.length();) {
            int cp = clean.codePointAt(offset); String part = new String(Character.toChars(cp));
            int size = part.getBytes(java.nio.charset.StandardCharsets.UTF_8).length;
            if (bytes + size > 200) break;
            b.append(part); bytes += size; offset += Character.charCount(cp);
        }
        return b + ".pdf";
    }
}
