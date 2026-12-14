// Interface do site de transcrição de exames (tudo roda no navegador).
import { extrair } from "./extrair.js";
import { transcrever } from "./parser.js";

const $ = (s) => document.querySelector(s);
const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const HKEY = "tx-exames-hist";
let files = [], busy = false, uid = 0, shots = 0, cancelar = false;

// ---------------------------------------------------------------- lista de arquivos
const kind = (f) => {
  const n = f.name.toLowerCase();
  return n.endsWith(".pdf") ? "PDF" : /\.(png|jpe?g|webp|gif|bmp|heic|heif|tiff?)$/.test(n) || (f.type || "").startsWith("image/") ? "FOTO" : n.endsWith(".docx") ? "WORD" : "TEXTO";
};
const size = (b) => (b > 1048576 ? (b / 1048576).toFixed(1).replace(".", ",") + " MB" : Math.max(1, Math.round(b / 1024)) + " KB");
const isImg = (f) => (f.type || "").startsWith("image/") && !/hei[cf]/i.test(f.type);

function draw() {
  $("#list").innerHTML = files.map((x) =>
    `<li>${x.thumb ? `<img src="${x.thumb}" alt="">` : `<span class="tag">${kind(x.file)}</span>`}<span class="nm" title="${esc(x.name)}">${esc(x.name)}</span><span class="sz">${size(x.file.size)}</span><button data-id="${x.id}" aria-label="Remover ${esc(x.name)}" ${busy ? "disabled" : ""}>×</button></li>`
  ).join("");
  $("#clr").hidden = !files.length || busy;
  $("#go").disabled = !files.length || busy;
}
const MAXARQ = 20;
function add(list, fromCam) {
  let cut = 0;
  for (const f of list) {
    if (files.some((x) => x.file.name === f.name && x.file.size === f.size && x.file.lastModified === f.lastModified)) continue;
    if (files.length >= MAXARQ) { cut++; continue; }
    const x = { id: ++uid, file: f, name: fromCam ? `Foto ${++shots} do laudo` : f.name };
    if (isImg(f)) try { x.thumb = URL.createObjectURL(f); } catch {}
    files.push(x);
  }
  draw();
  if (cut) status(`Limite de ${MAXARQ} arquivos por vez: ${cut} arquivo(s) não foram adicionados. Transcreva estes e depois envie o restante.`, true);
  return cut;
}
const drop1 = (x) => x.thumb && URL.revokeObjectURL(x.thumb);
$("#pick").addEventListener("change", (e) => { add(e.target.files); e.target.value = ""; });
$("#cam").addEventListener("change", (e) => {
  const n = e.target.files.length;
  const cut = add(e.target.files, true);
  e.target.value = "";
  if (n && !cut) status(`Foto adicionada (${files.length} de ${MAXARQ} arquivo${files.length > 1 ? "s" : ""}). Fotografe a próxima página ou toque em Transcrever.`);
});
$("#list").addEventListener("click", (e) => {
  const b = e.target.closest("button[data-id]");
  if (!b) return;
  files = files.filter((x) => (x.id == b.dataset.id ? (drop1(x), false) : true));
  draw();
});
$("#clr").addEventListener("click", () => { files.forEach(drop1); files = []; shots = 0; draw(); });
const drop = $("#drop");
["dragenter", "dragover"].forEach((ev) => drop.addEventListener(ev, (e) => { e.preventDefault(); drop.classList.add("on"); }));
["dragleave", "drop"].forEach((ev) => drop.addEventListener(ev, (e) => { e.preventDefault(); drop.classList.remove("on"); }));
drop.addEventListener("drop", (e) => { if (!busy && e.dataTransfer) add(e.dataTransfer.files); });
document.addEventListener("paste", (e) => {
  const fs = [...(e.clipboardData?.files || [])];
  if (fs.length && !busy) { e.preventDefault(); add(fs); }
});

// ---------------------------------------------------------------- resultado
function status(t, err) { const s = $("#status"); s.textContent = t || ""; s.classList.toggle("err", !!err); }
function mostrar(r) {
  $("#pac").textContent = r.paciente || "";
  $("#out").value = r.texto || "";
  const tem = !!$("#out").value.trim();
  $("#copy").disabled = $("#pdf").disabled = !tem;
  $("#wl").innerHTML = r.avisos.map((s) => `<li>${esc(s)}</li>`).join("");
  $("#warn").hidden = !r.avisos.length;
}
$("#out").addEventListener("input", () => { $("#copy").disabled = $("#pdf").disabled = !$("#out").value.trim(); });
$("#copy").addEventListener("click", async () => {
  const v = $("#out").value;
  let ok = false;
  try { await navigator.clipboard.writeText(v); ok = true; } catch {
    const o = $("#out"); o.focus(); o.select();
    try { ok = document.execCommand("copy"); } catch {}
  }
  const b = $("#copy");
  b.textContent = ok ? "Copiado ✓" : "Selecione e copie";
  b.classList.toggle("ok", ok);
  setTimeout(() => { b.textContent = "Copiar"; b.classList.remove("ok"); }, 1800);
});

// PDF para guardar ou anexar em outro sistema
function carregarJsPdf() {
  return new Promise((ok, erro) => {
    if (window.jspdf) return ok();
    const s = document.createElement("script");
    s.src = "vendor/jspdf.umd.min.js";
    s.onload = ok;
    s.onerror = () => erro(new Error("não foi possível carregar o gerador de PDF"));
    document.head.append(s);
  });
}
$("#pdf").addEventListener("click", async () => {
  const b = $("#pdf");
  b.disabled = true;
  b.textContent = "Gerando…";
  try {
    await carregarJsPdf();
    const { jsPDF } = window.jspdf;
    const doc = new jsPDF({ unit: "mm", format: "a4" });
    const pac = $("#pac").textContent.trim(), txt = $("#out").value.trim();
    doc.setFont("helvetica", "bold"); doc.setFontSize(15); doc.text("Resultados de exames complementares", 18, 20);
    doc.setFont("helvetica", "normal"); doc.setFontSize(11);
    let y = 28;
    if (pac) { doc.text("Paciente: " + pac, 18, y); y += 6; }
    doc.setTextColor(110); doc.setFontSize(9);
    doc.text("Transcrição gerada em " + new Date().toLocaleDateString("pt-BR") + ". Conferir com os laudos originais.", 18, y);
    y += 8;
    doc.setTextColor(20); doc.setFont("courier", "normal"); doc.setFontSize(10);
    for (const linha of txt.split("\n")) {
      for (const p of linha ? doc.splitTextToSize(linha, 174) : [""]) {
        if (y > 282) { doc.addPage(); y = 18; }
        doc.text(p, 18, y);
        y += 5;
      }
    }
    const nome = (pac || "paciente").replace(/[^\p{L}\p{N} ._-]/gu, "").trim() || "paciente";
    doc.save(`Exames ${nome}.pdf`);
    status("PDF gerado.");
  } catch (e) {
    status("Não foi possível gerar o PDF: " + (e.message || e), true);
  } finally {
    b.textContent = "Baixar PDF";
    b.disabled = !$("#out").value.trim();
  }
});

// ---------------------------------------------------------------- histórico (só neste aparelho)
const hload = () => { try { return JSON.parse(localStorage.getItem(HKEY) || "[]"); } catch { return []; } };
const hsave = (h) => { try { localStorage.setItem(HKEY, JSON.stringify(h.slice(0, 15))); } catch {} };
function hdraw() {
  const h = hload();
  $("#hl").innerHTML = h.map((x, i) => `<li><button data-i="${i}"><b>${esc(x.p || "Paciente não identificado")}</b><span>${esc(x.d)} · ${esc((x.t.split("\n")[0] || "").slice(0, 40))}</span></button></li>`).join("");
  $("#hnone").hidden = !!h.length;
  $("#hclr").hidden = !h.length;
}
$("#hl").addEventListener("click", (e) => {
  const b = e.target.closest("button[data-i]");
  if (!b) return;
  const x = hload()[b.dataset.i];
  if (!x) return;
  mostrar({ paciente: x.p, texto: x.t, avisos: x.w || [] });
  $("#out").scrollIntoView({ behavior: "smooth", block: "center" });
});
$("#hclr").addEventListener("click", () => { try { localStorage.removeItem(HKEY); } catch {} hdraw(); });
hdraw();

// ---------------------------------------------------------------- transcrever
function setBusy(b) {
  busy = b;
  $("#stop").hidden = !b;
  $("#go").textContent = b ? "Transcrevendo…" : "Transcrever";
  draw();
}
$("#stop").addEventListener("click", () => { cancelar = true; status("Cancelando…"); });
$("#go").addEventListener("click", async () => {
  if (!files.length || busy) return;
  setBusy(true);
  cancelar = false;
  mostrar({ paciente: "", texto: "", avisos: [] });
  try {
    const ext = await extrair(files.map((x) => ({ file: x.file, nome: x.name })), (s) => {
      if (cancelar) throw new Error("cancelado");
      status(s);
    });
    if (cancelar) { status("Cancelado."); return; }
    status("Montando a transcrição…");
    const r = transcrever(ext.paginas, ext.avisos);
    mostrar(r);
    if (r.texto) {
      const h = hload();
      h.unshift({ p: r.paciente, t: r.texto, w: r.avisos, d: new Date().toLocaleString("pt-BR", { dateStyle: "short", timeStyle: "short" }) });
      hsave(h);
      hdraw();
      status("Pronto. Confira com o laudo e toque em Copiar.");
    } else {
      status("Nenhum exame foi reconhecido. Veja os avisos.", true);
    }
  } catch (e) {
    status(cancelar ? "Cancelado." : "Erro: " + (e.message || e), !cancelar);
  } finally {
    setBusy(false);
  }
});
draw();

// ---------------------------------------------------------------- funcionar offline (PWA)
if ("serviceWorker" in navigator && location.protocol === "https:") {
  navigator.serviceWorker.register("sw.js").catch(() => {});
}
