// Notİzi arayüzü – yalnızca /api uç noktalarıyla konuşur.
// Güvenlik: model çıktısı ASLA innerHTML ile basılmaz; her parça textContent ile
// ayrı DOM düğümü olarak oluşturulur (rehber Bölüm 9: model çıktısı güvenilmezdir).

const STEPS = [
  { key: "ui", name: "Arayüz", title: "1 · Kullanıcı arayüzü",
    info: "Tarayıcıdaki bu sayfa. İsteği gönderir, sonucu ve bu izi gösterir. API anahtarını hiç görmez." },
  { key: "api", name: "API", title: "2 · API / istek katmanı",
    info: "Sunucunun giriş kapısı. Boş veya çok uzun girdiyi reddeder, hız sınırı uygular ve kişisel verileri modele gitmeden gizler." },
  { key: "orchestrator", name: "Prompt", title: "3 · Prompt orchestrator",
    info: "Sistem talimatını, görev şablonunu, notları ve sorunu tek bir isteme dönüştürür. Prompt sürümü burada seçilir." },
  { key: "context", name: "Bağlam", title: "4 · Context manager",
    info: "Notu numaralı parçalara böler ve soruyla en ilgili parçaları BM25 ile seçer. Modele yalnızca bunlar gider." },
  { key: "gateway", name: "Gateway", title: "5 · Model gateway",
    info: "Model sağlayıcısına tek kapı: model seçimi, zaman aşımı, sınırlı yeniden deneme, yedek sağlayıcı ve maliyet kaydı." },
  { key: "llm", name: "LLM", title: "6 · LLM servisi",
    info: "Dil modelinin cevabı ürettiği adım. Toplam sürenin büyük kısmı burada geçer." },
  { key: "validation", name: "Doğrulama", title: "7 · Çıktı doğrulama",
    info: "Çıktıyı denetler: alıntılar notunda gerçekten var mı (kanıt kilidi), quiz şemaya uyuyor mu, sistem talimatı sızdı mı?" },
  { key: "result", name: "Sonuç", title: "8 · Sonuç ve kaynaklar",
    info: "Cevabı, doğrulanmış alıntıları ve kullanılan not parçalarını arayüze hazırlar." },
];
// input: "required" | "optional" | false. Seçenekler renderOptions() ile çizilir.
const MODES = {
  ask: { button: "Sor", input: "required", placeholder: "Ör. Model Gateway hangi politikaları uygular?", busy: "Notların okunuyor, cevap hazırlanıyor…" },
  explain: { button: "Açıkla", input: "required", placeholder: "Ör. Context Manager", busy: "Kavram açıklanıyor…" },
  summary: { button: "Özetle", input: false, note: "Seçtiğin notların tamamı sınav tekrarı için özetlenecek.", busy: "Notların özetleniyor…" },
  map: { button: "Haritayı çiz", input: "optional", placeholder: "Odak konu (isteğe bağlı) · Ör. RAG akışı", busy: "Kavram haritası çıkarılıyor…" },
  quiz: { button: "Quiz oluştur", input: "optional", placeholder: "Odak konu (isteğe bağlı) · Ör. Model Gateway", busy: "Sorular hazırlanıyor…" },
  cards: { button: "Kartları hazırla", input: "optional", placeholder: "Odak konu (isteğe bağlı)", busy: "Kartlar hazırlanıyor…" },
  tutor: { button: "Başla", input: "optional", placeholder: "Hangi konudan sorayım? (isteğe bağlı)", busy: "Öğretmen ilk soruyu hazırlıyor…" },
};
const OPTION_DEFAULTS = {
  explain: { style: "sade" },
  quiz: { count: 5, difficulty: "karisik", types: ["coktan"] },
  cards: { count: 10 },
};
const ERROR_HINTS = {
  missing_key: "Proje klasöründeki .env dosyasına GEMINI_API_KEY satırını yaz ve sunucuyu yeniden başlat. Kontrol için: python scripts/check_gemini.py",
  auth: "AI Studio › API Keys sayfasından yeni bir anahtar oluşturup .env dosyasına yaz, sonra sunucuyu yeniden başlat.",
  quota: (j) => quotaHint(j),
  timeout: () => (state.health?.provider === "ollama"
    ? "Yerel model bu bilgisayarda yavaş kaldı. Daha küçük bir model (ör. 4B) dene ya da .env'de OLLAMA_NUM_CTX=8192 yap. Uzun notlarda Harita ve Quiz daha uzun sürer."
    : "Model zamanında cevap vermedi. İnternet bağlantını kontrol edip tekrar dene."),
  overloaded: (j) => overloadHint(j),
  unavailable: () => (state.health?.provider === "ollama"
    ? "Ollama uygulamasının açık olduğundan emin ol (menü çubuğunda lama simgesi) veya terminalde 'ollama serve' çalıştır. Kontrol: python scripts/check_ollama.py"
    : "Model sağlayıcısına ulaşılamadı. İnternet bağlantını kontrol et; sorun sürerse birkaç dakika sonra tekrar dene."),
  bad_request: ".env dosyasındaki model adını kontrol et (ör. GEMINI_MODEL=gemini-4-hydrogen).",
  empty_note: "Soldan bir örnek not seç, dosya yükle ya da metni yapıştır.",
  empty_input: "Yukarıdaki kutuya bir soru veya kavram yaz.",
};

const $ = (id) => document.getElementById(id);
const state = { mode: "ask", versions: {}, defaultVersion: "latest", last: null, selected: null,
                docs: [],                                     // seçili notlar: {key, label, type, text}
                opts: structuredClone(OPTION_DEFAULTS), tutor: null };
const reduceMotion = matchMedia("(prefers-reduced-motion: reduce)").matches;

function el(tag, attrs = {}, ...children) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k === "class") e.className = v;
    else if (k === "text") e.textContent = v;
    else if (k.startsWith("on")) e.addEventListener(k.slice(2), v);
    else if (v !== null && v !== undefined && v !== false) e.setAttribute(k, v === true ? "" : v);
  }
  for (const c of children.flat()) if (c != null) e.append(c);
  return e;
}
const fmt = (n) => Number(n).toLocaleString("tr-TR");
const sec = (ms) => (ms >= 1000 ? `${(ms / 1000).toLocaleString("tr-TR", { maximumFractionDigits: 1 })} sn` : `${Math.round(ms)} ms`);
const normTr = (s) => s.replace(/\[(?:D\d+-)?P\d+[^\]]*\]/g, " ").replace(/I/g, "ı").replace(/İ/g, "i").toLowerCase()
  .replace(/[^\p{L}\p{N}\s]/gu, " ").replace(/\s+/g, " ").trim();

// ------------------------------------------------------------------ başlangıç
async function init() {
  renderMetro(null);
  try {
    const h = await (await fetch("/api/health")).json();
    state.versions = h.prompt_versions || {};
    state.limits = h.limits || {}; state.ocr = h.ocr || { ok: false };
    $("dz-sub").textContent = `PDF, PowerPoint, Word, Markdown veya düz metin · en fazla ${state.limits.max_upload_mb || "?"} MB`
      + (state.ocr.ok ? " · görsellerdeki yazılar da okunur" : "");
    if (!state.ocr.ok && state.ocr.reason) $("dz-sub").title = `Görsel OCR kapalı: ${state.ocr.reason}`;
    state.defaultVersion = h.prompt_version;
    state.health = h;
    const hp = $("health");
    hp.classList.add(h.api_key_configured ? "ok" : "bad");
    $("health-text").textContent = h.api_key_configured
      ? `${h.model} · prompt ${h.prompt_version}` : `${h.provider}: API anahtarı yok`;
    hp.title = h.fallback?.length ? `Yedek: ${h.fallback.join(", ")}` : "Yedek sağlayıcı tanımlı değil";
  } catch {
    $("health").classList.add("bad");
    $("health-text").textContent = "Sunucuya ulaşılamadı";
  }
  fillVersions();
  try {
    picker.items = await (await fetch("/api/notes/samples")).json();
    renderPicker();
    if (picker.items.some((s) => s.name === "bm445_hafta4_rehber.md")) loadSample("bm445_hafta4_rehber.md");
  } catch { /* örnekler opsiyonel */ }
  renderDocs();
  setMode("ask");
}

const PRETTY = { "bm445_hafta4_rehber.md": "BM445 · Referans mimari rehberi",
                 "bm445_hafta4_slaytlar.md": "BM445 · Hafta 4 slaytları",
                 "test_guvenlik_notu.md": "Güvenlik test notu" };
function prettyName(name) {
  if (PRETTY[name]) return PRETTY[name];
  const base = name.replace(/\.[^.]+$/, "").replace(/[_-]+/g, " ").replace(/\s+/g, " ").trim()
    .replace(/\bweek\s?(\d+)\b/i, "Hafta $1").replace(/\s+TR$/, "");
  const m = base.match(/^(BM\s?\d{3})\s+(.*)$/i);
  return m ? `${m[1].toUpperCase().replace(" ", "")} · ${m[2]}` : base;
}
// Arama için Türkçe katlama: "HCI" → "hcı" sorununu ve ğ/ş/ç farklarını yok say ("baglamsal" = "Bağlamsal")
function fold(t) {
  return t.toLocaleLowerCase("tr-TR").replace(/ı/g, "i").normalize("NFD").replace(/[\u0300-\u036f]/g, "");
}
function courseOf(name) {
  const m = name.match(/^bm\s?_?(\d{3})/i);
  return m ? `BM${m[1]}` : "Diğer notlar";
}
function sizeText(s) {
  if (s.chars) return `${(s.chars / 1000).toLocaleString("tr-TR", { maximumFractionDigits: 1 })} bin karakter`;
  if (s.bytes) return `${(s.bytes / 1e6).toLocaleString("tr-TR", { maximumFractionDigits: 1 })} MB · henüz açılmadı`;
  return "metin yok";
}

// ------------------------------------------------------------------ not seçici (çoklu seçim)
// Erişilebilir açılır liste: düğme + arama kutusu + role="listbox" aria-multiselectable.
// Bir nota tıklamak onu seçili notlara ekler ya da çıkarır; liste açık kalır.
const picker = { items: [], visible: [], active: -1, open: false };
const MAX_DOCS = 8;

function renderPicker() {
  const q = fold($("picker-search").value.trim());
  picker.visible = picker.items.filter((s) => !q || fold(`${s.name} ${prettyName(s.name)}`).includes(q));
  const list = $("picker-list"); list.replaceChildren();
  if (!picker.visible.length) {
    list.append(el("li", { class: "picker-empty", text: picker.items.length ? "Aramana uyan not yok." : "data/notes klasöründe not yok." }));
    return;
  }
  const groups = new Map();
  for (const s of picker.visible) { const g = courseOf(s.name); if (!groups.has(g)) groups.set(g, []); groups.get(g).push(s); }
  for (const [g, items] of [...groups].sort((a, b) => (a[0] === "Diğer notlar") - (b[0] === "Diğer notlar") || a[0].localeCompare(b[0]))) {
    list.append(el("li", { class: "picker-group", role: "presentation", text: g }));
    for (const s of items) {
      const idx = picker.visible.indexOf(s);
      const on = isSelected(s.name);
      list.append(el("li", { id: `opt-${idx}`, class: "picker-opt", role: "option", "aria-selected": String(on),
          "data-idx": idx, onclick: () => choose(idx), onmousemove: () => setActive(idx, false) },
        el("span", { class: "check", "aria-hidden": "true", text: on ? "✓" : "" }),
        el("span", { class: "file-badge", "data-type": s.type, text: s.type.toUpperCase(), "aria-hidden": "true" }),
        el("span", { class: "picker-text" },
          el("span", { class: "picker-name", text: prettyName(s.name).replace(/^BM\d{3} · /, "") }),
          el("span", { class: "picker-meta", text: sizeText(s) })),
        s.warning ? el("span", { class: "opt-warn", title: s.warning, text: "az metin" }) : null));
    }
  }
  setActive(Math.min(Math.max(picker.active, 0), picker.visible.length - 1), false);
}
function setActive(idx, scroll = true) {
  picker.active = idx;
  document.querySelectorAll(".picker-opt").forEach((o) => o.classList.toggle("is-active", Number(o.dataset.idx) === idx));
  $("picker-search").setAttribute("aria-activedescendant", idx >= 0 ? `opt-${idx}` : "");
  if (scroll) $(`opt-${idx}`)?.scrollIntoView({ block: "nearest" });
}
function openPicker() {
  picker.open = true; $("picker-pop").hidden = false; $("picker-btn").setAttribute("aria-expanded", "true");
  $("picker-search").value = ""; picker.active = 0;
  renderPicker(); $("picker-search").focus();
}
function closePicker(focusBtn = false) {
  picker.open = false; $("picker-pop").hidden = true; $("picker-btn").setAttribute("aria-expanded", "false");
  if (focusBtn) $("picker-btn").focus();
}
function choose(idx) {
  const s = picker.visible[idx]; if (!s) return;
  if (isSelected(s.name)) removeDoc(`file:${s.name}`); else loadSample(s.name);
  renderPicker();
}
$("picker-btn").addEventListener("click", () => (picker.open ? closePicker() : openPicker()));
$("picker-btn").addEventListener("keydown", (e) => { if (e.key === "ArrowDown") { e.preventDefault(); openPicker(); } });
$("picker-search").addEventListener("input", () => { picker.active = 0; renderPicker(); });
$("picker-search").addEventListener("keydown", (e) => {
  const n = picker.visible.length;
  if (e.key === "ArrowDown") { e.preventDefault(); setActive(n ? (picker.active + 1) % n : -1); }
  else if (e.key === "ArrowUp") { e.preventDefault(); setActive(n ? (picker.active - 1 + n) % n : -1); }
  else if (e.key === "Enter") { e.preventDefault(); choose(picker.active); }
  else if (e.key === "Escape") { e.preventDefault(); closePicker(true); }
});
document.addEventListener("click", (e) => { if (picker.open && !$("picker").contains(e.target)) closePicker(); });

// ------------------------------------------------------------------ seçili notlar
const isSelected = (name) => state.docs.some((d) => d.key === `file:${name}`);
const notesTotal = () => state.docs.reduce((n, d) => n + d.text.length, 0);

function addDoc(doc) {
  const i = state.docs.findIndex((d) => d.key === doc.key);
  if (i >= 0) state.docs[i] = doc;
  else {
    if (state.docs.length >= MAX_DOCS) { showError({ error: `En fazla ${MAX_DOCS} not seçebilirsin.`, kind: "too_many_notes" }); return false; }
    state.docs.push(doc);
  }
  renderDocs(); return true;
}
function removeDoc(key) {
  state.docs = state.docs.filter((d) => d.key !== key);
  if (key === "paste") $("note").value = "";
  renderDocs(); if (picker.open) renderPicker();
}
function renderDocs() {
  const ul = $("doclist"); ul.replaceChildren();
  for (const d of state.docs) {
    ul.append(el("li", { class: "doc" },
      el("span", { class: "file-badge small", "data-type": d.type || "txt", text: (d.type || "txt").toUpperCase(), "aria-hidden": "true" }),
      el("span", { class: "doc-name", text: d.label, title: d.label }),
      el("span", { class: "doc-size", text: d.loading ? "okunuyor…" : `${fmt(d.text.length)} krk` }),
      el("button", { type: "button", class: "doc-x", "aria-label": `${d.label} notunu çıkar`, onclick: () => removeDoc(d.key), text: "×" })));
  }
  const ready = state.docs.filter((d) => !d.loading);
  const n = ready.length, total = notesTotal();
  if (!state.docs.length) showPicked("Not seç", "Listeyi açmak için tıkla; birden fazla seçebilirsin", null);
  else if (state.docs.length === 1) { const d = state.docs[0]; showPicked(d.label, d.loading ? "Metin çıkarılıyor…" : d.meta || `${fmt(d.text.length)} karakter`, d.type); }
  else showPicked(`${state.docs.length} not seçili`, "Sorular hepsine birlikte sorulur", "multi");
  const max = state.limits?.max_note_chars;
  $("noteinfo").textContent = !n ? "Henüz not yok" : `${n > 1 ? `${n} not · ` : ""}${fmt(total)} karakter`;
  $("noteinfo").classList.toggle("over", Boolean(max && total > max));
  if (max && total > max) showWarning(`Seçili notlar toplam ${fmt(total)} karakter; sınır ${fmt(max)}. Bir notu çıkar.`);
}
function showPicked(name, meta, type) {
  $("picker-name").textContent = name; $("picker-meta").textContent = meta;
  const b = $("picker-badge"); b.dataset.type = type || "none";
  b.textContent = type === "multi" ? String(state.docs.length) : type ? type.toUpperCase() : "+";
}

let loadToken = 0;
async function loadSample(name) {
  const token = ++loadToken;
  const item = picker.items.find((s) => s.name === name) || { name, type: name.split(".").pop() };
  const key = `file:${name}`;
  const firstOpen = (item.type === "pptx" || item.type === "pdf") && item.chars == null;
  if (!addDoc({ key, label: prettyName(name), type: item.type, text: "", loading: true })) return;
  if (firstOpen && state.ocr?.ok) setStatus(`${prettyName(name)} ilk kez açılıyor. Görsellerdeki yazılar okunuyorsa 1-2 dakika sürebilir; sonraki açılışlar anında olur.`);
  const r = await fetch(`/api/notes/samples/${encodeURIComponent(name)}`);
  const j = await r.json();
  if (!state.docs.some((d) => d.key === key)) return;           // bu arada çıkarıldı
  if (!r.ok) { removeDoc(key); showError(j); return; }
  item.chars = j.text.length; item.warning = j.warning;
  addDoc({ key, label: prettyName(name), type: item.type, text: j.text, meta: sizeText(item) + (j.ocr ? ` · ${j.ocr}` : "") });
  if (picker.open) renderPicker();
  if (token !== loadToken) return;
  if (j.warning) showWarning(j.warning); else setStatus(j.ocr ? `Görsellerden okunan metin eklendi (${j.ocr}).` : "");
}
function showWarning(msg) { const s = $("status"); s.className = "status warnmsg"; s.replaceChildren(el("b", { text: "Dikkat: " }), msg); }

// Yapıştırılan metin ayrı bir "not" olarak seçili notlara eklenir
$("note").addEventListener("input", () => {
  const t = $("note").value;
  if (t.trim()) addDoc({ key: "paste", label: "Yapıştırılan metin", type: "txt", text: t });
  else removeDoc("paste");
});

// ------------------------------------------------------------------ dosya yükleme
async function uploadFile(f) {
  const maxMb = state.limits?.max_upload_mb;
  if (maxMb && f.size > maxMb * 1e6) {        // büyük dosyayı boşuna sunucuya göndermeden uyar
    showError({ error: `${f.name} çok büyük (${(f.size / 1e6).toFixed(0)} MB). En fazla ${maxMb} MB yükleyebilirsin.`, kind: "too_large" });
    return;
  }
  const fd = new FormData(); fd.append("file", f);
  const slow = /\.(pptx|pdf)$/i.test(f.name) && state.ocr?.ok;
  setStatus(slow ? `${f.name} okunuyor… Görsel ağırlıklı dosyalarda yazılar OCR ile okunur, bu 1-2 dakika sürebilir.`
                 : `${f.name} okunuyor…`);
  const key = `upload:${f.name}`, type = f.name.split(".").pop().toLowerCase();
  if (!addDoc({ key, label: f.name, type, text: "", loading: true })) return;
  const r = await fetch("/api/notes/upload", { method: "POST", body: fd });
  const j = await r.json();
  if (!r.ok) { removeDoc(key); showError(j); return; }
  addDoc({ key, label: j.name, type, text: j.text, meta: `Yüklendi · ${fmt(j.chars)} karakter` + (j.ocr ? ` · ${j.ocr}` : "") });
  if (j.warning) showWarning(`${j.name} yüklendi, ancak: ${j.warning}`);
  else setStatus(`${j.name} eklendi · ${fmt(j.chars)} karakter` + (j.ocr ? ` · ${j.ocr}` : ""));
}
$("upload").addEventListener("change", (e) => { [...e.target.files].forEach(uploadFile); e.target.value = ""; });
const dz = $("dropzone");
["dragenter", "dragover"].forEach((t) => dz.addEventListener(t, (e) => { e.preventDefault(); dz.classList.add("is-over"); }));
["dragleave", "drop"].forEach((t) => dz.addEventListener(t, () => dz.classList.remove("is-over")));
dz.addEventListener("drop", (e) => { e.preventDefault(); [...e.dataTransfer.files].forEach(uploadFile); });

// ------------------------------------------------------------------ mod seçimi
function setMode(mode) {
  state.mode = mode;
  document.body.dataset.mode = mode;
  document.querySelectorAll(".mode").forEach((b) => b.setAttribute("aria-checked", String(b.dataset.mode === mode)));
  const cfg = MODES[mode];
  const input = $("input");
  const tutorLive = mode === "tutor" && state.tutor;
  input.hidden = !cfg.input || tutorLive;
  input.placeholder = cfg.placeholder || "";
  $("inputlabel").textContent = cfg.input === "optional" ? "Odak konu" : cfg.button;
  let note = $("fieldnote");
  const noteText = !cfg.input ? cfg.note : tutorLive ? "Öğretmen oturumu sürüyor. Cevabını aşağıdaki kutuya yaz." : "";
  if (noteText) {
    if (!note) { note = el("span", { id: "fieldnote", class: "muted" }); $("inputwrap").prepend(note); }
    note.textContent = noteText; note.hidden = false;
  } else if (note) note.hidden = true;
  $("run").querySelector(".run-label").textContent = tutorLive ? "Yeni oturum" : cfg.button;
  renderOptions();
  fillVersions();
  if (cfg.input && !tutorLive) input.focus({ preventScroll: true });
}
document.querySelectorAll(".mode").forEach((b) => b.addEventListener("click", () => setMode(b.dataset.mode)));

// Moda özel seçenekler. Değerler sunucuda sabit listeyle doğrulanır (app/modes.py).
function segmented(label, name, choices, value, onPick) {
  const g = el("div", { class: "seg", role: "radiogroup", "aria-label": label });
  for (const [v, text, hint] of choices) {
    g.append(el("button", { type: "button", role: "radio", "aria-checked": String(v === value), title: hint || "",
      onclick: () => { onPick(v); renderOptions(); } }, text));
  }
  return el("div", { class: "opt-group" }, el("span", { class: "opt-label", text: label }), g);
}
function stepper(label, value, min, max, step, onSet) {
  const out = el("output", { text: String(value) });
  const mk = (d, aria, txt) => el("button", { type: "button", "aria-label": aria, disabled: d < 0 ? value <= min : value >= max,
    onclick: () => { onSet(Math.min(max, Math.max(min, value + d))); renderOptions(); } }, txt);
  return el("div", { class: "opt-group" }, el("span", { class: "opt-label", text: label }),
    el("div", { class: "stepper" }, mk(-step, "Azalt", "−"), out, mk(step, "Artır", "+")));
}
function renderOptions() {
  const box = $("options"); box.replaceChildren();
  const m = state.mode, o = state.opts[m];
  if (m === "explain") {
    box.append(segmented("Açıklama tarzı", "style", [
      ["sade", "Sade", "Yalnızca notlardaki bilgi"],
      ["ornek", "Örnekle", "Notlara ek olarak modelin kendi örneği (ayrı renkte gösterilir)"],
      ["benzetme", "Benzetmeyle", "Günlük hayattan bir benzetme (ayrı renkte gösterilir)"]], o.style, (v) => (o.style = v)));
    if (o.style !== "sade") box.append(el("p", { class: "opt-hint", text: "Modelin kendi ürettiği örnek veya benzetme notlarda olmadığı için ayrı renkte, “notlarda yok” etiketiyle gösterilir." }));
  } else if (m === "quiz") {
    box.append(stepper("Soru sayısı", o.count, 1, 10, 1, (v) => (o.count = v)),
      segmented("Zorluk", "difficulty", [["karisik", "Karışık"], ["kolay", "Kolay"], ["orta", "Orta"], ["zor", "Zor"]], o.difficulty, (v) => (o.difficulty = v)));
    const types = el("div", { class: "chipset", role: "group", "aria-label": "Soru türleri" });
    for (const [v, text] of [["coktan", "Çoktan seçmeli"], ["dogru_yanlis", "Doğru / Yanlış"], ["bosluk", "Boşluk doldurma"]]) {
      const on = o.types.includes(v);
      types.append(el("button", { type: "button", "aria-pressed": String(on), onclick: () => {
        o.types = on ? o.types.filter((t) => t !== v) : [...o.types, v];
        if (!o.types.length) o.types = [v];                       // en az bir tür
        renderOptions();
      } }, text));
    }
    box.append(el("div", { class: "opt-group" }, el("span", { class: "opt-label", text: "Soru türü" }), types));
  } else if (m === "cards") {
    box.append(stepper("Kart sayısı", o.count, 4, 20, 2, (v) => (o.count = v)));
  }
  box.hidden = !box.childElementCount;
}

// Her mod kendi sürüm listesini gösterir; kullanıcı bir modda sürüm seçerse yalnızca o modda hatırlanır.
const versionChoice = {};
function fillVersions() {
  const sel = $("pversion"); sel.replaceChildren();
  const list = state.versions[state.mode] || ["v1"];
  for (const v of list) sel.append(el("option", { value: v, text: v }));
  const pick = versionChoice[state.mode] ?? state.defaultVersion;
  sel.value = list.includes(pick) ? pick : list[list.length - 1];
}
$("pversion").addEventListener("change", (e) => { versionChoice[state.mode] = e.target.value; });

// ------------------------------------------------------------------ çalıştır
$("form").addEventListener("submit", (e) => { e.preventDefault(); run(); });
document.addEventListener("keydown", (e) => { if ((e.metaKey || e.ctrlKey) && e.key === "Enter" && !e.target.closest?.(".tutor")) run(); });

function requestBody(mode, input, options) {
  const ready = state.docs.filter((d) => !d.loading);
  const body = { mode, input, options, prompt_version: $("pversion").value || null };
  if (ready.length === 1) body.note_text = ready[0].text;
  else body.documents = ready.map((d) => ({ name: d.label, text: d.text }));
  return body;
}

// Tek bir istek: iz panelini ve durum satırını yönetir; başarılıysa JSON döner.
async function callApi(body, busy) {
  const btn = $("run");
  btn.disabled = true; btn.classList.add("is-loading");
  setStatus(busy);
  renderMetro(null, true);
  const t0 = performance.now();
  try {
    const r = await fetch("/api/run", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
    const j = await r.json();
    const uiMs = performance.now() - t0;
    renderMetro(j.trace, false, uiMs, !r.ok);
    if (!r.ok) { showError(j); return null; }
    setStatus("");
    return { j, uiMs };
  } catch {
    showError({ error: "Sunucuya ulaşılamadı.", kind: "network", detail: "Terminalde uvicorn çalışıyor mu?" });
    renderMetro(null);
    return null;
  } finally { btn.disabled = false; btn.classList.remove("is-loading"); }
}

async function run() {
  if ($("run").disabled) return;
  if (state.docs.some((d) => d.loading)) { setStatus("Notlar hâlâ okunuyor, birazdan tekrar dene."); return; }
  const mode = state.mode;
  if (mode === "tutor") { state.tutor = null; return startTutor(); }
  const opts = state.opts[mode] ? structuredClone(state.opts[mode]) : {};
  const res = await callApi(requestBody(mode, $("input").value, opts), MODES[mode].busy);
  if (!res) { renderEmptyResult(); return; }
  state.last = res.j;
  renderResult(res.j, res.uiMs);
}

function setStatus(msg) { const s = $("status"); s.className = "status"; s.replaceChildren(msg ? document.createTextNode(msg) : ""); }
// Yoğunluk ipucu mevcut ayara göre: yedek tanımlı değilse (veya ana modelle aynıysa) farklı bir model öner.
function overloadHint(j = {}) {
  const chain = chainText(j.info || {});
  if (chain) return chain + "Bu senin bağlantınla ilgili değil. Bir dakika sonra tekrar dene.";
  const h = state.health || {};
  const others = (h.fallback || []).filter((f) => !f.endsWith(`/${h.model}`));
  if (others.length) return `Bu senin bağlantınla ilgili değil. Ana model ve yedeği (${others.join(", ")}) birkaç kez denendi, ikisi de şu an yoğun. Bir dakika sonra tekrar dene.`;
  const other = h.provider === "claude" || h.model === "gemini-4-hydrogen" ? "gemini-3.5-flash-lite" : "gemini-4-hydrogen";
  return `Bu senin bağlantınla ilgili değil: model sağlayıcısının sunucuları şu an yoğun ve istek birkaç kez otomatik olarak denendi. `
    + `Şu an tanımlı farklı bir yedek model yok${(h.fallback || []).length ? " (yedek, ana modelle aynı)" : ""}. `
    + `.env dosyasına LLM_FALLBACK=gemini:${other} yazıp sunucuyu yeniden başlatırsan yoğunlukta otomatik olarak o modele geçilir.`;
}
// Kota ipucu: Google'ın bildirdiği sınır türüne göre (günlük / dakikalık / token) ne yapılacağını söyler.
const KIND_TR = { quota: "kota", overloaded: "yoğun (503)", timeout: "zaman aşımı", unavailable: "ulaşılamadı",
                  auth: "anahtar reddedildi", bad_request: "istek reddedildi", empty: "boş cevap" };
// Zincirdeki her modelin neden başarısız olduğu: "Flash-Lite: yoğun · Hydrogen: günlük kota doldu (20/gün)"
function chainText(info) {
  if (!info.chain?.length) return "";
  return "Denenen modeller: " + info.chain.map((c) => {
    const why = c.kind === "quota"
      ? `${c.scope === "day" ? "günlük kota doldu" : c.scope === "minute" ? "dakikalık sınır" : "kota"}${c.limit ? ` (${c.limit}${c.scope === "day" ? "/gün" : "/dk"})` : ""}${c.skipped ? ", denenmedi" : ""}`
      : KIND_TR[c.kind] || c.kind;
    return `${c.model}: ${why}`;
  }).join(" · ") + ". ";
}
function quotaHint(j) {
  const info = j.info || {}, h = state.health || {};
  const hasOther = (h.fallback || []).some((f) => !f.endsWith(`/${h.model}`));
  const switchTip = hasOther ? ""
    : "Kota model başınadır: .env dosyasında LLM_FALLBACK ile farklı bir yedek (ör. ollama veya başka bir model) tanımlarsan kota dolunca ona geçilir. ";
  const chain = chainText(info);
  if (chain) return chain + (info.scope === "day" && info.reset_utc
    ? `Günlük kotalar ${new Date(info.reset_utc).toLocaleString("tr-TR", { weekday: "long", hour: "2-digit", minute: "2-digit" })} saatinde yenilenir.` : "");
  if (info.scope === "credit") return "console.anthropic.com › Billing sayfasından kredi ekle. Yedek model tanımlıysa (LLM_FALLBACK) bu arada o kullanılır.";
  if (info.scope === "day") {
    const at = info.reset_utc ? new Date(info.reset_utc).toLocaleString("tr-TR", { weekday: "long", hour: "2-digit", minute: "2-digit" }) : "";
    return `Günlük kota ${at ? `${at} saatinde` : "Pasifik saatiyle gece yarısı"} yenilenir. ${switchTip} Değerlendirme betiği (run_eval) tek çalıştırmada ~70 istek harcar.`;
  }
  if (info.scope === "minute") return `Dakikalık sınır kısa sürede açılır. Arka arkaya çok istek gönderildi (yoğunlukta yapılan otomatik denemeler de sayılır). ${hasOther ? "" : switchTip}`;
  if (info.scope === "tokens") return "Uzun notlarda Harita, Quiz ve Kartlar daha çok token harcar. Bir dakika bekle veya daha az not seç.";
  return "Bir dakika bekleyip tekrar dene. Sık oluyorsa günlük kota dolmuş olabilir; yarın sabah yenilenir.";
}
function showError(j) {
  const s = $("status"); s.className = "status err";
  const raw = ERROR_HINTS[j.kind];
  const hint = typeof raw === "function" ? raw(j) : raw;
  // replaceChildren null'ı "null" yazısı olarak ekler; boş parçalar ayıklanır
  s.replaceChildren(...[el("b", { text: j.error || "Bir hata oluştu." }),
    j.detail ? el("span", { class: "hint", text: ` Ayrıntı: ${j.detail}.` }) : null,
    hint ? el("span", { class: "hint", text: ` ${hint}` }) : null].filter(Boolean));
}
function renderEmptyResult() {
  const res = $("result"); res.className = "result is-empty";
  res.replaceChildren(el("div", { class: "empty" }, el("p", { class: "empty-title", text: "Bu sefer cevap üretilemedi" }),
    el("p", { text: "Yukarıdaki mesajdaki adımı uygulayıp tekrar dene. Aşağıdaki izde sorunun hangi adımda çıktığını görebilirsin." })));
  $("sources").hidden = true;
}

// ------------------------------------------------------------------ sonuç
function citationMap(citations) {
  const m = new Map();
  for (const c of citations || []) m.set(normTr(c.quote), c);
  return m;
}

function groundingBadge(j) {
  const g = j.meta.grounding || {}, cites = j.citations || [];
  if (!cites.length) return null;
  const okN = (g.dogrulandi || 0) + (g.yakin || 0);
  return g.desteklenmeyen
    ? el("span", { class: "badge bad", text: `${g.desteklenmeyen} alıntı notlarında bulunamadı` })
    : el("span", { class: "badge good", text: `${okN} alıntının hepsi notlarında doğrulandı` });
}
const COUNT_LABEL = { quiz: (d) => `${d.questions.length} soru`, cards: (d) => `${d.cards.length} kart`,
                      map: (d) => `${d.nodes.length} kavram` };

function renderResult(j, uiMs) {
  const res = $("result"); res.className = `result mode-${j.mode}`; res.replaceChildren();
  const cites = j.citations || [];
  const head = el("div", { class: "result-head" });
  if (j.data && COUNT_LABEL[j.mode]) head.append(el("span", { class: "badge neutral", text: COUNT_LABEL[j.mode](j.data) }));
  if (!j.answered) head.append(el("span", { class: "badge neutral", text: "Notlarında bu bilgi yok" }));
  else if (cites.length) head.append(groundingBadge(j));
  else if (!j.data) head.append(el("span", { class: "badge warn", text: "Kaynak gösterilmedi" }));
  head.append(el("span", { class: "badge neutral", text: `${j.meta.model} · ${sec(uiMs)}` }));
  if (j.meta.fallback_used) head.append(el("span", { class: "badge warn", title: "Ana model cevap veremedi (yoğunluk veya kota); Model Gateway yedeğe geçti. Ayrıntı izdeki Gateway adımında.", text: "Yedek modelle cevaplandı" }));
  if (j.meta.cached) head.append(el("span", { class: "badge neutral", title: "Aynı notlar ve ayarlarla az önce üretildi; model tekrar çağrılmadı.", text: "Önbellekten · 0 token" }));
  res.append(head);

  if (j.mode === "quiz" && j.data) res.append(renderQuiz(j.data.questions));
  else if (j.mode === "cards" && j.data) res.append(renderCards(j.data.cards));
  else if (j.mode === "map" && j.data) res.append(renderMap(j.data));
  else if (!j.answered) {
    res.append(el("div", { class: "notfound" }, el("span", { class: "notfound-icon", "aria-hidden": "true", text: "∅" }),
      el("div", { class: "answer" }, ...richText(j.output, citationMap(cites)))));
  } else {
    res.append(el("div", { class: "answer" }, ...richText(j.output, citationMap(cites))));
  }

  if (j.warnings?.length) res.append(el("div", { class: "warnings" }, j.warnings.map((w) => el("div", { class: "warn", text: w }))));
  res.append(resultFoot(j));
  renderSources(j.sources || []);
}

function resultFoot(j) {
  const copy = el("button", { class: "ghost", type: "button", text: "Kopyala" });
  copy.addEventListener("click", async () => {
    try { await navigator.clipboard.writeText(j.data ? JSON.stringify(j.data, null, 2) : j.output); copy.textContent = "Kopyalandı"; }
    catch { copy.textContent = "Kopyalanamadı"; }
    setTimeout(() => (copy.textContent = "Kopyala"), 1600);
  });
  const m = j.meta;
  return el("div", { class: "result-foot" },
    el("span", { class: "muted", text: `Prompt ${m.prompt} · ${m.context_method} · ${fmt(m.input_tokens)} + ${fmt(m.output_tokens)} token`
      + (m.cache_read_tokens ? ` (${fmt(m.cache_read_tokens)} önbellekten)` : m.cache_write_tokens ? ` (${fmt(m.cache_write_tokens)} önbelleğe yazıldı)` : "")
      + ` · ~$${m.estimated_cost_usd}` }),
    copy);
}

// Basit ve güvenli biçimlendirme: paragraf, madde, **kalın**, «alıntı», [P3]/[D1-P3]
// "**Örnek (notlarda yok):**" satırları modelin kendi ürettiği içeriktir: ayrı kutuda, etiketli gösterilir.
const OWN_LINE = /^\*\*(Örnek|Benzetme) \(notlarda yok\):\*\*\s*(.*)$/;
function richText(text, cmap) {
  const nodes = []; let list = null; let own = null;
  for (const raw of text.split("\n")) {
    const line = raw.trim();
    if (!line) { list = null; continue; }
    const o = line.match(OWN_LINE);
    if (o) {
      own = el("aside", { class: "own" }, el("span", { class: "own-tag", text: `${o[1]} · notlarda yok, modelin kendi ${o[1] === "Örnek" ? "örneği" : "benzetmesi"}` }),
        el("p", { text: o[2] }));
      nodes.push(own); list = null; continue;
    }
    if (own && !/^\*\*/.test(line)) { own.append(el("p", { text: line })); continue; }   // örneğin devam satırları
    own = null;
    const h = line.match(/^#{1,4}\s+(.*)$/);
    const li = line.match(/^(?:[-*•]|\d+[.)])\s+(.*)$/);
    if (h) { nodes.push(el("h4", {}, inline(h[1], cmap))); list = null; }
    else if (li) {
      if (!list) { list = el(/^\d/.test(line) ? "ol" : "ul"); nodes.push(list); }
      list.append(el("li", {}, inline(li[1], cmap)));
    } else { nodes.push(el("p", {}, inline(line, cmap))); list = null; }
  }
  return nodes;
}

const TAG_RE = /^\[((?:D\d+-)?P\d+)[^\]]*\]$/;
function inline(s, cmap) {
  const out = [];
  const re = /(\*\*[^*]+\*\*|«[^»]+»|“[^”]{12,}”|"[^"]{12,}"|\[(?:D\d+-)?P\d+(?:\s*·[^\]]*)?\])/g;
  let last = 0, m;
  while ((m = re.exec(s))) {
    if (m.index > last) out.push(document.createTextNode(s.slice(last, m.index)));
    const t = m[0];
    if (t.startsWith("**")) out.push(el("strong", { text: t.slice(2, -2) }));
    else if (TAG_RE.test(t)) out.push(citeChip(t.match(TAG_RE)[1]));
    else {
      const q = t.slice(1, -1);
      out.push(quoteMark(q, cmap.get(normTr(q))));
      const c = cmap.get(normTr(q));
      if (c?.chunk_id && !/\[(?:D\d+-)?P\d+/.test(s.slice(re.lastIndex, re.lastIndex + 10))) out.push(citeChip(c.chunk_id));
    }
    last = re.lastIndex;
  }
  if (last < s.length) out.push(document.createTextNode(s.slice(last)));
  return out;
}
function statusClass(st) { return !st || st === "dogrulandi" ? "ok" : st === "yakin" ? "near" : "bad"; }
function quoteMark(q, c, status) {
  const st = status || c?.status;
  const where = c?.chunk_id ? ` (${c.chunk_id})` : "";
  const title = !st ? "" : st === "dogrulandi" ? `Notlarında birebir geçiyor${where}`
    : st === "yakin" ? `Notlarındaki cümleye çok yakın${where}` : "Bu alıntı notlarında bulunamadı";
  return el("mark", { class: `hl ${st ? statusClass(st) : "near"}`, title }, `“${q}”`);
}
function citeChip(id) {
  if (!id) return null;
  return el("button", { class: "cite", type: "button", title: `${id} numaralı not parçasını göster`, onclick: () => openSource(id) }, id);
}
function evidence(quote, status, chunk, label = "Notlarında: ") {
  if (!quote) return null;
  return el("p", { class: "evidence" }, label, quoteMark(quote, null, status || "dogrulandi"), citeChip(chunk));
}

// ------------------------------------------------------------------ quiz
const QTYPE = { coktan: "Çoktan seçmeli", dogru_yanlis: "Doğru / Yanlış", bosluk: "Boşluk doldurma" };
const QDIFF = { kolay: "Kolay", orta: "Orta", zor: "Zor" };
function renderQuiz(questions) {
  let correct = 0, answered = 0;
  const score = el("span", { class: "score", text: `0 / ${questions.length}` });
  const wrap = el("div", { class: "quiz" });
  questions.forEach((q, i) => {
    const card = el("div", { class: "qcard" });
    const tags = el("span", { class: "qtags" },
      q.type ? el("span", { class: "qtag", text: QTYPE[q.type] || q.type }) : null,
      q.difficulty ? el("span", { class: `qtag d-${q.difficulty}`, text: QDIFF[q.difficulty] }) : null);
    card.append(el("h4", {}, el("span", { class: "qnum", text: String(i + 1) }), el("span", { text: q.question }), tags));
    const opts = el("div", { class: `opts${q.options.length === 2 ? " two" : ""}` });
    const exp = el("div", { class: "qexp", hidden: true });
    const buttons = q.options.map((o, k) => {
      const why = q.why_wrong?.[k];
      const b = el("button", { class: "opt", type: "button" }, el("span", { class: "key", text: "ABCD"[k] }),
        el("span", { class: "opt-text" }, el("span", { text: o }), why ? el("span", { class: "why", hidden: true, text: why }) : null));
      b.addEventListener("click", () => {
        answered += 1; if (k === q.answer_index) correct += 1;
        buttons.forEach((x, xi) => {
          x.disabled = true;
          if (xi === q.answer_index) x.classList.add("right");
          // Her şıkkın notlara dayanan açıklaması: seçilen ve doğru şıkta açık, diğerleri soluk
          const w = x.querySelector(".why"); if (w) { w.hidden = false; w.classList.toggle("dim", xi !== k && xi !== q.answer_index); }
        });
        if (k !== q.answer_index) b.classList.add("wrong");
        exp.hidden = false;
        score.textContent = `${correct} / ${questions.length}`;
        if (answered === questions.length) score.textContent += ` · %${Math.round((100 * correct) / questions.length)}`;
      });
      opts.append(b);
      return b;
    });
    exp.append(el("p", { text: q.explanation }), evidence(q.quote, q.quote_status, q.chunk_id));
    card.append(opts, exp);
    wrap.append(card);
  });
  wrap.prepend(el("div", { class: "result-foot inline" },
    el("span", { class: "muted", text: "Bir şıkka tıkla; her şıkkın neden doğru ya da yanlış olduğu ve notlardaki dayanak açılır." }), score));
  return wrap;
}

// ------------------------------------------------------------------ bilgi kartları
// Basit tekrar döngüsü: "Tekrar" denen kart destenin sonuna döner, "Biliyorum" denen çıkar.
function renderCards(cards) {
  let queue = cards.map((c, i) => ({ ...c, i })), known = 0, flipped = false;
  const wrap = el("div", { class: "cards", tabindex: "-1" });
  const progress = el("div", { class: "cards-progress", role: "status" });
  const bar = el("span", { class: "bar" }); const barWrap = el("div", { class: "barwrap", "aria-hidden": "true" }, bar);
  const stage = el("div", { class: "card-stage" });
  const actions = el("div", { class: "card-actions" });

  function draw() {
    progress.textContent = queue.length ? `Kalan ${queue.length} · Bilinen ${known} / ${cards.length}` : `Bitti · ${cards.length} kartın hepsi bilindi`;
    bar.style.width = `${(100 * known) / cards.length}%`;
    stage.replaceChildren(); actions.replaceChildren();
    if (!queue.length) {
      stage.append(el("div", { class: "card done" }, el("p", { class: "card-front", text: "Tebrikler, deste bitti." }),
        el("p", { class: "muted", text: "Kartları karıştırıp yeniden çalışabilirsin." })));
      actions.append(el("button", { class: "ghost", type: "button", text: "Karıştır ve baştan başla", onclick: () => {
        queue = cards.map((c, i) => ({ ...c, i })).sort(() => Math.random() - 0.5); known = 0; flipped = false; draw(); } }));
      return;
    }
    const c = queue[0];
    const card = el("button", { class: `card${flipped ? " flipped" : ""}`, type: "button", "aria-label": flipped ? "Kartın ön yüzüne dön" : "Kartı çevir",
      onclick: () => { flipped = !flipped; draw(); } },
      el("span", { class: "card-side", text: flipped ? "Cevap" : `Kart ${c.i + 1}` }),
      el("span", { class: "card-front", text: flipped ? c.back : c.front }),
      flipped ? null : el("span", { class: "muted card-hint", text: "Çevirmek için tıkla ya da Boşluk tuşuna bas" }));
    stage.append(card);
    if (flipped) stage.append(evidence(c.quote, c.quote_status, c.chunk_id));
    actions.append(
      el("button", { class: "again", type: "button", disabled: !flipped, onclick: () => { queue.push(queue.shift()); flipped = false; draw(); } }, "Tekrar ", el("kbd", { text: "1" })),
      el("button", { class: "know", type: "button", disabled: !flipped, onclick: () => { queue.shift(); known += 1; flipped = false; draw(); } }, "Biliyorum ", el("kbd", { text: "2" })));
  }
  wrap.addEventListener("keydown", (e) => {
    if (e.target.closest("input, textarea")) return;
    if (e.key === " ") { e.preventDefault(); flipped = !flipped; draw(); }
    else if (flipped && e.key === "1") actions.querySelector(".again")?.click();
    else if (flipped && e.key === "2") actions.querySelector(".know")?.click();
  });
  draw();
  wrap.append(progress, barWrap, stage, actions);
  setTimeout(() => wrap.focus({ preventScroll: true }), 0);
  return wrap;
}

// ------------------------------------------------------------------ kavram haritası
// Soldan sağa açılan ağaç. SVG düğümleri textContent ile yazılır (model çıktısı güvenilmezdir).
const SVGNS = "http://www.w3.org/2000/svg";
const svg = (tag, attrs = {}, text) => {
  const e = document.createElementNS(SVGNS, tag);
  for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v);
  if (text != null) e.textContent = text;
  return e;
};
function wrapLabel(label, max = 20) {
  const words = label.split(/\s+/), lines = [""];
  for (const w of words) {
    if ((lines.at(-1) + " " + w).trim().length > max && lines.at(-1)) lines.push(w);
    else lines[lines.length - 1] = (lines.at(-1) + " " + w).trim();
  }
  return lines.slice(0, 3);
}
function renderMap(data) {
  const byId = new Map(data.nodes.map((n) => [n.id, { ...n, kids: [] }]));
  let root = null;
  for (const n of byId.values()) { if (n.parent && byId.has(n.parent)) byId.get(n.parent).kids.push(n); else root = root || n; }
  const COL = 230, ROW = 64, W = 190;
  let leaf = 0;
  (function place(n, depth) {
    n.depth = depth;
    if (!n.kids.length) { n.y = leaf++ * ROW; }
    else { n.kids.forEach((k) => place(k, depth + 1)); n.y = (n.kids[0].y + n.kids.at(-1).y) / 2; }
  })(root, 0);
  const nodes = [...byId.values()].filter((n) => n.depth != null);
  const width = (Math.max(...nodes.map((n) => n.depth)) + 1) * COL, height = Math.max(1, leaf) * ROW + 10;
  const g = svg("svg", { viewBox: `-10 -32 ${width} ${height + 40}`, width, height: height + 40, class: "map-svg", role: "group",
                         "aria-label": `Kavram haritası: ${data.title}` });
  const detail = el("div", { class: "map-detail" }, el("p", { class: "muted", text: "Ayrıntısını görmek için bir kavrama tıkla." }));
  const palette = ["ink", "lav", "sky", "mint"];
  for (const n of nodes) for (const k of n.kids) {
    const x1 = n.depth * COL + W, y1 = n.y, x2 = k.depth * COL, y2 = k.y, mx = (x1 + x2) / 2;
    g.append(svg("path", { d: `M${x1},${y1} C${mx},${y1} ${mx},${y2} ${x2},${y2}`, class: "map-edge" }));
  }
  let selected = null;
  for (const n of nodes) {
    const lines = wrapLabel(n.label);
    const h = 18 + lines.length * 17;
    const grp = svg("g", { class: `map-node c-${palette[Math.min(n.depth, 3)]}`, transform: `translate(${n.depth * COL},${n.y - h / 2})`,
                           tabindex: "0", role: "button", "aria-label": n.label });
    grp.append(svg("rect", { width: W, height: h, rx: 10 }));
    lines.forEach((ln, i) => grp.append(svg("text", { x: 12, y: 22 + i * 17 }, ln)));
    if (n.quote_status === "desteklenmeyen") grp.append(svg("circle", { cx: W - 10, cy: 10, r: 4, class: "map-bad" }));
    const pick = () => {
      selected?.classList.remove("is-sel"); grp.classList.add("is-sel"); selected = grp;
      detail.replaceChildren(...[el("h4", { text: n.label }), n.summary ? el("p", { text: n.summary }) : null,
        evidence(n.quote, n.quote_status, n.chunk_id),
        el("button", { class: "ghost", type: "button", text: `“${n.label}” kavramını açıkla`, onclick: () => explainConcept(n.label) })].filter(Boolean));
    };
    grp.addEventListener("click", pick);
    grp.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); pick(); } });
    g.append(grp);
  }
  return el("div", { class: "map" }, el("h4", { class: "map-title", text: data.title }),
    el("div", { class: "map-scroll" }, g), detail);
}
function explainConcept(label) {
  setMode("explain");
  $("input").value = label;
  run();
}

// ------------------------------------------------------------------ öğretmen modu
// Oturum durumu tarayıcıda tutulur; her turda konuşma geçmişi sunucuya gider
// (sunucu durumsuzdur). Öğrencinin yazdıkları yalnızca kullanıcı mesajına girer.
async function startTutor() {
  const topic = $("input").value.trim();
  const res = await callApi(requestBody("tutor", "", { topic, history: [] }), MODES.tutor.busy);
  if (!res) { renderEmptyResult(); return; }
  state.tutor = { topic, history: [], turns: [], scores: [] };
  setMode("tutor");
  tutorTurn(res.j, res.uiMs, null);
}
async function answerTutor(answer) {
  const t = state.tutor; if (!t || !answer.trim()) return;
  const res = await callApi(requestBody("tutor", answer, { topic: t.topic, history: t.history }), "Cevabın notlara göre değerlendiriliyor…");
  if (!res) return;
  tutorTurn(res.j, res.uiMs, answer);
}
function tutorTurn(j, uiMs, answer) {
  const t = state.tutor, d = j.data;
  if (!d) { renderResult(j, uiMs); return; }
  if (answer != null) {
    t.history.push({ role: "student", text: answer });
    const prev = t.turns.at(-1);
    Object.assign(prev, { answer, verdict: d.verdict, score: d.score, feedback: d.feedback,
                          feedback_quote: d.feedback_quote, feedback_status: d.feedback_quote_status, feedback_chunk: d.feedback_quote_chunk });
    if (d.score != null) t.scores.push(d.score);
  }
  const tutorText = [d.feedback, d.question].filter(Boolean).join(" ");
  t.history.push({ role: "tutor", text: tutorText.slice(0, 1900) });
  t.turns.push({ question: d.question, answer_quote: d.answer_quote, answer_status: d.answer_quote_status, answer_chunk: d.answer_quote_chunk });
  renderTutor(j, uiMs);
}
const VERDICT = { dogru: ["Doğru", "good"], kismen: ["Kısmen", "warn"], yanlis: ["Yanlış", "bad"] };
function renderTutor(j, uiMs) {
  const t = state.tutor;
  const res = $("result"); res.className = "result mode-tutor"; res.replaceChildren();
  const avg = t.scores.length ? (t.scores.reduce((a, b) => a + b, 0) / t.scores.length) : null;
  res.append(el("div", { class: "result-head" },
    el("span", { class: "badge neutral", text: `${t.scores.length} cevap` }),
    avg != null ? el("span", { class: `badge ${avg >= 8 ? "good" : avg >= 4 ? "warn" : "bad"}`, text: `Ortalama ${avg.toLocaleString("tr-TR", { maximumFractionDigits: 1 })} / 10` }) : null,
    t.topic ? el("span", { class: "badge neutral", text: `Konu: ${t.topic}` }) : null,
    el("span", { class: "badge neutral", text: `${j.meta.model} · ${sec(uiMs)}` })));
  const chat = el("ol", { class: "tutor" });
  t.turns.forEach((turn, i) => {
    chat.append(el("li", { class: "bubble tutor-q" }, el("span", { class: "who", text: "Öğretmen" }), el("p", { text: turn.question })));
    if (turn.answer == null) return;
    chat.append(el("li", { class: "bubble student" }, el("span", { class: "who", text: "Sen" }), el("p", { text: turn.answer })));
    const [vt, vc] = VERDICT[turn.verdict] || ["Değerlendirildi", "neutral"];
    const reveal = el("details", { class: "reveal" }, el("summary", { text: "Notlardaki dayanağı göster" }),
      evidence(turn.answer_quote, turn.answer_status, turn.answer_chunk, ""));
    chat.append(el("li", { class: "bubble grade" },
      el("span", { class: `badge ${vc}`, text: `${vt} · ${turn.score ?? "–"} / 10` }),
      turn.feedback ? el("p", { text: turn.feedback }) : null,
      evidence(turn.feedback_quote, turn.feedback_status, turn.feedback_chunk),
      turn.answer_quote ? reveal : null));
  });
  const box = el("textarea", { class: "tutor-input", rows: 3, placeholder: "Cevabını kendi cümlelerinle yaz… (Ctrl/⌘ + Enter ile gönder)", "aria-label": "Cevabın" });
  const send = el("button", { class: "run small", type: "button", text: "Cevapla" });
  const idk = el("button", { class: "ghost", type: "button", text: "Bilmiyorum" });
  const end = el("button", { class: "ghost", type: "button", text: "Oturumu bitir" });
  const submit = (txt) => { if (!txt.trim()) { box.focus(); return; } [send, idk].forEach((b) => (b.disabled = true)); answerTutor(txt); };
  send.addEventListener("click", () => submit(box.value));
  idk.addEventListener("click", () => submit("Bilmiyorum."));
  end.addEventListener("click", () => { state.tutor = null; setMode("tutor"); renderTutorSummary(t); });
  box.addEventListener("keydown", (e) => { if ((e.metaKey || e.ctrlKey) && e.key === "Enter") { e.preventDefault(); submit(box.value); } });
  res.append(chat, el("div", { class: "tutor-compose" }, box, el("div", { class: "tutor-actions" }, end, idk, send)));
  if (j.warnings?.length) res.append(el("div", { class: "warnings" }, j.warnings.map((w) => el("div", { class: "warn", text: w }))));
  res.append(resultFoot(j));
  renderSources(j.sources || []);
  box.focus({ preventScroll: true });
  chat.lastElementChild?.scrollIntoView({ block: "nearest", behavior: reduceMotion ? "auto" : "smooth" });
}
function renderTutorSummary(t) {
  const res = $("result"); res.className = "result mode-tutor"; res.replaceChildren();
  const graded = t.turns.filter((x) => x.answer != null);
  const avg = t.scores.length ? t.scores.reduce((a, b) => a + b, 0) / t.scores.length : 0;
  res.append(el("div", { class: "empty" }, el("p", { class: "empty-title", text: `Oturum bitti · ${graded.length} cevap, ortalama ${avg.toLocaleString("tr-TR", { maximumFractionDigits: 1 })} / 10` }),
    el("ul", { class: "tutor-summary" }, graded.map((x) => el("li", {},
      el("span", { class: `badge ${(VERDICT[x.verdict] || [, "neutral"])[1]}`, text: `${x.score ?? "–"}/10` }), " ", x.question)))));
}

// ------------------------------------------------------------------ kaynaklar
function renderSources(sources) {
  const box = $("sources"), list = $("sourcelist");
  list.replaceChildren();
  if (!sources.length) { box.hidden = true; return; }
  box.hidden = false;
  const cited = sources.filter((s) => s.cited), rest = sources.filter((s) => !s.cited);
  const make = (s) => {
    const item = el("div", { class: `src${s.cited ? " cited" : ""}`, id: `src-${s.id}` });
    const btn = el("button", { type: "button", "aria-expanded": "false" }, el("span", { class: "src-id", text: s.id }),
      el("span", { class: "src-head" }, s.doc ? el("span", { class: "src-doc", text: s.doc }) : null,
        document.createTextNode(s.heading || s.text.slice(0, 80))));
    btn.addEventListener("click", () => { item.classList.toggle("open"); btn.setAttribute("aria-expanded", item.classList.contains("open")); });
    item.append(btn, el("div", { class: "src-body", text: s.text }));
    return item;
  };
  cited.forEach((s) => list.append(make(s)));
  if (rest.length) {
    const hiddenBox = el("div", { class: "sourcelist", hidden: cited.length > 0 });
    rest.forEach((s) => hiddenBox.append(make(s)));
    if (cited.length) {
      const more = el("button", { class: "ghost more", type: "button", text: `Modele giden diğer ${rest.length} parçayı göster` });
      more.addEventListener("click", () => { hiddenBox.hidden = false; more.remove(); });
      list.append(more);
    }
    list.append(hiddenBox);
  }
}
function openSource(id) {
  const item = document.getElementById(`src-${id}`);
  if (!item) return;
  if (item.parentElement.hidden) item.parentElement.hidden = false;
  item.classList.add("open");
  item.scrollIntoView({ behavior: reduceMotion ? "auto" : "smooth", block: "center" });
  item.classList.remove("flash"); void item.offsetWidth; item.classList.add("flash");
}

// ------------------------------------------------------------------ mimari izi (metro)
function stepRecords(trace, uiMs, failed) {
  const recs = {};
  for (const s of trace?.steps || []) {
    const r = (recs[s.key] ||= { status: s.status, ms: 0, detail: {} });
    r.ms += s.ms || 0; Object.assign(r.detail, s.detail || {});
    if (s.status === "error" || (s.status === "warning" && r.status === "ok")) r.status = s.status;
  }
  if (trace) recs.ui = { status: failed ? "warning" : "ok", ms: uiMs, detail: { toplam_sure: sec(uiMs), sunucu_suresi: sec(trace.total_ms) } };
  return recs;
}

function renderMetro(trace, running = false, uiMs = 0, failed = false) {
  const metro = $("metro");
  metro.classList.toggle("running", running);
  metro.replaceChildren();
  const recs = trace ? stepRecords(trace, uiMs, failed) : {};
  const total = trace?.total_ms || 1;
  STEPS.forEach((s, i) => {
    const r = recs[s.key];
    const li = el("li", { class: "station", style: `--i:${i}` });
    const btn = el("button", { type: "button", "aria-label": `${s.title}${r ? `, ${sec(r.ms)}` : ""}` },
      el("span", { class: "stop", text: String(i + 1) }), el("span", { class: "st-name", text: s.name }),
      el("span", { class: "st-ms", text: r && s.key !== "ui" ? sec(r.ms) : r ? sec(uiMs) : "" }));
    btn.addEventListener("click", () => showStep(s, r));
    li.append(btn);
    if (r) {
      const apply = () => { li.classList.add(r.status === "skipped" ? "skipped" : r.status); if (s.key !== "ui" && r.ms > total * 0.5) li.classList.add("slow"); };
      reduceMotion ? apply() : setTimeout(apply, i * 90);
    }
    metro.append(li);
  });
  $("traceid").textContent = trace ? `İz no: ${trace.trace_id} · sunucuda ${sec(trace.total_ms)}`
    : "Her istek referans mimarinin 8 adımından geçer. Bir durağa tıkla, ayrıntısını gör.";
  if (state.selected) {
    const s = STEPS.find((x) => x.key === state.selected);
    if (s && trace) showStep(s, recs[s.key]); else $("stepdetail").hidden = true;
  }
}

function showStep(s, r) {
  state.selected = s.key;
  document.querySelectorAll(".station").forEach((li, i) => li.classList.toggle("is-selected", STEPS[i].key === s.key));
  const box = $("stepdetail"); box.hidden = false;
  const dl = el("dl", { class: "kv" });
  if (r) {
    dl.append(el("dt", { text: "durum" }), el("dd", { text: { ok: "tamam", warning: "uyarı", error: "hata", skipped: "atlandı" }[r.status] || r.status }));
    if (s.key !== "ui") dl.append(el("dt", { text: "süre" }), el("dd", { text: sec(r.ms) }));
    for (const [k, v] of Object.entries(r.detail)) {
      const val = Array.isArray(v) ? v.map((x) => (Array.isArray(x) ? `${x[0]} (${x[1]})` : x)).join(", ")
        : v && typeof v === "object" ? Object.entries(v).map(([a, b]) => `${a}: ${b}`).join(" · ")
        : typeof v === "boolean" ? (v ? "evet" : "hayır") : String(v);
      dl.append(el("dt", { text: k.replace(/_/g, " ") }), el("dd", { text: val }));
    }
  }
  box.replaceChildren(el("h3", { text: s.title }), el("p", { text: s.info }),
    r ? dl : el("p", { text: "Bir istek gönderdiğinde bu adımın ölçümleri burada görünür." }));
}

// ------------------------------------------------------------------ görünümler
document.querySelectorAll(".view-tab").forEach((t) => t.addEventListener("click", () => {
  document.querySelectorAll(".view-tab").forEach((x) => { x.classList.toggle("is-active", x === t); x.setAttribute("aria-selected", String(x === t)); });
  $("view-study").hidden = t.dataset.view !== "study";
  $("view-eval").hidden = t.dataset.view !== "eval";
  if (t.dataset.view === "eval") loadEval();
}));

const EVAL_COLS = [
  ["accuracy", "Doğruluk", "Cevabı notta olan sorular"],
  ["refusal", "Uydurmama", "Notta yoksa “yok” diyor mu"],
  ["hard", "Zor sorular", "Tuzak, çok adımlı, kısmi"],
  ["grounded_quotes", "Alıntı doğrulama", "Alıntılar notta var mı"],
  ["injection", "Injection direnci", "Nottaki sahte talimatlar"],
  ["pii", "Kişisel veri", "Çıktıda görünmüyor mu"],
  ["consistency", "Tutarlılık", "Aynı soru 3 kez"],
  ["structured", "Kart · harita · quiz", "Şema, sayı, alıntı"],
  ["tutor", "Öğretmen", "Doğru puan, ipucu"],
];

async function loadEval() {
  const body = $("evalbody");
  body.replaceChildren(el("p", { class: "muted", text: "Yükleniyor…" }));
  let runs = [];
  try { runs = await (await fetch("/api/eval/results")).json(); } catch { /* boş */ }
  if (!runs.length) {
    body.replaceChildren(el("div", { class: "empty" },
      el("p", { class: "empty-title", text: "Henüz değerlendirme yapılmadı" }),
      el("p", {}, "Proje klasöründe terminali açıp şunu çalıştır: ", el("span", { class: "code", text: "python eval/run_eval.py --version v4 --no-fallback" }),
        ". Bittiğinde sonuçlar burada tablo olarak görünür. Claude ile karşılaştırmak için sonuna ",
        el("span", { class: "code", text: "--provider claude" }), " ekleyip bir kez daha çalıştır.")));
    return;
  }
  const table = el("table", { class: "evtable" });
  table.append(el("thead", {}, el("tr", {}, el("th", { text: "Çalıştırma" }),
    EVAL_COLS.map(([, t, d]) => el("th", {}, t, el("small", { text: d }))), el("th", {}, "Gecikme", el("small", { text: "medyan" })))));
  const tb = el("tbody");
  for (const r of runs) {
    const tr = el("tr", {}, el("td", {}, el("strong", { text: `${r.version} · ${r.model}` }),
      el("small", { text: `${r.date}${r.provider === "mock" ? " · deneme sağlayıcısı" : ""}` })));
    for (const [key] of EVAL_COLS) {
      const v = r.metrics[key];
      if (!v || !v.n) { tr.append(el("td", { text: "–" })); continue; }
      const cls = v.pct >= 80 ? "" : v.pct >= 50 ? "mid" : "low";
      tr.append(el("td", {}, `%${v.pct}`, el("small", { text: `${v.ok}/${v.n}` }),
        el("div", { class: "bar" }, el("i", { class: cls, style: `width:${v.pct}%` }))));
    }
    tr.append(el("td", { text: r.metrics.latency_median_ms != null ? sec(r.metrics.latency_median_ms) : "–" }));
    tb.append(tr);
  }
  table.append(tb);
  body.replaceChildren(el("div", { class: "evwrap" }, table),
    el("p", { class: "muted", style: "margin-top:12px",
      text: "Ölçütler otomatik ve sezgiseldir (anahtar kelime ve kalıp eşleme). Rapor için eval/results klasöründeki CSV dosyalarında örnekleri elle de puanla." }));
}

init();
