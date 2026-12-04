(() => {
  "use strict";

  const SAMPLE_JSON = `{
  "\u0627\u0644\u0639\u0646\u0648\u0627\u0646": "\u062a\u0642\u0631\u064a\u0631 \u0627\u0644\u0645\u0628\u064a\u0639\u0627\u062a \u0627\u0644\u0634\u0647\u0631\u064a",
  "\u0627\u0644\u062a\u0627\u0631\u064a\u062e": "2026-12-02",
  "\u0627\u0644\u0639\u0645\u0644\u0627\u0621": [
    {
      "\u0627\u0644\u0627\u0633\u0645": "\u0644\u064a\u0627\u0646 \u0623\u062d\u0645\u062f",
      "\u0627\u0644\u0645\u062f\u064a\u0646\u0629": "\u062f\u0628\u064a",
      "\u0627\u0644\u0645\u0628\u0644\u063a": 1250.75,
      "\u0646\u0634\u0637": true
    },
    {
      "\u0627\u0644\u0627\u0633\u0645": "\u0639\u0645\u0631 \u062e\u0627\u0644\u062f",
      "\u0627\u0644\u0645\u062f\u064a\u0646\u0629": "\u0627\u0644\u0631\u064a\u0627\u0636",
      "\u0627\u0644\u0645\u0628\u0644\u063a": 980.5,
      "\u0646\u0634\u0637": false
    }
  ],
  "metadata": {
    "currency": "AED",
    "prepared_by": "Analytics Team"
  },
  "\u0645\u0644\u0627\u062d\u0638\u0627\u062a": "\u0647\u0630\u0627 \u0627\u0644\u0646\u0635 \u0627\u0644\u0639\u0631\u0628\u064a \u0633\u064a\u0638\u0647\u0631 \u0628\u0634\u0643\u0644 \u0635\u062d\u064a\u062d \u062f\u0627\u062e\u0644 \u0645\u0644\u0641 PDF."
}`;

  const STORAGE_KEYS = {
    theme: "arabic_json_pdf_theme",
    draft: "arabic_json_pdf_draft_v1",
    library: "arabic_json_pdf_library_v1",
  };

  const MAX_LIBRARY_ITEM_BYTES = 400000;
  const MAX_LIBRARY_ITEMS = 12;

  const state = {
    layout: "report",
    pageSize: "A4",
    orientation: "portrait",
    direction: "auto",
    accentColor: "#6757f5",
    fontSize: 11,
    marginMm: 16,
    parsed: null,
    valid: false,
    stats: { keys: 0, nodes: 0, depth: 0, bytes: 0 },
    step: "input-section",
    previewMode: "quick",
    quickKey: null,
    quickRequest: null,
    quickGeneration: 0,
    pdfCache: null,
    pdfPending: null,
    pageUrls: new Map(),
    exactGeneration: 0,
    pageIndex: 0,
    pageCount: 0,
    pageBusy: false,
    exportBusy: false,
    toastTimer: null,
    draftTimer: null,
  };

  const $ = (selector, scope = document) => scope.querySelector(selector);
  const $$ = (selector, scope = document) => Array.from(scope.querySelectorAll(selector));

  const elements = {
    jsonInput: $("#jsonInput"),
    lineNumbers: $("#lineNumbers"),
    dropZone: $("#dropZone"),
    fileInput: $("#fileInput"),
    validationMessage: $("#validationMessage"),
    validationText: $("#validationText"),
    jsonStats: $("#jsonStats"),
    sidebarStatus: $("#sidebarStatus"),
    summaryFileName: $("#summaryFileName"),
    summaryMeta: $("#summaryMeta"),
    summaryDirection: $("#summaryDirection"),
    summaryFont: $("#summaryFont"),
    summaryMargin: $("#summaryMargin"),
    summarySize: $("#summarySize"),
    documentTitle: $("#documentTitle"),
    documentSubtitle: $("#documentSubtitle"),
    headerText: $("#headerText"),
    footerText: $("#footerText"),
    watermarkText: $("#watermarkText"),
    fileName: $("#fileName"),
    fontSize: $("#fontSize"),
    fontSizeValue: $("#fontSizeValue"),
    marginSize: $("#marginSize"),
    marginValue: $("#marginValue"),
    accentHex: $("#accentHex"),
    customColor: $("#customColor"),
    pageNumbers: $("#pageNumbers"),
    timestampToggle: $("#timestampToggle"),
    zebraRows: $("#zebraRows"),
    previewButton: $("#previewButton"),
    exportButton: $("#exportButton"),
    mobileExportButton: $("#mobileExportButton"),
    saveButton: $("#saveButton"),
    previewPlaceholder: $("#previewPlaceholder"),
    quickPreview: $("#quickPreview"),
    exactPreview: $("#exactPreview"),
    pdfPageImage: $("#pdfPageImage"),
    previewStatus: $("#previewStatus"),
    pageNavigation: $("#pageNavigation"),

    libraryModal: $("#libraryModal"),
    libraryList: $("#libraryList"),
    toast: $("#toast"),
    toastText: $("#toastText"),
  };

  function formatBytes(bytes) {
    if (!Number.isFinite(bytes) || bytes <= 0) return "0 B";
    const units = ["B", "KB", "MB", "GB"];
    const exponent = Math.min(Math.floor(Math.log(bytes) / Math.log(1024)), units.length - 1);
    const value = bytes / 1024 ** exponent;
    const decimals = exponent === 0 || value >= 10 ? 0 : 1;
    return `${value.toFixed(decimals)} ${units[exponent]}`;
  }

  function capitalize(value) {
    return String(value).charAt(0).toUpperCase() + String(value).slice(1);
  }

  function ensurePdfExtension(value) {
    const trimmed = (value || "json-document").trim() || "json-document";
    return trimmed.toLowerCase().endsWith(".pdf") ? trimmed : `${trimmed}.pdf`;
  }

  function detectDirection(text) {
    const arabic = (text.match(/[\u0600-\u06ff\u0750-\u077f\u08a0-\u08ff]/g) || []).length;
    const latin = (text.match(/[A-Za-z]/g) || []).length;
    if (arabic === 0) return "LTR";
    return arabic >= Math.max(8, Math.floor(latin * 0.35)) ? "RTL" : "LTR";
  }

  function countStats(value) {
    const stats = { keys: 0, nodes: 0, depth: 0 };

    function visit(item, depth) {
      stats.nodes += 1;
      stats.depth = Math.max(stats.depth, depth);
      if (Array.isArray(item)) {
        item.forEach((entry) => visit(entry, depth + 1));
      } else if (item !== null && typeof item === "object") {
        const keys = Object.keys(item);
        stats.keys += keys.length;
        keys.forEach((key) => visit(item[key], depth + 1));
      }
    }

    visit(value, 1);
    return stats;
  }

  function findJsonErrorLocation(message, text) {
    const positionMatch = message.match(/position\s+(\d+)/i);
    if (!positionMatch) return null;
    const position = Number(positionMatch[1]);
    const before = text.slice(0, position);
    const lines = before.split("\n");
    return { line: lines.length, column: lines[lines.length - 1].length + 1 };
  }

  function updateValidation() {
    const text = elements.jsonInput.value;
    const bytes = new TextEncoder().encode(text).length;
    state.stats.bytes = bytes;

    if (!text.trim()) {
      state.valid = false;
      state.parsed = null;
      state.stats = { keys: 0, nodes: 0, depth: 0, bytes };
      setValidationState(false, "Paste or import JSON to begin");
      updateLineNumbers();
      updateSummary();
      scheduleDraftSave();
      return;
    }

    try {
      const parsed = JSON.parse(text);
      const counted = countStats(parsed);
      state.valid = true;
      state.parsed = parsed;
      state.stats = { ...counted, bytes };
      setValidationState(true, "Valid JSON");
    } catch (error) {
      state.valid = false;
      state.parsed = null;
      state.stats = { keys: 0, nodes: 0, depth: 0, bytes };
      const location = findJsonErrorLocation(error.message, text);
      const suffix = location ? ` at line ${location.line}, column ${location.column}` : "";
      setValidationState(false, `Invalid JSON${suffix}`);
    }

    updateLineNumbers();
    updateSummary();
    scheduleDraftSave();
  }

  function setValidationState(valid, message) {
    elements.validationMessage.classList.toggle("valid", valid);
    elements.validationMessage.classList.toggle("invalid", !valid);
    elements.validationText.textContent = message;
    elements.validationMessage.querySelector("svg").innerHTML = valid
      ? '<path d="m5.2 10.3 3.1 3.1 6.5-7" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>'
      : '<path d="m5.5 5.5 9 9M14.5 5.5l-9 9" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/>';
    elements.jsonInput.setAttribute("aria-invalid", String(!valid));

    const statText = state.valid
      ? `${state.stats.keys} keys - depth ${state.stats.depth} - ${formatBytes(state.stats.bytes)}`
      : formatBytes(state.stats.bytes);
    elements.jsonStats.textContent = statText;

    elements.sidebarStatus.classList.toggle("valid", valid);
    elements.sidebarStatus.classList.toggle("invalid", !valid);
    elements.sidebarStatus.innerHTML = `<i></i>${valid ? "Ready" : "Needs fix"}`;
    elements.exportButton.disabled = !valid || state.exportBusy;
    elements.mobileExportButton.disabled = !valid || state.exportBusy;
    elements.previewButton.disabled = !valid || state.pageBusy;
    elements.saveButton.disabled = !valid;
    $("#toDesign").disabled = !valid;
    $("#toPreview").disabled = !valid;
  }

  function renderGutter() {
    const top = elements.jsonInput.scrollTop;
    const lineHeight = 21;
    const first = Math.max(0, Math.floor(top / lineHeight));
    const visible = Math.ceil(elements.jsonInput.clientHeight / lineHeight) + 2;
    const count = Math.min(visible, Math.max(0, (state.lineCount || 1) - first));
    const gutter = $("#lineNumberText");
    gutter.textContent = Array.from({length: count}, (_, index) => first + index + 1).join("\n");
    gutter.style.transform = `translateY(-${top % lineHeight}px)`;
  }

  function updateLineNumbers() {
    state.lineCount = Math.max(1, elements.jsonInput.value.split("\n").length);
    renderGutter();
  }

  function updateSummary() {
    const autoDetected = detectDirection(elements.jsonInput.value);
    const directionLabel = state.direction === "auto" ? `Auto (${autoDetected})` : state.direction.toUpperCase();
    const fileName = ensurePdfExtension(elements.fileName.value);
    const layoutLabel = capitalize(state.layout);

    elements.summaryFileName.textContent = fileName;
    elements.summaryMeta.textContent = `${state.pageSize} - ${capitalize(state.orientation)} - ${layoutLabel}`;
    elements.summaryDirection.textContent = directionLabel;
    elements.summaryFont.textContent = `${state.fontSize} pt`;
    elements.summaryMargin.textContent = `${state.marginMm} mm`;
    elements.summarySize.textContent = formatBytes(state.stats.bytes);
  }

  function setSegmentValue(container, value) {
    $$(".segment", container).forEach((button) => {
      button.classList.toggle("active", button.dataset.value === value);
    });
  }

  function setLayout(value) {
    state.layout = value;
    $("#tableLayoutHint").hidden = value !== "table";
    $$(".layout-option", $("#layoutPicker")).forEach((button) => {
      button.classList.toggle("active", button.dataset.value === value);
    });
    updateSummary();
    scheduleDraftSave();
  }

  function applyAccentColor(color) {
    if (!/^#[0-9a-f]{6}$/i.test(color)) return;
    state.accentColor = color.toLowerCase();
    const root = document.documentElement;
    root.style.setProperty("--primary", state.accentColor);
    root.style.setProperty("--primary-strong", `color-mix(in srgb, ${state.accentColor} 86%, #000000)`);
    root.style.setProperty("--primary-soft", `color-mix(in srgb, ${state.accentColor} 11%, var(--surface))`);
    root.style.setProperty("--primary-border", `color-mix(in srgb, ${state.accentColor} 32%, var(--surface))`);
    elements.accentHex.textContent = state.accentColor;
    elements.customColor.value = state.accentColor;
    $$(".color-swatch", $("#colorOptions")).forEach((button) => {
      button.classList.toggle("active", button.dataset.value.toLowerCase() === state.accentColor);
    });
    scheduleDraftSave();
  }

  function updateRange(input, output, suffix, stateKey) {
    const min = Number(input.min);
    const max = Number(input.max);
    const value = Number(input.value);
    const progress = ((value - min) / (max - min)) * 100;
    input.style.setProperty("--range-progress", `${progress}%`);
    output.textContent = String(value);
    state[stateKey] = value;
    updateSummary();
    scheduleDraftSave();
  }

  function buildSettingsSnapshot() {
    return {
      layout: state.layout,
      pageSize: state.pageSize,
      orientation: state.orientation,
      direction: state.direction,
      accentColor: state.accentColor,
      fontSize: state.fontSize,
      marginMm: state.marginMm,
      title: elements.documentTitle.value,
      subtitle: elements.documentSubtitle.value,
      headerText: elements.headerText.value,
      footerText: elements.footerText.value,
      watermark: elements.watermarkText.value,
      fileName: elements.fileName.value,
      includePageNumbers: elements.pageNumbers.checked,
      includeTimestamp: elements.timestampToggle.checked,
      zebraRows: elements.zebraRows.checked,
    };
  }

  function applySettingsSnapshot(snapshot = {}) {
    state.layout = snapshot.layout || "report";
    state.pageSize = snapshot.pageSize || "A4";
    state.orientation = snapshot.orientation || "portrait";
    state.direction = snapshot.direction || "auto";
    state.fontSize = Number(snapshot.fontSize || 11);
    state.marginMm = Number(snapshot.marginMm || 16);

    setLayout(state.layout);
    setSegmentValue($("#pageSize"), state.pageSize);
    setSegmentValue($("#orientation"), state.orientation);
    setSegmentValue($("#direction"), state.direction);

    elements.fontSize.value = String(state.fontSize);
    elements.marginSize.value = String(state.marginMm);
    updateRange(elements.fontSize, elements.fontSizeValue, "pt", "fontSize");
    updateRange(elements.marginSize, elements.marginValue, "mm", "marginMm");

    applyAccentColor(snapshot.accentColor || "#6757f5");
    elements.documentTitle.value = snapshot.title ?? "Arabic JSON Report";
    elements.documentSubtitle.value = snapshot.subtitle ?? "";
    elements.headerText.value = snapshot.headerText ?? "";
    elements.footerText.value = snapshot.footerText ?? "";
    elements.watermarkText.value = snapshot.watermark ?? "";
    elements.fileName.value = snapshot.fileName ?? "arabic-json-report.pdf";
    elements.pageNumbers.checked = snapshot.includePageNumbers ?? true;
    elements.timestampToggle.checked = snapshot.includeTimestamp ?? true;
    elements.zebraRows.checked = snapshot.zebraRows ?? true;
    updateSummary();
  }

  function buildPayload() {
    return {
      json_text: elements.jsonInput.value,
      file_name: ensurePdfExtension(elements.fileName.value),
      settings: {
        title: elements.documentTitle.value.trim() || "JSON Document",
        subtitle: elements.documentSubtitle.value.trim(),
        layout: state.layout,
        page_size: state.pageSize,
        orientation: state.orientation,
        direction: state.direction,
        font_size: state.fontSize,
        margin_mm: state.marginMm,
        accent_color: state.accentColor,
        include_page_numbers: elements.pageNumbers.checked,
        include_timestamp: elements.timestampToggle.checked,
        zebra_rows: elements.zebraRows.checked,
        header_text: elements.headerText.value.trim(),
        footer_text: elements.footerText.value.trim(),
        watermark: elements.watermarkText.value.trim(),
      },
    };
  }

  function pdfKey(payload = buildPayload()) {
    // Filename alone does not change the bytes. All actual PDF settings do.
    return JSON.stringify([payload.json_text, payload.settings]);
  }

  async function checkedFetch(url, options) {
    const response = await fetch(url, options);
    if (!response.ok) {
      let message = `Request failed (${response.status}).`;
      try {
        const detail = (await response.json()).detail;
        if (typeof detail === "string") message = detail;
        else if (detail?.message) message = detail.message + (detail.reason ? ` ${detail.reason}` : "");
      } catch (_) {}
      throw new Error(message);
    }
    return response;
  }

  function clearPageCache() {
    state.pageUrls.forEach(url => URL.revokeObjectURL(url));
    state.pageUrls.clear();
    elements.pdfPageImage.removeAttribute("src");
    elements.pdfPageImage.hidden = true;
    state.pageCount = 0;
    state.pageIndex = 0;
  }

  async function requestPdf(payload = buildPayload()) {
    if (!state.valid) throw new Error("Fix the JSON before generating a PDF.");
    const key = pdfKey(payload);
    if (state.pdfCache?.key === key) return state.pdfCache.blob;
    if (state.pdfPending?.key === key) return state.pdfPending.promise;
    const promise = (async () => {
      const response = await checkedFetch("/api/pdf/export", {
        method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(payload),
      });
      const blob = await response.blob();
      if (key === pdfKey()) {
        if (state.pdfCache?.key !== key) clearPageCache();
        state.pdfCache = { key, blob };
      }
      return blob;
    })();
    state.pdfPending = {key, promise};
    try { return await promise; }
    finally { if (state.pdfPending?.promise === promise) state.pdfPending = null; }
  }

  function setPreviewMode(mode) {
    state.previewMode = mode;
    $("#quickPreviewTab").classList.toggle("active", mode === "quick");
    $("#exactPreviewTab").classList.toggle("active", mode === "exact");
    elements.quickPreview.hidden = mode !== "quick" || state.quickKey !== pdfKey();
    elements.exactPreview.hidden = mode !== "exact";
    elements.pageNavigation.hidden = mode !== "exact" || !state.pageCount;
    elements.previewPlaceholder.hidden = mode === "exact" || !elements.quickPreview.hidden;
  }

  async function quickPreview() {
    setPreviewMode("quick");
    const generation = ++state.quickGeneration;
    if (state.quickRequest) state.quickRequest.abort();
    if (!state.valid) {
      elements.previewStatus.textContent = "Add valid JSON first";
      elements.quickPreview.hidden = true;
      elements.previewPlaceholder.hidden = false;
      return;
    }
    const payload = buildPayload();
    const key = pdfKey(payload);
    if (state.quickKey === key) {
      elements.previewStatus.textContent = "Quick view · sample data";
      return;
    }
    const controller = new AbortController();
    state.quickRequest = controller;
    elements.previewStatus.textContent = "Preparing quick view…";
    try {
      const response = await checkedFetch("/api/pdf/preview", {
        method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(payload), signal: controller.signal,
      });
      const html = await response.text();
      if (generation !== state.quickGeneration || key !== pdfKey()) return;
      // The response HTML is escaped and the frame cannot run scripts or access the parent.
      elements.quickPreview.srcdoc = html;
      state.quickKey = key;
      if (state.previewMode === "quick") {
        setPreviewMode("quick");
        elements.previewStatus.textContent = "Quick view · sample data";
      }
    } catch (error) {
      if (error.name !== "AbortError" && generation === state.quickGeneration) {
        elements.previewStatus.textContent = "Preview unavailable";
        showToast(error.message, true);
      }
    } finally { if (state.quickRequest === controller) state.quickRequest = null; }
  }

  function updatePageControls() {
    $("#pageNumber").textContent = `Page ${state.pageIndex + 1} of ${state.pageCount}`;
    $("#prevPage").disabled = state.pageBusy || state.pageIndex === 0;
    $("#nextPage").disabled = state.pageBusy || state.pageIndex + 1 >= state.pageCount;
    elements.pageNavigation.hidden = state.previewMode !== "exact" || !state.pageCount;
  }

  async function generatePreview(index = 0) {
    if (!state.valid || state.pageBusy) return;
    const payload = buildPayload();
    const key = pdfKey(payload);
    const generation = ++state.exactGeneration;
    if (state.pdfCache?.key !== key) clearPageCache();
    setPreviewMode("exact");
    state.pageBusy = true;
    elements.previewButton.disabled = true;
    elements.previewButton.textContent = "Generating…";
    elements.previewStatus.textContent = state.pdfCache?.key === key ? "Rendering page…" : "Generating PDF…";
    updatePageControls();
    try {
      const blob = await requestPdf(payload);
      if (generation !== state.exactGeneration || key !== pdfKey()) return;
      let url = state.pageUrls.get(index);
      if (!url) {
        const response = await checkedFetch(`/api/pdf/page?index=${index}`, {
          method: "POST", headers: {"Content-Type": "application/pdf"}, body: blob,
        });
        const count = Number(response.headers.get("X-PDF-Page-Count"));
        const png = await response.blob();
        if (generation !== state.exactGeneration || key !== pdfKey()) return;
        state.pageCount = count;
        url = URL.createObjectURL(png);
        state.pageUrls.set(index, url);
        if (state.pageUrls.size > 5) {
          const oldest = state.pageUrls.keys().next().value;
          URL.revokeObjectURL(state.pageUrls.get(oldest));
          state.pageUrls.delete(oldest);
        }
      }
      elements.pdfPageImage.src = url;
      elements.pdfPageImage.hidden = false;
      state.pageIndex = index;
      if (state.previewMode === "exact") {
        setPreviewMode("exact");
        elements.previewStatus.textContent = "Exact PDF · ready to download";
      }
    } catch (error) {
      if (generation === state.exactGeneration) {
        showToast(error.message || "PDF preview unavailable.", true);
        await quickPreview();
      }
    } finally {
      state.pageBusy = false;
      elements.previewButton.disabled = !state.valid;
      elements.previewButton.textContent = "Generate PDF preview";
      updatePageControls();
    }
  }

  async function exportPdf() {
    if (state.exportBusy || !state.valid) return;
    const payload = buildPayload();
    const key = pdfKey(payload);
    state.exportBusy = true;
    [elements.exportButton, elements.mobileExportButton].forEach(button => { button.classList.add("loading"); button.disabled = true; });
    try {
      const blob = await requestPdf(payload);
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = payload.file_name;
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.setTimeout(() => URL.revokeObjectURL(url), 60_000);
      if (key === pdfKey()) {
        try { saveToLibrary(true); } catch (_) { /* storage must not block export */ }
      }
      showToast("PDF exported successfully.");
    } catch (error) {
      showToast(error.message || "The PDF could not be exported.", true);
    } finally {
      state.exportBusy = false;
      [elements.exportButton, elements.mobileExportButton].forEach(button => { button.classList.remove("loading"); button.disabled = !state.valid; });
    }
  }

  function showToast(message, isError = false) {
    window.clearTimeout(state.toastTimer);
    elements.toastText.textContent = message;
    elements.toast.classList.toggle("error", isError);
    elements.toast.hidden = false;
    state.toastTimer = window.setTimeout(() => {
      elements.toast.hidden = true;
    }, 3600);
  }

  function readLibrary() {
    try {
      const parsed = JSON.parse(localStorage.getItem(STORAGE_KEYS.library) || "[]");
      return Array.isArray(parsed) ? parsed : [];
    } catch (_) {
      return [];
    }
  }

  function writeLibrary(items) {
    localStorage.setItem(STORAGE_KEYS.library, JSON.stringify(items.slice(0, MAX_LIBRARY_ITEMS)));
  }

  function saveToLibrary(silent = false) {
    if (!state.valid) {
      if (!silent) showToast("Fix the JSON before saving it.", true);
      return;
    }
    if (state.stats.bytes > MAX_LIBRARY_ITEM_BYTES) {
      if (!silent) showToast("This JSON is too large for the local library. You can still export it.", true);
      return;
    }

    const items = readLibrary();
    const fileName = ensurePdfExtension(elements.fileName.value);
    const entry = {
      id: `${Date.now()}-${Math.random().toString(16).slice(2)}`,
      createdAt: new Date().toISOString(),
      fileName,
      jsonText: elements.jsonInput.value,
      settings: buildSettingsSnapshot(),
      bytes: state.stats.bytes,
    };
    items.unshift(entry);
    try { writeLibrary(items); } catch (_) { if (!silent) showToast("Browser storage is full.", true); return; }
    if (!silent) {
      renderLibrary();
      showToast("Document saved to your local library.");
    }
  }

  function renderLibrary() {
    const items = readLibrary();
    elements.libraryList.replaceChildren();

    if (!items.length) {
      const empty = document.createElement("div");
      empty.className = "library-empty";
      empty.innerHTML = `
        <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 5.5A2.5 2.5 0 0 1 6.5 3H20v16H6.5A2.5 2.5 0 0 0 4 21.5v-16Zm0 0V19a2 2 0 0 1 2-2h14" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/></svg>
        <strong>No saved documents yet</strong>
        <span>Save a valid JSON document to reopen it later.</span>`;
      elements.libraryList.appendChild(empty);
      return;
    }

    items.forEach((entry) => {
      const row = document.createElement("article");
      row.className = "library-item";

      const icon = document.createElement("div");
      icon.className = "library-item-icon";
      icon.textContent = "JSON";

      const copy = document.createElement("div");
      copy.className = "library-item-copy";
      const title = document.createElement("strong");
      title.textContent = entry.fileName || "json-document.pdf";
      const meta = document.createElement("span");
      const date = new Date(entry.createdAt);
      meta.textContent = `${Number.isNaN(date.getTime()) ? "Saved" : date.toLocaleString()} - ${formatBytes(entry.bytes || 0)}`;
      copy.append(title, meta);

      const actions = document.createElement("div");
      actions.className = "library-item-actions";
      const openButton = document.createElement("button");
      openButton.className = "library-action";
      openButton.type = "button";
      openButton.textContent = "Open";
      openButton.addEventListener("click", () => loadLibraryEntry(entry));
      const deleteButton = document.createElement("button");
      deleteButton.className = "library-action delete";
      deleteButton.type = "button";
      deleteButton.textContent = "Delete";
      deleteButton.addEventListener("click", () => deleteLibraryEntry(entry.id));
      actions.append(openButton, deleteButton);

      row.append(icon, copy, actions);
      elements.libraryList.appendChild(row);
    });
  }

  function openLibrary() {
    renderLibrary();
    elements.libraryModal.hidden = false;
    document.body.style.overflow = "hidden";
  }

  function closeLibrary() {
    elements.libraryModal.hidden = true;
    document.body.style.overflow = "";
  }

  function loadLibraryEntry(entry) {
    elements.jsonInput.value = entry.jsonText || "";
    applySettingsSnapshot(entry.settings || {});
    updateValidation();
    closeLibrary();
    showStep("input-section");
    showToast("Saved document opened.");
  }

  function deleteLibraryEntry(id) {
    writeLibrary(readLibrary().filter((entry) => entry.id !== id));
    renderLibrary();
    showToast("Saved document deleted.");
  }

  function scheduleDraftSave() {
    window.clearTimeout(state.draftTimer);
    state.draftTimer = window.setTimeout(() => {
      const text = elements.jsonInput.value;
      if (new TextEncoder().encode(text).length > MAX_LIBRARY_ITEM_BYTES) return;
      const draft = { jsonText: text, settings: buildSettingsSnapshot() };
      try { localStorage.setItem(STORAGE_KEYS.draft, JSON.stringify(draft)); } catch (_) {}
    }, 500);
  }

  function loadDraft() {
    try {
      const draft = JSON.parse(localStorage.getItem(STORAGE_KEYS.draft) || "null");
      if (draft && typeof draft === "object") {
        elements.jsonInput.value = typeof draft.jsonText === "string" ? draft.jsonText : SAMPLE_JSON;
        applySettingsSnapshot(draft.settings || {});
        return;
      }
    } catch (_) {
      // Fall back to the built-in sample.
    }
    elements.jsonInput.value = SAMPLE_JSON;
    applySettingsSnapshot();
  }

  function loadFile(file) {
    if (!file) return;
    if (file.size > 5_000_000) {
      showToast("Choose a JSON file smaller than 5 MB.", true);
      return;
    }
    const reader = new FileReader();
    reader.onload = () => {
      elements.jsonInput.value = String(reader.result || "");
      updateValidation();
      elements.jsonInput.focus();
      showToast(`${file.name} imported.`);
    };
    reader.onerror = () => showToast("The file could not be read.", true);
    reader.readAsText(file, "utf-8");
  }

  function formatJson(spaces) {
    if (!state.valid) {
      showToast("Fix the JSON before formatting it.", true);
      return;
    }
    elements.jsonInput.value = JSON.stringify(state.parsed, null, spaces);
    updateValidation();
  }

  function setTheme(theme) {
    document.documentElement.dataset.theme = theme;
    localStorage.setItem(STORAGE_KEYS.theme, theme);
    applyAccentColor(state.accentColor);
  }

  function wireSegmentControl(selector, stateKey) {
    const container = $(selector);
    container.addEventListener("click", (event) => {
      const button = event.target.closest(".segment[data-value]");
      if (!button) return;
      state[stateKey] = button.dataset.value;
      setSegmentValue(container, state[stateKey]);
      updateSummary();
      scheduleDraftSave();
    });
  }

  function showStep(id) {
    if (!["input-section", "settings-section", "preview-section"].includes(id)) return;
    state.step = id;
    ["input-section", "settings-section", "preview-section"].forEach(section => {
      document.getElementById(section).hidden = section !== id;
    });
    $(".export-sidebar").hidden = id !== "preview-section";
    $(".workspace-layout").classList.toggle("preview-active", id === "preview-section");
    $$('[data-scroll-target]').forEach(button => {
      const active = button.dataset.scrollTarget === id;
      if (button.classList.contains("step-chip") || button.closest(".mobile-nav")) {
        button.classList.toggle("active", active);
        if (active) button.setAttribute("aria-current", "step");
        else button.removeAttribute("aria-current");
      }
    });
    if (id === "input-section") requestAnimationFrame(renderGutter);
    if (id === "preview-section") {
      if (state.pdfCache?.key !== pdfKey()) clearPageCache();
      quickPreview();
    } else {
      state.exactGeneration++;
      state.quickGeneration++;
      state.quickRequest?.abort();
    }
    window.scrollTo({top: 0, behavior: "instant"});
  }

  function wireNavigation() {
    $$('[data-scroll-target]').forEach(button => button.addEventListener("click", () => showStep(button.dataset.scrollTarget)));
  }

  function bindEvents() {
    let validationTimer;
    elements.jsonInput.addEventListener("input", () => {
      state.valid = false;
      setValidationState(false, "Checking JSON…");
      clearTimeout(validationTimer);
      validationTimer = setTimeout(updateValidation, 180);
    });
    elements.jsonInput.addEventListener("scroll", renderGutter);
    window.addEventListener("resize", renderGutter);
    elements.jsonInput.addEventListener("keydown", (event) => {
      if (event.key !== "Tab") return;
      event.preventDefault();
      const start = elements.jsonInput.selectionStart;
      const end = elements.jsonInput.selectionEnd;
      const value = elements.jsonInput.value;
      elements.jsonInput.value = `${value.slice(0, start)}  ${value.slice(end)}`;
      elements.jsonInput.selectionStart = elements.jsonInput.selectionEnd = start + 2;
      updateValidation();
    });

    $("#sampleButton").addEventListener("click", () => {
      elements.jsonInput.value = SAMPLE_JSON;
      elements.documentTitle.value = "Arabic JSON Report";
      elements.fileName.value = "arabic-json-report.pdf";
      updateValidation();
      showToast("Arabic sample loaded.");
    });

    $("#tableSampleButton").addEventListener("click", () => {
      const rows = [
        {
          "KPI": "BMI - Actuals",
          "Total PCAT": "Yes",
          "Business Group": "Yes",
          "Category": "Yes",
          "Sector": "Yes",
          "Segment": "Yes",
          "Other Attributes": "Yes",
          "CCBT": "Yes",
          "Brand": "Yes",
          "Sub Brand": "Yes",
          "Brand Variant": "No"
        },
        {
          "KPI": "BMI - Forecast",
          "Total PCAT": "Yes",
          "Business Group": "Yes",
          "Category": "Yes",
          "Sector": "Yes",
          "Segment": "Yes",
          "Other Attributes": "Yes",
          "CCBT": "Yes",
          "Brand": "Yes",
          "Sub Brand": "Yes",
          "Brand Variant": "No"
        },
        {
          "KPI": "BMI % - Actuals",
          "Total PCAT": "Yes",
          "Business Group": "Yes",
          "Category": "Yes",
          "Sector": "Yes",
          "Segment": "Yes",
          "Other Attributes": "Yes",
          "CCBT": "Yes",
          "Brand": "Yes",
          "Sub Brand": "Yes",
          "Brand Variant": "No"
        },
        {
          "KPI": "BMI % - Forecast",
          "Total PCAT": "Yes",
          "Business Group": "Yes",
          "Category": "Yes",
          "Sector": "Yes",
          "Segment": "Yes",
          "Other Attributes": "Yes",
          "CCBT": "Yes",
          "Brand": "Yes",
          "Sub Brand": "Yes",
          "Brand Variant": "No"
        },
        {
          "KPI": "Turnover - Actuals",
          "Total PCAT": "Yes",
          "Business Group": "Yes",
          "Category": "Yes",
          "Sector": "Yes",
          "Segment": "Yes",
          "Other Attributes": "Yes",
          "CCBT": "Yes",
          "Brand": "Yes",
          "Sub Brand": "Yes",
          "Brand Variant": "Yes"
        },
        {
          "KPI": "Turnover - Forecast",
          "Total PCAT": "Yes",
          "Business Group": "Yes",
          "Category": "Yes",
          "Sector": "Yes",
          "Segment": "Yes",
          "Other Attributes": "Yes",
          "CCBT": "Yes",
          "Brand": "Yes",
          "Sub Brand": "Yes",
          "Brand Variant": "Yes"
        },
        {
          "KPI": "UVG% - Actuals",
          "Total PCAT": "Yes",
          "Business Group": "Yes",
          "Category": "Yes",
          "Sector": "Yes",
          "Segment": "Yes",
          "Other Attributes": "Yes",
          "CCBT": "Yes",
          "Brand": "Yes",
          "Sub Brand": "Yes",
          "Brand Variant": "Yes"
        },
        {
          "KPI": "UVG% - Forecast",
          "Total PCAT": "Yes",
          "Business Group": "Yes",
          "Category": "Yes",
          "Sector": "Yes",
          "Segment": "Yes",
          "Other Attributes": "Yes",
          "CCBT": "Yes",
          "Brand": "Yes",
          "Sub Brand": "Yes",
          "Brand Variant": "Yes"
        },
        {
          "KPI": "USG% - Actuals",
          "Total PCAT": "Yes",
          "Business Group": "Yes",
          "Category": "Yes",
          "Sector": "Yes",
          "Segment": "Yes",
          "Other Attributes": "Yes",
          "CCBT": "Yes",
          "Brand": "Yes",
          "Sub Brand": "Yes",
          "Brand Variant": "Yes"
        },
        {
          "KPI": "USG% - Forecast",
          "Total PCAT": "Yes",
          "Business Group": "Yes",
          "Category": "Yes",
          "Sector": "Yes",
          "Segment": "Yes",
          "Other Attributes": "Yes",
          "CCBT": "No",
          "Brand": "Yes",
          "Sub Brand": "Yes",
          "Brand Variant": "Yes"
        },
        {
          "KPI": "UOM - Actuals",
          "Total PCAT": "Yes",
          "Business Group": "Yes",
          "Category": "Yes",
          "Sector": "Yes",
          "Segment": "Yes",
          "Other Attributes": "Yes",
          "CCBT": "No",
          "Brand": "No",
          "Sub Brand": "No",
          "Brand Variant": "No"
        },
        {
          "KPI": "UOM - Forecast",
          "Total PCAT": "Yes",
          "Business Group": "Yes",
          "Category": "Yes",
          "Sector": "Yes",
          "Segment": "Yes",
          "Other Attributes": "Yes",
          "CCBT": "No",
          "Brand": "No",
          "Sub Brand": "No",
          "Brand Variant": "No"
        },
        {
          "KPI": "UPG% - Actuals",
          "Total PCAT": "Yes",
          "Business Group": "Yes",
          "Category": "Yes",
          "Sector": "Yes",
          "Segment": "Yes",
          "Other Attributes": "Yes",
          "CCBT": "Yes",
          "Brand": "Yes",
          "Sub Brand": "Yes",
          "Brand Variant": "Yes"
        },
        {
          "KPI": "UPG% - Forecast",
          "Total PCAT": "Yes",
          "Business Group": "Yes",
          "Category": "Yes",
          "Sector": "Yes",
          "Segment": "Yes",
          "Other Attributes": "Yes",
          "CCBT": "No",
          "Brand": "No",
          "Sub Brand": "No",
          "Brand Variant": "No"
        },
        {
          "KPI": "GM% - Actuals",
          "Total PCAT": "Yes",
          "Business Group": "Yes",
          "Category": "Yes",
          "Sector": "Yes",
          "Segment": "Yes",
          "Other Attributes": "Yes",
          "CCBT": "Yes",
          "Brand": "Yes",
          "Sub Brand": "Yes",
          "Brand Variant": "Yes"
        },
        {
          "KPI": "GM% - Forecast",
          "Total PCAT": "Yes",
          "Business Group": "Yes",
          "Category": "Yes",
          "Sector": "Yes",
          "Segment": "Yes",
          "Other Attributes": "Yes",
          "CCBT": "Yes",
          "Brand": "Yes",
          "Sub Brand": "Yes",
          "Brand Variant": "Yes"
        },
        {
          "KPI": "Overheads% - Actuals",
          "Total PCAT": "Yes",
          "Business Group": "Yes",
          "Category": "Yes",
          "Sector": "Yes",
          "Segment": "Yes",
          "Other Attributes": "Yes",
          "CCBT": "No",
          "Brand": "No",
          "Sub Brand": "No",
          "Brand Variant": "No"
        },
        {
          "KPI": "Overheads% - Forecast",
          "Total PCAT": "Yes",
          "Business Group": "Yes",
          "Category": "Yes",
          "Sector": "Yes",
          "Segment": "Yes",
          "Other Attributes": "Yes",
          "CCBT": "No",
          "Brand": "No",
          "Sub Brand": "No",
          "Brand Variant": "No"
        },
        {
          "KPI": "PBO% - Actuals",
          "Total PCAT": "Yes",
          "Business Group": "Yes",
          "Category": "Yes",
          "Sector": "Yes",
          "Segment": "Yes",
          "Other Attributes": "Yes",
          "CCBT": "Yes",
          "Brand": "Yes",
          "Sub Brand": "Yes",
          "Brand Variant": "No"
        },
        {
          "KPI": "PBO% - Forecast",
          "Total PCAT": "Yes",
          "Business Group": "Yes",
          "Category": "Yes",
          "Sector": "Yes",
          "Segment": "Yes",
          "Other Attributes": "Yes",
          "CCBT": "Yes",
          "Brand": "Yes",
          "Sub Brand": "Yes",
          "Brand Variant": "No"
        },
        {
          "KPI": "UOP - Actuals",
          "Total PCAT": "Yes",
          "Business Group": "Yes",
          "Category": "Yes",
          "Sector": "Yes",
          "Segment": "Yes",
          "Other Attributes": "Yes",
          "CCBT": "No",
          "Brand": "No",
          "Sub Brand": "No",
          "Brand Variant": "No"
        },
        {
          "KPI": "UOP - Forecast",
          "Total PCAT": "Yes",
          "Business Group": "Yes",
          "Category": "Yes",
          "Sector": "Yes",
          "Segment": "Yes",
          "Other Attributes": "Yes",
          "CCBT": "No",
          "Brand": "No",
          "Sub Brand": "No",
          "Brand Variant": "No"
        },
        {
          "KPI": "TTS%TO - Actuals",
          "Total PCAT": "Yes",
          "Business Group": "Yes",
          "Category": "Yes",
          "Sector": "Yes",
          "Segment": "Yes",
          "Other Attributes": "Yes",
          "CCBT": "Yes",
          "Brand": "Yes",
          "Sub Brand": "Yes",
          "Brand Variant": "Yes"
        }
      ];
      elements.jsonInput.value = JSON.stringify(rows, null, 2);
      elements.documentTitle.value = "KPI availability matrix";
      elements.timestampToggle.checked = false;
      elements.zebraRows.checked = false;
      elements.documentSubtitle.value = "";
      elements.headerText.value = "";
      elements.footerText.value = "Illustrative table sample";
      elements.watermarkText.value = "";
      state.direction = "ltr"; setSegmentValue($("#direction"), state.direction);
      elements.fileName.value = "kpi-availability.pdf";
      setLayout("table");
      state.pageSize = "A4"; setSegmentValue($("#pageSize"), state.pageSize);
      state.orientation = "landscape"; setSegmentValue($("#orientation"), state.orientation);
      elements.fontSize.value = "9"; updateRange(elements.fontSize, elements.fontSizeValue, "pt", "fontSize");
      elements.marginSize.value = "10"; updateRange(elements.marginSize, elements.marginValue, "mm", "marginMm");
      updateValidation();
      showToast("Spreadsheet sample loaded.");
    });

    $("#clearButton").addEventListener("click", () => {
      elements.jsonInput.value = "";
      updateValidation();
      elements.jsonInput.focus();
    });

    $("#formatButton").addEventListener("click", () => formatJson(2));
    $("#minifyButton").addEventListener("click", () => formatJson(0));
    $("#pasteTab").addEventListener("click", () => elements.jsonInput.focus());
    $("#uploadButton").addEventListener("click", () => elements.fileInput.click());
    elements.fileInput.addEventListener("change", () => {
      loadFile(elements.fileInput.files[0]);
      elements.fileInput.value = "";
    });

    ["dragenter", "dragover"].forEach((eventName) => {
      elements.dropZone.addEventListener(eventName, (event) => {
        event.preventDefault();
        elements.dropZone.classList.add("dragging");
      });
    });
    ["dragleave", "drop"].forEach((eventName) => {
      elements.dropZone.addEventListener(eventName, (event) => {
        event.preventDefault();
        elements.dropZone.classList.remove("dragging");
      });
    });
    elements.dropZone.addEventListener("drop", (event) => loadFile(event.dataTransfer.files[0]));

    $("#layoutPicker").addEventListener("click", (event) => {
      const button = event.target.closest(".layout-option[data-value]");
      if (button) {
        const wasTable = state.layout === "table";
        setLayout(button.dataset.value);
        if (!wasTable && state.layout === "table") {
          state.orientation = "landscape";
          setSegmentValue($("#orientation"), state.orientation);
          updateSummary(); scheduleDraftSave();
        }
      }
    });
    wireSegmentControl("#pageSize", "pageSize");
    wireSegmentControl("#orientation", "orientation");
    wireSegmentControl("#direction", "direction");

    $("#colorOptions").addEventListener("click", (event) => {
      const button = event.target.closest(".color-swatch[data-value]");
      if (button) applyAccentColor(button.dataset.value);
    });
    elements.customColor.addEventListener("input", () => applyAccentColor(elements.customColor.value));

    elements.fontSize.addEventListener("input", () => {
      updateRange(elements.fontSize, elements.fontSizeValue, "pt", "fontSize");
    });
    elements.marginSize.addEventListener("input", () => {
      updateRange(elements.marginSize, elements.marginValue, "mm", "marginMm");
    });

    [
      elements.documentTitle,
      elements.documentSubtitle,
      elements.headerText,
      elements.footerText,
      elements.watermarkText,
      elements.fileName,
    ].forEach((input) => input.addEventListener("input", () => {
      updateSummary();
      scheduleDraftSave();
    }));
    [elements.pageNumbers, elements.timestampToggle, elements.zebraRows].forEach((input) => {
      input.addEventListener("change", scheduleDraftSave);
    });

    elements.previewButton.addEventListener("click", () => generatePreview(0));
    $("#exactPreviewTab").addEventListener("click", () => generatePreview(0));
    $("#quickPreviewTab").addEventListener("click", quickPreview);
    $("#prevPage").addEventListener("click", () => generatePreview(state.pageIndex - 1));
    $("#nextPage").addEventListener("click", () => generatePreview(state.pageIndex + 1));
    $("#zoomPage").addEventListener("click", () => {
      const zoomed = elements.exactPreview.classList.toggle("zoomed");
      $("#zoomPage").textContent = zoomed ? "Fit page" : "Zoom in";
      $("#zoomPage").setAttribute("aria-pressed", String(zoomed));
    });
    elements.exportButton.addEventListener("click", exportPdf);
    elements.mobileExportButton.addEventListener("click", exportPdf);
    elements.saveButton.addEventListener("click", () => saveToLibrary(false));

    $("#themeButton").addEventListener("click", () => {
      const next = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
      setTheme(next);
    });

    $("#libraryButton").addEventListener("click", openLibrary);
    $("#mobileLibraryButton").addEventListener("click", openLibrary);
    $("#closeLibraryButton").addEventListener("click", closeLibrary);
    elements.libraryModal.addEventListener("click", (event) => {
      if (event.target === elements.libraryModal) closeLibrary();
    });
    document.addEventListener("keydown", (event) => {
      if (event.key === "Escape" && !elements.libraryModal.hidden) closeLibrary();
    });

    window.addEventListener("beforeunload", () => {
      clearPageCache();
    });

    wireNavigation();
  }

  function init() {
    const preferredTheme = localStorage.getItem(STORAGE_KEYS.theme)
      || (window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light");
    document.documentElement.dataset.theme = preferredTheme;
    bindEvents();
    loadDraft();
    updateValidation();
    updateRange(elements.fontSize, elements.fontSizeValue, "pt", "fontSize");
    updateRange(elements.marginSize, elements.marginValue, "mm", "marginMm");
    showStep("input-section");
  }

  init();
})();
