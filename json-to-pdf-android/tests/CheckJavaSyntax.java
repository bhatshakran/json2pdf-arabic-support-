import java.util.Arrays;
import java.util.List;
import javax.tools.Diagnostic;
import javax.tools.DiagnosticCollector;
import javax.tools.JavaCompiler;
import javax.tools.JavaFileObject;
import javax.tools.StandardJavaFileManager;
import javax.tools.ToolProvider;
import com.sun.source.util.JavacTask;

/** Syntax-only check; does not resolve Android APIs or replace a Gradle build. */
public class CheckJavaSyntax {
    public static void main(String[] args) throws Exception {
        JavaCompiler compiler = ToolProvider.getSystemJavaCompiler();
        DiagnosticCollector<JavaFileObject> diagnostics = new DiagnosticCollector<>();
        try (StandardJavaFileManager manager = compiler.getStandardFileManager(diagnostics, null, null)) {
            JavacTask task = (JavacTask)compiler.getTask(null, manager, diagnostics, List.of("-proc:none", "--release", "17"), null, manager.getJavaFileObjectsFromStrings(Arrays.asList(args)));
            task.parse();
            for (Diagnostic<?> d : diagnostics.getDiagnostics()) {
                System.err.println(d);
                if (d.getKind() == Diagnostic.Kind.ERROR) throw new AssertionError("Java syntax check failed");
            }
        }
        System.out.println("Java syntax check passed for " + args.length + " files.");
    }
}
