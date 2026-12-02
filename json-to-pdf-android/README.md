# JSON to PDF - Android

Standalone Android adaptation of the existing Arabic-ready JSON-to-PDF webapp.
The original responsive HTML/CSS and UI workflow are bundled as local assets.
No remote server, Python, Docker, MSYS2, WeasyPrint, or INTERNET permission is needed
for conversion after installation. This is a native Android shell with a local
WebView interface, not a Compose rewrite.

## Windows / Android Studio: first build

1. Extract the ZIP. Open a PowerShell terminal in `json-to-pdf-android`.
2. Initialize the official Gradle wrapper (network required for first setup):

   ```powershell
   powershell -NoProfile -File .\scripts\bootstrap-gradle.ps1
   ```

   This downloads the official Gradle 8.9 wrapper JAR and launch scripts from the
   Gradle repository and checks the JAR's SHA-256. The pinned distribution also
   has a checksum in `gradle/wrapper/gradle-wrapper.properties`. The sandbox did
   not have network access to fetch the binary wrapper, so it is not included.
   If your machine cannot access GitHub, use an installed official Gradle 8.9
   distribution and `gradle wrapper --gradle-version 8.9 --distribution-type bin`
   instead (after configuring the Android SDK). Respect your organization's
   download/execution policies. The shell equivalent is `sh scripts/bootstrap-gradle.sh`.
3. Start Android Studio and choose **Open**. Select the folder containing
   `settings.gradle`. Allow Gradle sync. Use JDK 17 or the compatible bundled JDK
   (Settings > Build, Execution, Deployment > Build Tools > Gradle > Gradle JDK).
4. SDK Manager: install **Android SDK Platform 35**, **SDK Build-Tools 34.0.0**,
   and platform-tools (Android Studio may install these automatically).
   Android Studio writes `local.properties` with the correct local SDK path.
5. Connect an Android 9+ device or create an emulator. Click Run, or build an APK:

   ```powershell
   .\gradlew.bat assembleDebug
   ```

   APK: `app/build/outputs/apk/debug/app-debug.apk`.
   Alternatively use **Build > Generate App Bundles or APKs > Generate APKs**
   (some versions label this **Build APK(s)**).

   Optional install via ADB:

   ```powershell
   adb install -r app\build\outputs\apk\debug\app-debug.apk
   ```

   For a release APK or AAB use **Build > Generate Signed App Bundle or APK**
   and create/use your own signing key. Never commit that key. Before Play Store
   submission check the current target SDK and publishing requirements; this
   project targets 35 for local development and APK testing.

## Architecture

| Layer | File |
|---|---|
| Gradle | `settings.gradle`, `build.gradle`, `app/build.gradle` |
| Activity / file picker / WebView bridge | `app/src/main/java/com/jsonpdf/arabic/MainActivity.java` |
| PDF settings and safe filenames | `PdfOptions.java` |
| Strict JSON parser (preserves numeric lexemes) | `JsonData.java` |
| PDF layout and Arabic text drawing | `PdfExporter.java` |
| Existing responsive UI | `app/src/main/assets/index.html`, `app.css`, `app.js` |
| Local file sharing | `res/xml/file_paths.xml`, manifest FileProvider |

- AGP 8.7.3, Gradle 8.9, Java 17, compile/target SDK 35, min SDK 28 (Android 9).
- Local WebViewAssetLoader uses an HTTPS virtual origin. It serves only bundled
  assets and generated preview images. Arbitrary navigation and network content
  are blocked; no network permission is requested. The JS bridge is local-only.
- Android `StaticLayout` handles bidi, word wrapping and Arabic shaping with
  Android's system font fallback, drawing directly on `PdfDocument` pages.
  Unicode is not reversed manually. PDF text is drawn rather than screenshotting
  a webpage; font coverage and text extraction can vary by Android build.
- `PdfRenderer` renders actual pages from the generated PDF for inline preview;
  page navigation and sharing operate on that PDF. Export uses the Android
  Storage Access Framework (`ACTION_CREATE_DOCUMENT`); the user chooses where
  the PDF is saved. When the export payload matches the preview payload the
  same cached file is reused. Sharing uses a temporary read-only FileProvider URI.
- Drafts and the saved JSON/settings library stay in the WebView's local storage;
  exported PDFs stay in the selected destination. Temporary PDFs are in the
  app's private cache, which the OS may clear and which is cleaned after a day
  on app startup. Uninstalling clears the app's local data.

## Features and layout notes

Input/paste/import, strict validation, format/minify without rounding long
numbers, Arabic sample, light/dark mode, bottom navigation, local library,
Report/Outline/Table/Cards/Source/Ledger, A4/A5/Letter/Legal, portrait/landscape,
Auto/RTL/LTR, font size/margins/accent, title/subtitle/header/footer/watermark,
page numbers, timestamp, row striping, PDF preview, save, share.

The Android PDF templates are native equivalents, not pixel-identical copies of
WeasyPrint's HTML output. Tabular arrays of scalar objects become paginated tables
with repeated headers when the selected page size permits; nested/wide arrays
fall back to readable records so no values are dropped. Source shows literal JSON
(including escaped Unicode if present); the other layouts decode Arabic escapes.
Library entries contain the editable JSON and settings, not copies of exported PDFs.
Duplicate object keys follow ordinary JSON object semantics (last value wins in
structured layouts; Source preserves the original). Limits: 5 MB UTF-8 input,
80 nested levels, 100,000 values, 300 PDF pages, 400 KB per saved library entry,
up to 12 entries subject to browser storage quota. Excessively small content
areas with large margins and headers report an error. Test ordinary Arabic and
Quranic/diacritic-heavy input on your target device, because OEM font coverage
can differ. Search/copy fidelity of generated Arabic PDFs is not verified here.

## Tests

Verified in this sandbox: strict Java parser (24 assertions), Java 17 syntax
parsing for application sources (not Android API type checking), resource XML,
JavaScript syntax, and mobile Chromium UI interactions with a mocked Android
bridge. The sandbox has no Android SDK/Gradle/emulator and cannot download the
wrapper, so no APK compilation or on-device PDF rendering has been verified.

Pure Java parser tests (JDK 17+):

```powershell
mkdir out
javac -encoding UTF-8 -d out app/src/main/java/com/jsonpdf/arabic/JsonData.java tests/JsonDataTest.java
java -cp out com.jsonpdf.arabic.JsonDataTest
```

Optional browser UI harness: install Python Playwright and Chromium, then run
`python tests/test_frontend.py`. This deliberately mocks the native bridge;
it does not establish Android rendering success.

Android instrumentation tests (included, not executed in sandbox):

```powershell
.\gradlew.bat connectedDebugAndroidTest
```

They check valid PDFs for all six layouts, opening/rendering the pages with
PdfRenderer, long-text pagination, and safe Arabic filenames. Visual Arabic
joining, glyph coverage and PDF text-copy order must still be checked manually.

### Device smoke test (important)

1. Launch the app, turn on airplane mode, and tap **Load Arabic sample**.
2. Generate a preview; confirm letters are connected and not square boxes.
3. Export to Downloads and open the saved PDF in a separate PDF reader.
4. Try Arabic with diacritics, English + Arabic on the same line, and numbers.
   Try `tests/arabic-sample.json` (copy it onto the device via USB/ADB).
5. Try all six layouts, both orientations, multi-page content, page navigation,
   cancelled save, successful save, sharing, and saved-document reopening.
6. Check text selection/search in the external reader before publishing.
