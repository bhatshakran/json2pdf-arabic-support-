package com.jsonpdf.arabic;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Map;
import java.util.List;

public class JsonDataTest {
    private static int tests = 0;
    static void check(boolean test, String msg) { if (!test) throw new AssertionError(msg); tests++; }
    static void invalid(String text) {
        try { JsonData.parse(text); throw new AssertionError("Accepted invalid JSON: " + text); }
        catch (IllegalArgumentException expected) { tests++; }
    }
    public static void main(String[] args) throws Exception {
        Map<?,?> root = (Map<?,?>) JsonData.parse(Files.readString(Path.of("tests/arabic-sample.json")));
        check(root.size() > 0, "Arabic sample");
        Map<?,?> data = (Map<?,?>) JsonData.parse("{\"arabic\":\"\\u0627\\u0644\\u0633\\u0644\\u0627\\u0645\",\"large\":90071992547409931234567,\"fraction\":1.2300e-15,\"items\":[null,true,false,{}]}");
        check(data.get("arabic").equals("\u0627\u0644\u0633\u0644\u0627\u0645"), "Arabic escape");
        check(data.get("large").toString().equals("90071992547409931234567"), "Integer precision");
        check(data.get("fraction").toString().equals("1.2300e-15"), "Number lexeme");
        List<?> items = (List<?>)data.get("items");
        check(items.get(0) == null && items.get(1).equals(true) && items.get(2).equals(false), "Types");
        check(JsonData.display(items.get(3)).equals("{}"), "Empty object");
        check(JsonData.parse("\"a\\n\\t\\\"b\"").equals("a\n\t\"b"), "Escapes");
        check(JsonData.parse("[1,2,3]") instanceof List, "Root array");
        check(JsonData.parse("null") == null, "Root scalar");
        check(JsonData.parse("\"\\uD83D\\uDE00\"").equals("\ud83d\ude00"), "Supplementary character");
        for (String bad : new String[]{"", "{", "[1,]", "{\"x\":1,}", "01", "1.", "-", "1e+", "truex", "{x:1}", "\"\\q\"", "\"\\u00zz\"", "\"\n\""}) invalid(bad);
        invalid("[".repeat(83) + "0" + "]".repeat(83));
        System.out.println(tests + " parser assertions passed.");
    }
}
