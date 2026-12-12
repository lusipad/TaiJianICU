"use strict";

const fieldNames = ["title", "source", "draft", "notes"];
const fields = Object.fromEntries(fieldNames.map((name) => [name, document.getElementById(name)]));
const element = (id) => document.getElementById(id);
const notice = (message) => { element("notice").textContent = message; };
const saveStatus = (message) => { element("save-state").textContent = message; };
const values = () => Object.fromEntries(fieldNames.map((name) => [name, fields[name].value]));
const hasWork = () => fieldNames.some((name) => fields[name].value.trim());
const bodyText = () => [fields.source.value, fields.draft.value].filter(Boolean).join("\n\n");

let database;
let revision = 0;
let dirty = false;
let saving = false;
let conflict = false;
let timer;
let activePage = "source";

function refreshActions() {
  const hasBody = Boolean(fields.source.value.trim() || fields.draft.value.trim());
  element("export").disabled = !hasBody;
  element("transfer").disabled = !hasBody;
  element("export-notes").disabled = !fields.notes.value.trim();
  const text = fields[activePage].value.replace(/\s/g, "");
  element("count").textContent = `${text.length.toLocaleString("zh-CN")} 字符（不含空白）`;
}

function showPage(name) {
  activePage = name;
  for (const button of document.querySelectorAll("[data-page]")) {
    button.setAttribute("aria-pressed", String(button.dataset.page === name));
  }
  for (const sheet of document.querySelectorAll("[data-sheet]")) {
    sheet.hidden = sheet.dataset.sheet !== name;
  }
  if (name === "draft") {
    const excerpt = fields.source.value.trimEnd().slice(-320);
    element("source-ending").hidden = !excerpt;
    element("source-ending").querySelector("p").textContent = excerpt;
  }
  refreshActions();
}

function openDatabase() {
  return new Promise((resolve, reject) => {
    const request = indexedDB.open("taijianicu-manuscript", 1);
    request.onupgradeneeded = () => request.result.createObjectStore("book");
    request.onsuccess = () => resolve(request.result);
    request.onerror = () => reject(request.error);
  });
}

function save() {
  clearTimeout(timer);
  if (!dirty || saving || !database || conflict) return;
  const snapshot = values();
  let transaction;
  try {
    transaction = database.transaction("book", "readwrite");
  } catch {
    saveStatus("保存不可用，请导出备份");
    return;
  }
  const books = transaction.objectStore("book");
  const request = books.get("current");
  dirty = false;
  saving = true;
  request.onsuccess = () => {
    if ((request.result?.revision ?? 0) !== revision) {
      conflict = true;
      transaction.abort();
      return;
    }
    books.put({ ...snapshot, revision: revision + 1 }, "current");
  };
  transaction.oncomplete = () => {
    revision += 1;
    saving = false;
    if (dirty) save();
    else saveStatus("已保存到此浏览器");
  };
  transaction.onabort = () => {
    dirty = true;
    saving = false;
    saveStatus(conflict ? "其他窗口已修改此稿。请导出当前内容后刷新。" : "保存失败，请导出备份。");
  };
}

function edited() {
  dirty = true;
  refreshActions();
  if (!database || conflict) return;
  saveStatus("正在保存…");
  clearTimeout(timer);
  timer = setTimeout(save, 250);
}

function replaceBook(book, page) {
  if (hasWork() && !window.confirm("替换本机稿本，包括已有续章和评审笔记？需要保留的内容请先导出。")) return false;
  for (const name of fieldNames) fields[name].value = book[name] ?? "";
  showPage(page);
  edited();
  save();
  fields[page].focus();
  return true;
}

async function importFromStudio() {
  const match = /^#import=([a-f0-9]{32})$/.exec(location.hash);
  if (!match) return;
  try {
    const book = await window.manuscriptTransfer.take("manuscript", match[1]);
    if (!book || !["title", "source", "draft"].every((name) => typeof book[name] === "string")) {
      notice("未找到待导入的章节。可以从工作台再次带入，或导入 TXT。");
      return;
    }
    if (replaceBook({title: book.title, source: book.source, draft: book.draft}, book.draft ? "draft" : "source")) {
      notice("章节已带入本机稿本。");
    }
  } catch {
    notice("章节导入失败，可改用 TXT 导入。");
  } finally {
    history.replaceState(null, "", location.pathname + location.search);
  }
}

async function importFile(file) {
  if (!file) return;
  try {
    const bytes = new Uint8Array(await file.arrayBuffer());
    const utf16 = bytes[0] === 255 && bytes[1] === 254 ? "utf-16le"
      : bytes[0] === 254 && bytes[1] === 255 ? "utf-16be" : null;
    let source;
    try {
      source = new TextDecoder(utf16 ?? "utf-8", { fatal: true }).decode(bytes);
    } catch {
      source = new TextDecoder("gb18030", { fatal: true }).decode(bytes);
    }
    if (!source.trim() || source.includes("\u0000")) {
      notice("文件没有可读正文。请选择含有文字的 TXT 文件。");
    } else if (replaceBook({ title: file.name.replace(/\.txt$/i, ""), source }, "source")) {
      notice("已导入原稿。");
    }
  } catch {
    notice("无法读取文件，请将原稿另存为 UTF-8 编码的 TXT 后重试。");
  } finally {
    element("file").value = "";
  }
}

function exportText(text, suffix) {
  const title = fields.title.value.trim() || "未命名作品";
  const link = document.createElement("a");
  link.href = URL.createObjectURL(new Blob(["\uFEFF", text], { type: "text/plain;charset=utf-8" }));
  link.download = title.replace(/[<>:"/\\|?*]/g, "_") + suffix + ".txt";
  document.body.append(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(link.href), 30000);
}

async function sendToStudio() {
  element("transfer").disabled = true;
  try {
    const response = await fetch("/health", { cache: "no-store", signal: AbortSignal.timeout(4500) });
    if (!response.ok) throw new Error();
  } catch {
    notice("暂时无法连接工作台。稿本仍可编辑，恢复连接后可再次带入。");
    refreshActions();
    return;
  }
  try {
    const token = await window.manuscriptTransfer.write("studio", {
      title: fields.title.value.trim() || "未命名作品", source: bodyText(),
    });
    location.assign("/studio/start#local-manuscript=" + token);
  } catch {
    notice("无法带入工作台。请导出正文 TXT，再在工作台导入。");
    refreshActions();
  }
}

async function prepareOffline() {
  const status = element("offline-state");
  try {
    const registration = await navigator.serviceWorker.register("/studio-worker.js");
    if (!registration.active) {
      const worker = registration.installing || registration.waiting;
      await new Promise((resolve, reject) => {
        const check = () => {
          if (!worker || worker.state === "redundant") reject();
          else if (worker.state === "activated") resolve();
        };
        worker?.addEventListener("statechange", check);
        check();
      });
    }
    const cachedPage = await caches.match(new URL("./manuscript.html", location.href));
    if (!cachedPage) throw new Error();
    status.textContent = "本页可断网重开";
  } catch {
    status.textContent = "可在当前页写作，离线重开尚未就绪";
  }
}

async function initialize() {
  try {
    database = await openDatabase();
    const book = await new Promise((resolve, reject) => {
      const request = database.transaction("book").objectStore("book").get("current");
      request.onsuccess = () => resolve(request.result);
      request.onerror = () => reject(request.error);
    });
    if (book) {
      revision = book.revision;
      for (const name of fieldNames) fields[name].value = book[name];
    }
    saveStatus(book ? "已恢复本机稿本" : "输入后自动保存");
  } catch {
    database = null;
    saveStatus("本机存储不可用，请在离开前导出");
  }
  for (const field of Object.values(fields)) {
    field.disabled = false;
    field.addEventListener("input", edited);
  }
  element("import").disabled = false;
  showPage(fields.draft.value ? "draft" : "source");
  importFromStudio();
}

for (const button of document.querySelectorAll("[data-page]")) {
  button.addEventListener("click", () => showPage(button.dataset.page));
}
element("import").addEventListener("click", () => element("file").click());
element("file").addEventListener("change", (event) => importFile(event.target.files[0]));
element("export").addEventListener("click", () => exportText(bodyText(), ""));
element("export-notes").addEventListener("click", () => exportText(fields.notes.value, "·评审笔记"));
element("transfer").addEventListener("click", sendToStudio);
document.addEventListener("visibilitychange", () => { if (document.hidden) save(); });
window.addEventListener("beforeunload", (event) => {
  if (dirty || saving) {
    save();
    event.preventDefault();
    event.returnValue = "";
  }
});
initialize();
prepareOffline();
