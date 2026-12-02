package com.jsonpdf.arabic;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/** Strict JSON parser; keep number lexemes (including large integers) unchanged. */
final class JsonData {
    static final class NumberLiteral {
        private final String value;
        NumberLiteral(String value) { this.value = value; }
        @Override public String toString() { return value; }
    }
    private final String text;
    private int i, nodes;
    private JsonData(String text) { this.text = text; }

    static Object parse(String source) {
        if (source == null || source.isEmpty() || source.length() > 5_000_000)
            throw new IllegalArgumentException("Choose non-empty JSON under 5 MB.");
        JsonData p = new JsonData(source);
        Object value = p.value(0);
        p.ws();
        if (p.i != source.length()) throw p.error("Unexpected trailing text");
        return value;
    }
    private IllegalArgumentException error(String message) {
        int line = 1, col = 1;
        for (int j = 0; j < i && j < text.length(); j++) {
            if (text.charAt(j) == '\n') { line++; col = 1; } else col++;
        }
        return new IllegalArgumentException(message + " at line " + line + ", column " + col + ".");
    }
    private void ws() {
        while (i < text.length() && " \r\n\t".indexOf(text.charAt(i)) >= 0) i++;
    }
    private boolean take(char c) { ws(); if (i < text.length() && text.charAt(i) == c) { i++; return true; } return false; }
    private void require(char c) { if (!take(c)) throw error("Expected '" + c + "'"); }
    private Object value(int depth) {
        if (depth > 80) throw error("JSON nesting exceeds 80 levels");
        if (++nodes > 100_000) throw error("JSON contains more than 100,000 values");
        ws(); if (i == text.length()) throw error("Expected a value");
        char c = text.charAt(i);
        if (c == '{') {
            i++; Map<String,Object> map = new LinkedHashMap<>();
            if (take('}')) return map;
            do {
                ws(); if (i >= text.length() || text.charAt(i) != '"') throw error("Expected a quoted key");
                String key = string(); require(':');
                map.put(key, value(depth + 1));
            } while (take(','));
            require('}'); return map;
        }
        if (c == '[') {
            i++; List<Object> list = new ArrayList<>();
            if (take(']')) return list;
            do { list.add(value(depth + 1)); } while (take(','));
            require(']'); return list;
        }
        if (c == '"') return string();
        if (c == 't') { literal("true"); return true; }
        if (c == 'f') { literal("false"); return false; }
        if (c == 'n') { literal("null"); return null; }
        if (c == '-' || digit(c)) return number();
        throw error("Unexpected character");
    }
    private void literal(String token) {
        if (!text.startsWith(token, i)) throw error("Invalid literal");
        i += token.length();
    }
    private static boolean digit(char c) { return c >= '0' && c <= '9'; }
    private boolean atDigit() { return i < text.length() && digit(text.charAt(i)); }
    private NumberLiteral number() {
        int start = i;
        if (text.charAt(i) == '-') i++;
        if (!atDigit()) throw error("Invalid number");
        if (text.charAt(i) == '0') i++; else while (atDigit()) i++;
        if (i < text.length() && text.charAt(i) == '.') {
            i++; if (!atDigit()) throw error("Invalid fraction"); while (atDigit()) i++;
        }
        if (i < text.length() && (text.charAt(i) == 'e' || text.charAt(i) == 'E')) {
            i++;
            if (i < text.length() && (text.charAt(i) == '+' || text.charAt(i) == '-')) i++;
            if (!atDigit()) throw error("Invalid exponent"); while (atDigit()) i++;
        }
        return new NumberLiteral(text.substring(start, i));
    }
    private String string() {
        i++; StringBuilder out = new StringBuilder();
        while (i < text.length()) {
            char c = text.charAt(i++);
            if (c == '"') return out.toString();
            if (c < 32) throw error("Unescaped control character");
            if (c != '\\') { out.append(c); continue; }
            if (i == text.length()) throw error("Incomplete escape");
            char e = text.charAt(i++);
            switch (e) {
                case '"', '\\', '/' -> out.append(e);
                case 'b' -> out.append('\b');
                case 'f' -> out.append('\f');
                case 'n' -> out.append('\n');
                case 'r' -> out.append('\r');
                case 't' -> out.append('\t');
                case 'u' -> {
                    if (i + 4 > text.length()) throw error("Incomplete Unicode escape");
                    int code = 0;
                    for (int k = 0; k < 4; k++) {
                        char h = text.charAt(i++);
                        int v = h >= '0' && h <= '9' ? h - '0' : h >= 'a' && h <= 'f' ? h - 'a' + 10 : h >= 'A' && h <= 'F' ? h - 'A' + 10 : -1;
                        if (v < 0) throw error("Invalid Unicode escape");
                        code = (code << 4) | v;
                    }
                    out.append((char) code);
                }
                default -> throw error("Invalid escape");
            }
        }
        throw error("Unterminated string");
    }

    static boolean scalar(Object value) { return !(value instanceof Map) && !(value instanceof List); }
    static String display(Object value) {
        if (value instanceof Map<?,?> m && m.isEmpty()) return "{}";
        if (value instanceof List<?> a && a.isEmpty()) return "[]";
        return value == null ? "null" : value.toString();
    }
    static String type(Object v) {
        if (v == null) return "Null";
        if (v instanceof String) return "String";
        if (v instanceof Boolean) return "Boolean";
        if (v instanceof NumberLiteral) return "Number";
        if (v instanceof Map) return "Object";
        return "Array";
    }
}
