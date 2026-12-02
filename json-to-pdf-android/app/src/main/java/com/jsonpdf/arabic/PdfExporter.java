package com.jsonpdf.arabic;

import android.graphics.Canvas;
import android.graphics.Color;
import android.graphics.Paint;
import android.graphics.Typeface;
import android.graphics.pdf.PdfDocument;
import android.text.Layout;
import android.text.StaticLayout;
import android.text.TextDirectionHeuristic;
import android.text.TextDirectionHeuristics;
import android.text.TextPaint;

import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.text.SimpleDateFormat;
import java.util.ArrayList;
import java.util.Date;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;

/** On-device, vector/text PDF rendering. StaticLayout shapes Arabic and runs the bidi algorithm. */
final class PdfExporter implements AutoCloseable {
    private static final int INK = 0xff252337, MUTED = 0xff666578, RULE = 0xffdfdeea, SOFT = 0xfff6f5fa;
    private static final int MAX_PAGES = 300;
    private final PdfOptions opt;
    private final PdfDocument pdf;
    private final Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final boolean rtl;
    private final int left, width, bottom, top;
    private final StaticLayout header, footer;
    private PdfDocument.Page page;
    private Canvas canvas;
    private int pageNo = 0;
    private float y;
    private boolean closed;

    private PdfExporter(PdfOptions opt, Object root) {
        this.opt = opt;
        int[] counts = new int[2];
        countScripts(root, counts);
        int arabic = counts[0], latin = counts[1];
        rtl = "rtl".equals(opt.direction) || ("auto".equals(opt.direction) && arabic >= Math.max(8, latin * .35));
        left = opt.margin; width = opt.width - 2 * left;
        header = opt.header.isEmpty() ? null : text(opt.header, width, 9, MUTED, false, false);
        footer = opt.footer.isEmpty() ? null : text(opt.footer, width, 9, MUTED, false, false);
        top = opt.margin + 9 + (header == null ? 0 : header.getHeight() + 9);
        bottom = opt.height - opt.margin - (footer == null ? 0 : footer.getHeight() + 6) - (opt.pageNumbers ? 18 : 0);
        if (bottom - top < 64) throw new IllegalArgumentException("Reduce margins or header/footer text for this paper size.");
        pdf = new PdfDocument();
    }

    static int write(File file, String json, PdfOptions opt) throws IOException {
        Object root = JsonData.parse(json);
        try (PdfExporter renderer = new PdfExporter(opt, root)) {
            renderer.newPage();
            renderer.block(opt.title, 0, opt.font + 12, INK, true, 8, false, null);
            if (!opt.subtitle.isEmpty()) renderer.block(opt.subtitle, 0, opt.font + 1, MUTED, false, 8, false, null);
            if (opt.timestamp) renderer.block("Generated " + new SimpleDateFormat("yyyy-MM-dd HH:mm", Locale.ROOT).format(new Date()), 0, 9, MUTED, false, 12, false, null);
            renderer.rule();
            switch (opt.layout) {
                case "source" -> renderer.block(json, 0, opt.font, INK, false, 0, true, null);
                case "outline" -> renderer.outline(root, "$", 0);
                case "cards" -> renderer.cards(root);
                case "ledger" -> renderer.ledger(root, "$", 0, new int[]{0});
                case "table" -> {
                    if (root instanceof List<?> list && renderer.canTable(list)) renderer.table(list);
                    else if (root instanceof Map<?,?> map && renderer.scalarMap(map)) renderer.keyValue(map, 0, true);
                    else renderer.report(root, null, 0, true);
                }
                default -> renderer.report(root, null, 0, false);
            }
            renderer.finishPage();
            try (FileOutputStream stream = new FileOutputStream(file)) { renderer.pdf.writeTo(stream); }
            return renderer.pageNo;
        } catch (RuntimeException | IOException ex) {
            if (file.exists()) file.delete();
            throw ex;
        }
    }

    private static void countScripts(Object value, int[] counts) {
        if (value instanceof Map<?,?> map) {
            for (Map.Entry<?,?> entry : map.entrySet()) { countScripts(entry.getKey(), counts); countScripts(entry.getValue(), counts); }
        } else if (value instanceof List<?> list) {
            for (Object item : list) countScripts(item, counts);
        } else if (value instanceof String str) {
            for (int i = 0; i < str.length(); i++) {
                char ch = str.charAt(i);
                if ((ch >= 0x0600 && ch <= 0x06ff) || (ch >= 0x0750 && ch <= 0x077f) || (ch >= 0x08a0 && ch <= 0x08ff)) counts[0]++;
                else if ((ch >= 'A' && ch <= 'Z') || (ch >= 'a' && ch <= 'z')) counts[1]++;
            }
        }
    }

    private TextDirectionHeuristic direction(boolean source) {
        if (source) return TextDirectionHeuristics.LTR;
        if ("rtl".equals(opt.direction)) return TextDirectionHeuristics.RTL;
        if ("ltr".equals(opt.direction)) return TextDirectionHeuristics.LTR;
        return rtl ? TextDirectionHeuristics.FIRSTSTRONG_RTL : TextDirectionHeuristics.FIRSTSTRONG_LTR;
    }
    private StaticLayout text(String value, int w, int size, int color, boolean bold, boolean source) {
        TextPaint p = new TextPaint(Paint.ANTI_ALIAS_FLAG | Paint.SUBPIXEL_TEXT_FLAG);
        p.setTypeface(Typeface.create(source ? "monospace" : "sans-serif", bold ? Typeface.BOLD : Typeface.NORMAL));
        p.setTextSize(size); p.setColor(color);
        // Draw original Unicode, not manually reversed characters or presentation forms.
        String clean = value.replace("\r\n", "\n").replace('\r', '\n');
        return StaticLayout.Builder.obtain(clean, 0, clean.length(), p, Math.max(1, w))
                .setAlignment(Layout.Alignment.ALIGN_NORMAL).setTextDirection(direction(source))
                .setIncludePad(true).setUseLineSpacingFromFallbacks(true)
                .setLineSpacing(2, 1.08f).setBreakStrategy(Layout.BREAK_STRATEGY_SIMPLE)
                .build();
    }
    private void rectangle(float x, float t, float right, float b, int color) {
        paint.setColor(color); paint.setStyle(Paint.Style.FILL); canvas.drawRect(x, t, right, b, paint);
    }
    private void draw(StaticLayout l, float x, float t, int start, int end) {
        int a = l.getLineTop(start), b = l.getLineTop(end);
        canvas.save(); canvas.clipRect(x, t, x + l.getWidth(), t + b - a);
        canvas.translate(x, t - a); l.draw(canvas); canvas.restore();
    }
    private void full(StaticLayout l, float x, float t) { draw(l, x, t, 0, l.getLineCount()); }
    private void newPage() {
        finishPage();
        if (++pageNo > MAX_PAGES) throw new IllegalArgumentException("PDF exceeds 300 pages. Split the JSON or choose a more compact layout.");
        page = pdf.startPage(new PdfDocument.PageInfo.Builder(opt.width, opt.height, pageNo).create());
        canvas = page.getCanvas(); canvas.drawColor(Color.WHITE);
        if (!opt.watermark.isEmpty()) {
            int wmWidth = (int)(width * .85);
            StaticLayout wm = text(opt.watermark, wmWidth, Math.min(30, opt.font + 10), 0x19766c99, true, false);
            canvas.save(); canvas.rotate(-32, opt.width / 2f, opt.height / 2f);
            full(wm, (opt.width - wmWidth) / 2f, (opt.height - wm.getHeight()) / 2f); canvas.restore();
        }
        rectangle(left, opt.margin, left + width, opt.margin + 3, opt.accent);
        if (header != null) full(header, left, opt.margin + 8);
        y = top;
    }
    private void finishPage() {
        if (page == null) return;
        if (footer != null) full(footer, left, bottom + 5);
        if (opt.pageNumbers) {
            paint.setColor(MUTED); paint.setTypeface(Typeface.create("sans-serif", Typeface.NORMAL));
            paint.setTextSize(9); paint.setTextAlign(Paint.Align.CENTER);
            canvas.drawText(Integer.toString(pageNo), opt.width / 2f, opt.height - opt.margin + 1, paint);
            paint.setTextAlign(Paint.Align.LEFT);
        }
        pdf.finishPage(page); page = null; canvas = null;
    }
    private void rule() {
        if (bottom - y < 14) newPage();
        rectangle(left, y, left + width, y + .8f, RULE); y += 14;
    }
    private int inset(int depth) { return Math.min(Math.min(depth, 5) * 12, width / 4); }
    private float x(int depth) { return left + (rtl ? 0 : inset(depth)); }
    private int innerWidth(int depth) { return width - inset(depth); }
    private int fit(StaticLayout l, int from, float room) {
        int end = from;
        while (end < l.getLineCount() && l.getLineTop(end + 1) - l.getLineTop(from) <= room) end++;
        return end;
    }
    private void block(String value, int depth, int size, int color, boolean bold, int gap, boolean source, Integer bg) {
        // Break very large text at code point boundaries to bound the size of individual layouts.
        if (value.length() > 20_000) {
            int start = 0;
            while (start < value.length()) {
                int end = Math.min(value.length(), start + 20_000);
                if (end < value.length()) {
                    int newline = value.lastIndexOf('\n', end);
                    if (newline > start + 1000) end = newline + 1;
                    else if (Character.isHighSurrogate(value.charAt(end - 1))) end--;
                }
                block(value.substring(start, end), depth, size, color, bold, end == value.length() ? gap : 0, source, bg);
                start = end;
            }
            return;
        }
        int pad = bg == null ? 0 : 7;
        int w = innerWidth(depth);
        StaticLayout l = text(value, w - 2 * pad, size, color, bold, source);
        if (l.getHeight() + 2 * pad <= bottom - top && y + l.getHeight() + 2 * pad > bottom) newPage();
        int start = 0;
        while (start < l.getLineCount()) {
            int end = fit(l, start, bottom - y - 2 * pad);
            if (end == start) {
                if (y == top) throw new IllegalArgumentException("A text line does not fit on this page. Reduce font size or margins.");
                newPage(); continue;
            }
            int h = l.getLineTop(end) - l.getLineTop(start) + 2 * pad;
            if (bg != null) rectangle(x(depth), y, x(depth) + w, y + h, bg);
            draw(l, x(depth) + pad, y + pad, start, end); y += h;
            start = end;
            if (start < l.getLineCount()) newPage();
        }
        y += gap;
    }
    private void heading(String label, int depth) {
        if (bottom - y < 3 * opt.font + 28) newPage();
        block(label, depth, opt.font + 2, opt.accent, true, 6, false, null);
    }
    private boolean scalarMap(Map<?,?> map) { for (Object v : map.values()) if (!JsonData.scalar(v)) return false; return true; }
    private String scalarLabel(Object value) { return JsonData.display(value); }
    private void keyValue(Map<?,?> map, int depth, boolean force) {
        if (map.isEmpty()) { block("{}", depth, opt.font, INK, false, 6, false, null); return; }
        int i = 0;
        for (Map.Entry<?,?> e : map.entrySet()) {
            if (force) {
                block(e.getKey().toString(), depth, Math.max(8, opt.font - 1), MUTED, true, 2, false, null);
                block(scalarLabel(e.getValue()), depth, opt.font, INK, false, 7, false, opt.zebra && i++ % 2 == 0 ? SOFT : null);
            } else {
                block(e.getKey().toString(), depth, Math.max(8, opt.font - 1), MUTED, true, 1, false, null);
                block(scalarLabel(e.getValue()), depth, opt.font, INK, false, 7, false, null);
            }
        }
    }
    private void report(Object value, String label, int depth, boolean forceTable) {
        if (label != null) heading(label, depth);
        int child = label == null ? depth : depth + 1;
        if (value instanceof Map<?,?> map) {
            if (scalarMap(map)) { keyValue(map, child, forceTable); return; }
            for (Map.Entry<?,?> e : map.entrySet()) {
                String key = e.getKey().toString(); Object v = e.getValue();
                if (JsonData.scalar(v)) {
                    block(key, child, Math.max(8, opt.font - 1), MUTED, true, 1, false, null);
                    block(scalarLabel(v), child, opt.font, INK, false, 8, false, null);
                } else report(v, key, child, forceTable);
            }
        } else if (value instanceof List<?> list) {
            if (list.isEmpty()) block("[]", child, opt.font, INK, false, 6, false, null);
            else if (canTable(list)) table(list);
            else for (int i = 0; i < list.size(); i++) report(list.get(i), "Item " + (i + 1), child, forceTable);
        } else block(scalarLabel(value), child, opt.font, INK, false, 8, false, null);
    }
    private void outline(Object value, String label, int depth) {
        if (JsonData.scalar(value)) {
            block(label + " :", depth, Math.max(8, opt.font - 1), MUTED, true, 1, false, null);
            block(scalarLabel(value), depth + 1, opt.font, INK, false, 5, false, null);
            return;
        }
        heading(label + (value instanceof Map ? "  { }" : "  [ ]"), depth);
        if (value instanceof Map<?,?> map) {
            for (Map.Entry<?,?> e : map.entrySet()) outline(e.getValue(), e.getKey().toString(), depth + 1);
        } else if (value instanceof List<?> list) {
            for (int i = 0; i < list.size(); i++) outline(list.get(i), "[" + i + "]", depth + 1);
        }
    }
    private void cards(Object value) {
        if (value instanceof List<?> list && !list.isEmpty()) {
            for (int i = 0; i < list.size(); i++) {
                block("Record " + (i + 1), 0, opt.font + 2, opt.accent, true, 8, false, SOFT);
                Object v = list.get(i);
                if (v instanceof Map<?,?> m && scalarMap(m)) keyValue(m, 1, true); else report(v, null, 1, false);
                rule();
            }
        } else if (value instanceof Map<?,?> map && !map.isEmpty()) {
            for (Map.Entry<?,?> e : map.entrySet()) {
                block(e.getKey().toString(), 0, opt.font + 1, opt.accent, true, 5, false, SOFT);
                report(e.getValue(), null, 1, false);
            }
        } else report(value, null, 0, false);
    }
    private void ledger(Object value, String path, int depth, int[] index) {
        if (value instanceof Map<?,?> map && !map.isEmpty()) {
            for (Map.Entry<?,?> e : map.entrySet()) ledger(e.getValue(), path + "/" + e.getKey().toString().replace("~", "~0").replace("/", "~1"), depth + 1, index);
        } else if (value instanceof List<?> list && !list.isEmpty()) {
            for (int i = 0; i < list.size(); i++) ledger(list.get(i), path + "/" + i, depth + 1, index);
        } else {
            int row = ++index[0];
            block(row + "  |  " + JsonData.type(value), 0, 9, opt.accent, true, 1, false, null);
            block(path, 0, Math.max(8, opt.font - 1), MUTED, false, 1, true, null);
            block(scalarLabel(value), 0, opt.font, INK, false, 7, false, opt.zebra && row % 2 == 0 ? SOFT : null);
        }
    }

    private List<String> keys(List<?> list) {
        Set<String> keys = new LinkedHashSet<>();
        for (Object item : list) if (item instanceof Map<?,?> m) for (Object key : m.keySet()) keys.add(key.toString());
        return new ArrayList<>(keys);
    }
    private boolean canTable(List<?> list) {
        if (list.isEmpty()) return false;
        for (Object item : list) if (!(item instanceof Map<?,?> m) || !scalarMap(m)) return false;
        List<String> keys = keys(list);
        if (keys.isEmpty() || keys.size() > Math.min(6, width / Math.max(65, opt.font * 5))) return false;
        int cell = width / keys.size();
        for (String key : keys) if (key.length() > 100 || text(key, cell - 12, opt.font, Color.WHITE, true, false).getHeight() > (bottom - top) / 3) return false;
        // Avoid excessive text layout memory for exceptional individual cells; use the report instead.
        for (Object item : list) for (Object v : ((Map<?,?>)item).values()) if (scalarLabel(v).length() > 20_000) return false;
        return true;
    }
    private List<StaticLayout> cells(List<String> values, int cell, boolean header) {
        List<StaticLayout> layouts = new ArrayList<>();
        for (String v : values) layouts.add(text(v, cell - 12, opt.font, header ? Color.WHITE : INK, header, false));
        return layouts;
    }
    private int rowHeight(List<StaticLayout> row) {
        int max = 0; for (StaticLayout l : row) max = Math.max(max, l.getHeight()); return max + 12;
    }
    private int columnX(int index, int count, int cell) { return left + (rtl ? count - index - 1 : index) * cell; }
    private void tableHeader(List<StaticLayout> header, int cell) {
        int h = rowHeight(header);
        for (int i = 0; i < header.size(); i++) {
            int xx = columnX(i, header.size(), cell);
            rectangle(xx, y, xx + cell, y + h, opt.accent); full(header.get(i), xx + 6, y + 6);
        }
        y += h;
    }
    private void table(List<?> list) {
        List<String> keys = keys(list); int cell = width / keys.size();
        List<StaticLayout> header = cells(keys, cell, true);
        if (y + rowHeight(header) + opt.font + 22 > bottom) newPage();
        tableHeader(header, cell);
        for (int r = 0; r < list.size(); r++) {
            Map<?,?> item = (Map<?,?>)list.get(r);
            List<String> values = new ArrayList<>();
            for (String key : keys) values.add(item.containsKey(key) ? scalarLabel(item.get(key)) : "");
            List<StaticLayout> row = cells(values, cell, false);
            int h = rowHeight(row), maxRow = bottom - top - rowHeight(header);
            if (h <= maxRow && y + h > bottom) { newPage(); tableHeader(header, cell); }
            int[] from = new int[row.size()];
            while (true) {
                int[] to = new int[row.size()]; int used = 0; boolean progress = false;
                for (int j = 0; j < row.size(); j++) {
                    StaticLayout l = row.get(j); to[j] = fit(l, from[j], bottom - y - 12);
                    if (to[j] > from[j]) { progress = true; used = Math.max(used, l.getLineTop(to[j]) - l.getLineTop(from[j])); }
                }
                if (!progress) { newPage(); tableHeader(header, cell); continue; }
                boolean complete = true;
                for (int j = 0; j < row.size(); j++) {
                    int xx = columnX(j, row.size(), cell);
                    rectangle(xx, y, xx + cell, y + used + 12, opt.zebra && r % 2 == 0 ? SOFT : Color.WHITE);
                    rectangle(xx, y + used + 11, xx + cell, y + used + 12, RULE);
                    if (to[j] > from[j]) draw(row.get(j), xx + 6, y + 6, from[j], to[j]);
                    from[j] = to[j]; complete &= from[j] == row.get(j).getLineCount();
                }
                y += used + 12;
                if (complete) break;
                newPage(); tableHeader(header, cell);
            }
        }
        y += 12;
    }
    @Override public void close() {
        if (!closed) { try { finishPage(); } finally { pdf.close(); closed = true; } }
    }
}
