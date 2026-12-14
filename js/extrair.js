// Extração de texto no próprio navegador: PDF (pdf.js), fotos (Tesseract/OCR), Word (mammoth), texto.
// Nada é enviado para servidor algum.
import * as pdfjsLib from "../vendor/pdfjs/pdf.min.mjs";

pdfjsLib.GlobalWorkerOptions.workerSrc = new URL("../vendor/pdfjs/pdf.worker.min.mjs", import.meta.url).href;
const BASE = new URL("../vendor/", import.meta.url).href;

// ------------------------------------------------------------------ bibliotecas sob demanda
const carregados = {};
function script(src) {
  return (carregados[src] ||= new Promise((ok, erro) => {
    const s = document.createElement("script");
    s.src = src;
    s.onload = ok;
    s.onerror = () => erro(new Error("não foi possível carregar " + src.split("/").pop()));
    document.head.append(s);
  }));
}

let workerOcr = null;
let relatar = () => {};
async function ocrWorker() {
  if (workerOcr) return workerOcr;
  await script(BASE + "tesseract/tesseract.min.js");
  workerOcr = (async () => {
    const w = await window.Tesseract.createWorker("por", 1, {
      workerPath: BASE + "tesseract/worker.min.js",
      corePath: BASE + "tesseract/core/",
      langPath: BASE + "lang/",
      gzip: true,
      workerBlobURL: false,
      logger: (m) => {
        if (m.status === "recognizing text") relatar(`Reconhecendo texto… ${Math.round((m.progress || 0) * 100)}%`);
        else if (/loading|initializ/.test(m.status || "")) relatar("Preparando o leitor de fotos (só demora na primeira vez)…");
      },
    });
    await w.setParameters({ tessedit_pageseg_mode: "4", preserve_interword_spaces: "1" });
    return w;
  })();
  return workerOcr;
}

// ------------------------------------------------------------------ imagem
function novoCanvas(w, h) {
  const c = document.createElement("canvas");
  c.width = Math.max(1, Math.round(w));
  c.height = Math.max(1, Math.round(h));
  return c;
}

/** Cinza + remoção da sombra da foto (divide pelo fundo borrado) + tamanho bom para OCR. */
function prepararParaOcr(fonte) {
  const lado = Math.max(fonte.width, fonte.height);
  const f = lado < 2600 ? 2600 / lado : lado > 4200 ? 4200 / lado : 1;
  const w = Math.round(fonte.width * f), h = Math.round(fonte.height * f);
  const c = novoCanvas(w, h);
  const ctx = c.getContext("2d", { willReadFrequently: true });
  ctx.fillStyle = "#fff";
  ctx.fillRect(0, 0, w, h);
  ctx.drawImage(fonte, 0, 0, w, h);
  // fundo: reduz muito e amplia de novo (equivale a um borrão forte)
  const pq = novoCanvas(Math.max(8, w / 28), Math.max(8, h / 28));
  const pctx = pq.getContext("2d");
  pctx.imageSmoothingEnabled = true;
  pctx.imageSmoothingQuality = "high";
  pctx.drawImage(c, 0, 0, pq.width, pq.height);
  const fundoC = novoCanvas(w, h);
  const fctx = fundoC.getContext("2d", { willReadFrequently: true });
  fctx.imageSmoothingEnabled = true;
  fctx.imageSmoothingQuality = "high";
  fctx.drawImage(pq, 0, 0, w, h);
  const img = ctx.getImageData(0, 0, w, h), fundo = fctx.getImageData(0, 0, w, h).data, d = img.data;
  for (let i = 0; i < d.length; i += 4) {
    const g = 0.299 * d[i] + 0.587 * d[i + 1] + 0.114 * d[i + 2];
    const b = 0.299 * fundo[i] + 0.587 * fundo[i + 1] + 0.114 * fundo[i + 2] + 1;
    const v = Math.min(255, (g / b) * 255);
    d[i] = d[i + 1] = d[i + 2] = v;
  }
  ctx.putImageData(img, 0, 0);
  return c;
}

function girar(fonte, graus) {
  const r = graus % 180 !== 0;
  const c = novoCanvas(r ? fonte.height : fonte.width, r ? fonte.width : fonte.height);
  const ctx = c.getContext("2d");
  ctx.translate(c.width / 2, c.height / 2);
  ctx.rotate((graus * Math.PI) / 180);
  ctx.drawImage(fonte, -fonte.width / 2, -fonte.height / 2);
  return c;
}

function reduzido(fonte, max = 1400) {
  const f = Math.min(1, max / Math.max(fonte.width, fonte.height));
  const c = novoCanvas(fonte.width * f, fonte.height * f);
  c.getContext("2d").drawImage(fonte, 0, 0, c.width, c.height);
  return c;
}

/** OCR com teste de rotação: se a leitura sair ruim, tenta a foto girada. */
async function ocrCanvas(canvas) {
  const w = await ocrWorker();
  const pronta = prepararParaOcr(canvas);
  let r = await w.recognize(pronta);
  if ((r.data.confidence || 0) >= 60) return r.data.text;
  relatar("Leitura fraca: testando a foto girada…");
  let melhor = { graus: 0, conf: r.data.confidence || 0 };
  const pequena = reduzido(pronta);
  for (const graus of [90, 270, 180]) {
    const t = await w.recognize(girar(pequena, graus));
    if ((t.data.confidence || 0) > melhor.conf + 10) melhor = { graus, conf: t.data.confidence };
  }
  if (melhor.graus) r = await w.recognize(girar(pronta, melhor.graus));
  return r.data.text;
}

async function abrirImagem(arquivo) {
  try {
    return await createImageBitmap(arquivo, { imageOrientation: "from-image" });
  } catch {
    const url = URL.createObjectURL(arquivo);
    try {
      const img = new Image();
      img.src = url;
      await img.decode();
      return img;
    } finally {
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    }
  }
}

// ------------------------------------------------------------------ PDF
/** Junta os pedaços de texto do pdf.js em linhas, pela posição na página. */
function montarLinhas(items) {
  const its = items
    .filter((it) => typeof it.str === "string" && it.str.trim())
    .map((it) => ({ s: it.str, x: it.transform[4], y: it.transform[5], h: Math.abs(it.transform[3]) || it.height || 8, w: it.width || 0 }))
    .sort((a, b) => b.y - a.y || a.x - b.x);
  // remove texto repetido no mesmo lugar (efeito de sombra em títulos)
  const vistos = new Set();
  for (let i = its.length - 1; i >= 0; i--) {
    const k = its[i].s + "|" + Math.round(its[i].x) + "|" + Math.round(its[i].y);
    if (vistos.has(k)) its.splice(i, 1); else vistos.add(k);
  }
  const linhas = [];
  for (const it of its) {
    const ult = linhas[linhas.length - 1];
    if (ult && Math.abs(ult.y - it.y) <= Math.max(2, Math.min(ult.h, it.h) * 0.45)) ult.itens.push(it);
    else linhas.push({ y: it.y, h: it.h, itens: [it] });
  }
  return linhas
    .map((l) => {
      l.itens.sort((a, b) => a.x - b.x);
      let txt = "", fim = null;
      for (const it of l.itens) {
        if (fim !== null && it.x - fim > Math.max(1, it.h * 0.15) && !txt.endsWith(" ") && !it.s.startsWith(" ")) txt += " ";
        txt += it.s;
        fim = it.x + it.w;
      }
      return txt.replace(/\s+/g, " ").trim();
    })
    .join("\n");
}

async function lerPdf(arquivo, nome, res) {
  const doc = await pdfjsLib.getDocument({ data: new Uint8Array(await arquivo.arrayBuffer()) }).promise;
  const OPS = pdfjsLib.OPS;
  for (let i = 1; i <= doc.numPages; i++) {
    relatar(`Lendo ${nome} — página ${i} de ${doc.numPages}…`);
    const pg = await doc.getPage(i);
    const tc = await pg.getTextContent();
    const texto = montarLinhas(tc.items);
    const uteis = texto.replace(/\s/g, "").length;
    let temImagem = false;
    if (uteis < 700) {
      const ops = await pg.getOperatorList();
      temImagem = ops.fnArray.some((f) => f === OPS.paintImageXObject || f === OPS.paintInlineImageXObject);
    }
    if (uteis < 150 || (temImagem && uteis < 700)) {
      relatar(`Reconhecendo texto (OCR) de ${nome} — página ${i}…`);
      try {
        const v0 = pg.getViewport({ scale: 1 });
        const vp = pg.getViewport({ scale: Math.min(5, 3000 / v0.width) });
        const c = novoCanvas(vp.width, vp.height);
        const ctx = c.getContext("2d");
        ctx.fillStyle = "#fff";
        ctx.fillRect(0, 0, c.width, c.height);
        await pg.render({ canvasContext: ctx, viewport: vp, canvas: c }).promise;
        const t = await ocrCanvas(c);
        if (t.replace(/\s/g, "").length > uteis) {
          res.paginas.push({ arquivo: nome, numero: i, texto: t, ocr: true });
          continue;
        }
      } catch (e) {
        res.avisos.push(`${nome} p.${i}: falha no OCR (${e.message || e}).`);
      }
    }
    res.paginas.push({ arquivo: nome, numero: i, texto, ocr: false });
  }
}

// ------------------------------------------------------------------ principal
const IMAGEM = /\.(jpe?g|png|webp|bmp|gif|tiff?|heic|heif)$/i;

/** arquivos: [{file, nome}] → {paginas, avisos} */
export async function extrair(arquivos, aoProgredir = () => {}) {
  relatar = aoProgredir;
  const res = { paginas: [], avisos: [] };
  for (const { file, nome } of arquivos) {
    const n = file.name.toLowerCase(), tipo = (file.type || "").toLowerCase();
    try {
      if (tipo === "application/pdf" || n.endsWith(".pdf")) {
        await lerPdf(file, nome, res);
      } else if (tipo.startsWith("image/") || IMAGEM.test(n)) {
        relatar(`Preparando ${nome}…`);
        let img;
        try { img = await abrirImagem(file); } catch { throw new Error("este navegador não abre esse formato de foto; envie como JPG"); }
        const c = novoCanvas(img.width, img.height);
        c.getContext("2d").drawImage(img, 0, 0);
        relatar(`Reconhecendo texto (OCR) de ${nome}…`);
        res.paginas.push({ arquivo: nome, numero: 1, texto: await ocrCanvas(c), ocr: true });
      } else if (n.endsWith(".docx")) {
        relatar(`Lendo ${nome}…`);
        await script(BASE + "mammoth.browser.min.js");
        const r = await window.mammoth.extractRawText({ arrayBuffer: await file.arrayBuffer() });
        res.paginas.push({ arquivo: nome, numero: 1, texto: r.value, ocr: false });
      } else if (/\.html?$/.test(n)) {
        const d = new DOMParser().parseFromString(await file.text(), "text/html");
        d.querySelectorAll("script,style").forEach((x) => x.remove());
        d.querySelectorAll("br,p,div,tr,li,h1,h2,h3,h4").forEach((x) => x.append("\n"));
        res.paginas.push({ arquivo: nome, numero: 1, texto: d.body ? d.body.textContent : "", ocr: false });
      } else if (tipo.startsWith("text/") || /\.(txt|csv|md)$/.test(n)) {
        res.paginas.push({ arquivo: nome, numero: 1, texto: await file.text(), ocr: false });
      } else if (n.endsWith(".doc")) {
        res.avisos.push(`${nome}: formato .doc antigo não é suportado; salve como .docx ou PDF.`);
      } else {
        res.avisos.push(`${nome}: formato não suportado.`);
      }
    } catch (e) {
      res.avisos.push(`${nome}: não foi possível ler (${e.message || e}).`);
    }
  }
  return res;
}

export async function encerrarOcr() {
  if (workerOcr) { const w = await workerOcr; await w.terminate(); workerOcr = null; }
}
