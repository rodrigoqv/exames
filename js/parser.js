// Transforma o texto dos laudos na transcrição do prontuário (sem internet, sem IA).
import { EXAMES, MODALIDADES, ORDEM, SIGLAS_EXTRAS } from "./regras.js";

// ------------------------------------------------------------------ utilidades
export function norm(s) {
  s = s.normalize("NFKD").replace(/[̀-ͯ]/g, "");
  s = s.replace(/º/g, "o").replace(/ª/g, "a").replace(/°/g, "o").replace(/[–—]/g, "-");
  return s.toLowerCase().replace(/[ \t ]+/g, " ").trim();
}
const limpaInicio = (s) => s.replace(/^[\s\-*•·>|_.:]+/, "");

const _EXAMES = EXAMES.map(([sig, pad, tipo, mil]) => [sig, new RegExp("^(?:" + pad + ")"), tipo, mil]);

const NUM = String.raw`(?:\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d+(?:[.,]\d+)?)`;
const RE_NUM = new RegExp(String.raw`(?<![\w/,.^])(` + NUM + String.raw`)(?![\w^]|[.,]\d)`, "g");
const RE_COMP = new RegExp(
  String.raw`^[\s:.\-]*(?:resultado\s*(?:60 minutos)?\s*[:.]*)?\s*(inferior|menor|<|superior|maior|>)\s*(?:a|que|ou igual a)?\s*:?\s*(` + NUM + ")"
);
const PULAR = /^(material|metodo|\[?data|coleta|amostra|liberad|unidade|exame realizado|local de|resultado anterior|$)/;
const PARAR = /^(valor|valores|refer|tabela|historico|nota|notas|obs|assinad|interpreta|normal\b|adultos?\b|homens?\b|mulheres?\b|criancas|recem|gestantes|categoria)/;
const ACEITA = new RegExp(String.raw`^(resultado|leitura|\(|<|>|inferior|superior|` + NUM + ")");

const DATA_RX = /(\d{1,2})\/(\d{1,2})\/(\d{2,4})/;
const DATA_RX_G = /(\d{1,2})\/(\d{1,2})\/(\d{2,4})/g;
const DATA_FORTE = /(data (da )?coleta|coletado em|data coleta|coleta\s*:|data do exame|data exame|data de instalacao|realizado em)\D{0,45}?(\d{1,2}\/\d{1,2}\/\d{2,4})/g;
const DATA_FRACA = /(\bdata\s*:\s*|data entrada\D{0,40}?)(\d{1,2}\/\d{1,2}\/\d{4})/g;
const DATA_PROIBIDA = /(nasc|emiss|liberad|impress|geracao|cadastro|assinad|\bdn\b|versao)/;
const QUAL_NEG = /(nao reagente|nao-reagente|negativo|nao detectad|ausente)/;
const QUAL_POS = /(\breagente\b|positivo|\bdetectado|presente)/;

function fmtNum(txt, milhar) {
  txt = txt.trim();
  if (/^\d{1,3}(?:\.\d{3})+(?:,\d+)?$/.test(txt) && (milhar || txt.includes(","))) return txt.replace(/\./g, "");
  if (txt.includes(",")) return txt;
  if (/^\d{1,3}(?:\.\d{3})+$/.test(txt) && milhar) return txt.replace(/\./g, "");
  return txt.replace(/\./g, ",");
}

function limparSegmento(s) {
  return s
    .replace(DATA_RX_G, " ")
    .replace(/\b\d{1,2}:\d{2}(:\d{2})?\b/g, " ")
    .replace(/\b1\s*[ao]?\s*hora\b/g, " ")
    .replace(/\b60\s*minutos\b/g, " ")
    .replace(/10\s*\^\s*\d+/g, " ")
    .replace(/\b25\s*-?\s*(\(oh\)|hidroxi)/g, " ")
    .replace(/\b1\s*(e|\/|-)\s*2\b/g, " ");
}

function valorNumerico(seg, tipo, milhar) {
  const s = limparSegmento(seg);
  const m = s.match(RE_COMP);
  if (m) return `${["inferior", "menor", "<"].includes(m[1]) ? "<" : ">"} ${fmtNum(m[2], milhar)}`;
  for (const n of s.matchAll(RE_NUM)) {
    const depois = s.slice(n.index + n[0].length, n.index + n[0].length + 3);
    if (tipo !== "pct" && /^\s*%/.test(depois)) continue;
    return fmtNum(n[1], milhar);
  }
  return null;
}

function valorQualitativo(seg) {
  const s = norm(seg);
  if (QUAL_NEG.test(s)) return "NR";
  if (QUAL_POS.test(s)) {
    const t = s.match(/(?<!\d)1\s*[:/]\s*(\d{1,5})/);
    return "R" + (t ? ` 1/${t[1]}` : "");
  }
  return null;
}

const RE_VALOR_ANTES = new RegExp(
  String.raw`^((?:(?:inferior|superior) a\s*)?` + NUM + String.raw`\s*[^\s\d]*|nao reagente|reagente|negativo|positivo)\s+(.*)$`
);

function casaExame(linhaN) {
  const base = limpaInicio(linhaN);
  for (const [sig, rx, tipo, mil] of _EXAMES) {
    const m = base.match(rx);
    if (m) return [sig, tipo, mil, base.slice(m[0].length).replace(/^[a-z]+/, "")]; // resto da palavra do nome
  }
  // layout com o valor antes do nome (ex.: "14,0 g/dL HEMOGLOBINA 11,5 a 15,0")
  const m = base.match(RE_VALOR_ANTES);
  if (m) {
    const resto = m[2];
    for (const [sig, rx, tipo, mil] of _EXAMES) {
      const m2 = resto.match(rx);
      if (m2) return [sig, tipo, mil, m[1] + " " + resto.slice(m2[0].length)];
    }
  }
  return null;
}
const ehTituloExame = (l) => casaExame(l) !== null;

const CORTE_REF = /(nao reagente|reagente|negativo|positivo|fracamente|moderadamente|fortemente|indeterminado)[\s.]*:/;
function cortarReferencia(c) {
  const m = c.match(CORTE_REF);
  return m ? c.slice(0, m.index) : c;
}

function dataIso(d) {
  const m = d.match(DATA_RX);
  if (!m) return null;
  const dia = +m[1], mes = +m[2];
  let ano = +m[3];
  if (ano < 100) ano += 2000;
  if (!(dia >= 1 && dia <= 31 && mes >= 1 && mes <= 12 && ano >= 1980 && ano <= 2100)) return null;
  return `${ano}-${String(mes).padStart(2, "0")}-${String(dia).padStart(2, "0")}`;
}
const dataBr = (iso) => iso.split("-").reverse().join("/");

// ------------------------------------------------------------------ datas
function datasDaPagina(linhasN) {
  const achadas = [];
  linhasN.forEach((ln0, i) => {
    let ln = ln0;
    if (!DATA_RX.test(ln) && i + 1 < linhasN.length && /(coleta|coletado|data do exame|data de instalacao)\b/.test(ln)) {
      ln = [ln, ...linhasN.slice(i + 1, i + 3)].join(" ");
    }
    for (const m of ln.matchAll(DATA_FORTE)) {
      const antes = ln.slice(Math.max(0, m.index - 25), m.index);
      if (!DATA_PROIBIDA.test(antes)) {
        const iso = dataIso(m[3]);
        if (iso) achadas.push([i, iso, 2]);
      }
    }
    if (!achadas.some((a) => a[0] === i)) {
      for (const m of ln.matchAll(DATA_FRACA)) {
        const antes = ln.slice(Math.max(0, m.index - 25), m.index);
        if (!DATA_PROIBIDA.test(antes + m[1])) {
          const iso = dataIso(m[2]);
          if (iso) achadas.push([i, iso, 1]);
        }
      }
    }
  });
  const fortes = achadas.filter((a) => a[2] === 2);
  return fortes.length ? fortes : achadas;
}

function dataParaLinha(i, datas) {
  if (!datas.length) return null;
  if (new Set(datas.map((d) => d[1])).size === 1) return datas[0][1];
  const anteriores = datas.filter((d) => d[0] <= i).map((d) => d[1]);
  if (anteriores.length) return anteriores[anteriores.length - 1];
  return datas.reduce((a, b) => (b[0] < a[0] ? b : a))[1];
}

// ------------------------------------------------------------------ paciente
const cap = (w) => (w.length > 2 ? w[0].toUpperCase() + w.slice(1).toLowerCase() : w.toLowerCase());
export function acharPacientes(texto) {
  const nomes = [];
  const rx = /(?:paciente|nome|exame de)\s*\.*\s*[:]\s*(?:\d+\s*-\s*)?([A-Za-zÀ-ÿ][A-Za-zÀ-ÿ' ]{5,60})/gim;
  for (const m of texto.matchAll(rx)) {
    const nome = m[1].split(/\s{2,}|\b(?:Idade|DN|Data|Sexo|Protocolo|CPF|Reg|Same|G[eê]nero|C[oó]d|C[oó]digo)\b/)[0].trim();
    if (nome.split(/\s+/).length >= 2 && !/(^|\s)(n[aã]o|m[eé]dico|identificad\w*|solicitante|exame)(\s|$)/i.test(nome)) {
      nomes.push(nome.split(/\s+/).map(cap).join(" "));
    }
  }
  const vistos = new Set(), unicos = [];
  for (const n of nomes) {
    const k = norm(n);
    if (!vistos.has(k)) { vistos.add(k); unicos.push(n); }
  }
  return unicos;
}

// ------------------------------------------------------------------ coletor
class Coletor {
  constructor() {
    this.porData = new Map();
    this.avisos = [];
    this.semValor = new Set();
    this.siglasExtras = new Set();
  }
  bloco(iso) {
    iso = iso || "0000-00-00";
    if (!this.porData.has(iso)) this.porData.set(iso, { labs: new Map(), imgs: [] });
    return this.porData.get(iso);
  }
  lab(iso, sigla, valor) {
    const b = this.bloco(iso);
    if (!b.labs.has(sigla)) {
      b.labs.set(sigla, valor);
      if (SIGLAS_EXTRAS.has(sigla)) this.siglasExtras.add(sigla);
    }
  }
  aviso(a) { if (!this.avisos.includes(a)) this.avisos.push(a); }
}

// ------------------------------------------------------------------ FAN, EFP, EAS
function lerFan(linhas, linhasN, i) {
  let titulo = null, padrao = null, neg = false;
  for (let k = i; k < Math.min(i + 30, linhas.length); k++) {
    const ln = linhasN[k];
    if (k > i + 1 && /^(anti.?dna|anti.?sm|anti.?rnp|c3|c4|fator reumat)/.test(limpaInicio(ln))) break;
    if (/triagem|diluid|referenc|consenso|www\./.test(ln)) continue;
    if (!titulo) {
      const t = ln.match(/(?<!\d)1\s*[:/]\s*(\d{2,5})/);
      if (t) titulo = "1/" + t[1];
    }
    if (!padrao) {
      const p = linhas[k].match(/padr[aã]o\s*[:.]?\s*(.+)/i);
      if (p && p[1].trim().length > 3) padrao = p[1].trim().replace(/\.+$/, "").toLowerCase();
    }
    if (/(resultado|anticorpos nucleares|fan)\W.*nao reagente/.test(ln) && !titulo) neg = true;
  }
  if (titulo) {
    if (padrao) padrao = padrao.replace(/\bac-?\s*(\d+)/g, (_, d) => "AC-" + d);
    return titulo + (padrao ? " " + padrao : "");
  }
  return neg ? "NR" : null;
}

function lerEfp(linhasN, i) {
  let gama = null, pico = null;
  for (let k = i; k < Math.min(i + 45, linhasN.length); k++) {
    const b = limpaInicio(linhasN[k]);
    if (gama === null && /^gama( globulina)?\b(?!.*percentual)/.test(b)) gama = valorNumerico(b.slice(4), "num", false);
    if (/^(pico monoclonal|componente monoclonal)/.test(b)) {
      const resto = linhasN.slice(k, k + 2).join(" ");
      pico = /nao detect|ausente|nao observ/.test(resto) ? "sem pico monoclonal" : "pico monoclonal presente";
    }
  }
  if (gama === null && pico === null) return null;
  return [gama ? `gama ${gama}` : null, pico].filter(Boolean).join(", ");
}

const EAS_ITENS = [
  ["proteina", "proteína"], ["glicose", "glicose"], ["(hemoglobina|sangue)", "hemoglobina"],
  ["(corpos cetonicos|cetonas)", "cetonas"], ["nitrito", "nitrito"],
  ["(pigmentos biliares|bilirrubina)", "bilirrubina"], ["(esterase|leucocitos esterase)", "esterase leucocitária"],
];
function lerEas(linhasN, i) {
  const achados = [];
  for (let k = i + 1; k < Math.min(i + 45, linhasN.length); k++) {
    const b = limpaInicio(linhasN[k]);
    if (/^(assinad|responsavel|sedimento|$)/.test(b) && k > i + 12) break;
    for (const [rx, nome] of EAS_ITENS) {
      const m = b.match(new RegExp("^" + rx + "\\b"));
      if (!m) continue;
      const resto = b.slice(m[0].length);
      const primeiro = (resto.match(/negativo/g) || []).length >= 2 ? resto.split("negativo")[0] : resto;
      if (/positiv|presente|\+|tracos/.test(primeiro) && !/^\s*negativ/.test(resto)) {
        const q = primeiro.match(/(\+{1,4}|tracos|positivo|presente)/);
        achados.push(`${nome} ${q ? q[1].replace("tracos", "traços") : "+"}`);
      }
    }
  }
  return achados.length ? ": " + [...new Set(achados)].join("; ") : "normal";
}

// ------------------------------------------------------------------ laboratório
function processarLaboratorio(linhas, isoPorLinha, col) {
  const linhasN = linhas.map(norm);
  let secaoUrina = false;
  const easFeito = new Set();
  let i = 0;
  while (i < linhasN.length) {
    const ln = linhasN[i];
    const base = limpaInicio(ln);
    const iso = isoPorLinha(i);

    if (/^(historico|resultados anteriores|evolucao do paciente)/.test(base)) {
      i += 1;
      const ini = i;
      while (i < linhasN.length && i <= ini + 3 && /^(data|resultado|\d{1,2}\/\d{1,2})/.test(limpaInicio(linhasN[i]))) i += 1;
      continue;
    }

    if (/^(urina tipo|eas\b|sumario de urina|urina rotina|urinalise|exame de urina|elementos anormais)/.test(base)) {
      if (!easFeito.has(iso)) { col.lab(iso, "EAS", lerEas(linhasN, i)); easFeito.add(iso); }
      secaoUrina = true;
      i += 1;
      continue;
    }
    if (secaoUrina) {
      if (/^(assinad|responsavel|local de execu)/.test(base) ||
          (ehTituloExame(ln) && !/^(proteina|glicose|hemoglobina|leucocitos|hemacias|nitrito|bilirrubina|cetona|corpos|pigmentos|densidade|ph\b|cor\b|aspecto|celulas|cilindros|cristais|bacterias|muco|urobilinogenio)/.test(base))) {
        secaoUrina = false;
      } else { i += 1; continue; }
    }

    if (/^(fan\b|fator antinuclear|pesquisa de anticorpos? anti.?nucleo|anticorpos? anti.?nucleo|pesquisa de autoanticorpos|fan - pesquisa)/.test(base)) {
      const v = lerFan(linhas, linhasN, i);
      if (v) col.lab(iso, "FAN", v);
      i += 1;
      continue;
    }
    if (/^(eletroforese de proteinas|eletroforese proteinas|eletroforese de proteinas sericas)/.test(base)) {
      const v = lerEfp(linhasN, i);
      if (v) { col.lab(iso, "EFP", v); col.siglasExtras.add("EFP"); }
    }

    const achado = casaExame(ln);
    if (!achado) { i += 1; continue; }
    const [sigla, tipo, milhar, resto] = achado;
    if (sigla === "Alb" && /percentual/.test(resto)) { i += 1; continue; }

    // resto da linha + próximas linhas úteis ("Resultado:" primeiro; referência por último)
    const diretas = [], rotuladas = [], livres = [];
    let parou = false;
    let k = i + 1;
    while (k < linhasN.length && k <= i + 14) {
      let b = limpaInicio(linhasN[k]);
      if (ehTituloExame(linhasN[k]) && !ACEITA.test(b)) break;
      if (/^(assinad|liberado por|responsavel|historico|_{5,})/.test(b)) break;
      if (/(superior|inferior)\s*a?\s*$/.test(b) && k + 1 < linhasN.length && new RegExp(String.raw`^\s*` + NUM).test(linhasN[k + 1])) {
        diretas.unshift(b.replace(/^.*?((superior|inferior)\s*a?\s*)$/, "$1") + " " + linhasN[k + 1].trim());
        k += 2;
        continue;
      }
      if (/^(resultado\b|leitura\b|conclusao\b|amostra nao reagente|amostra reagente)/.test(b)) {
        const prox = k + 1 < linhasN.length ? limpaInicio(linhasN[k + 1]) : "";
        if (prox && !ehTituloExame(prox) && !PARAR.test(prox) && !PULAR.test(prox)) b = b + " " + prox;
        rotuladas.push(b);
      } else if (k <= i + 2 && new RegExp("^(" + NUM + String.raw`)\s*\D`).test(b) &&
                 new RegExp(String.raw`resultado|^` + NUM + String.raw`\s*[^\s\d]*\s*$`).test(b)) {
        diretas.push(b);
      } else if (k <= i + 2 && new RegExp(String.raw`^((inferior|superior) a ` + NUM + String.raw`|nao reagente|reagente)\b.*resultado`).test(b)) {
        diretas.push(b);
      } else if (PARAR.test(b)) {
        parou = true;
      } else if (!PULAR.test(b) && !parou && k <= i + 4) {
        livres.push(b);
      }
      k += 1;
    }
    const cand = [resto, ...diretas, ...rotuladas, ...livres].map(cortarReferencia);
    // "Superior a" sem número na linha do título e o número numa linha abaixo
    const comp = cand[0].match(/\b(superior|inferior) a\b(?!.*\d)/);
    if (comp) {
      const comNum = cand.slice(1).find((c) => new RegExp("^" + NUM).test(c));
      if (comNum) cand[0] = comp[1] + " a " + comNum;
    }
    for (let n = 0; n < cand.length - 1; n++) {
      if (/(superior|inferior)\s*a?\s*$/.test(cand[n]) && new RegExp("^" + NUM).test(cand[n + 1])) cand[n] = cand[n] + " " + cand[n + 1];
    }

    let valor = null;
    if (tipo === "qual") {
      for (const c of [...cand.filter((x) => /^(resultado|conclusao|amostra)/.test(x)), ...cand]) {
        valor = valorQualitativo(c);
        if (valor) break;
      }
      if (!valor) {
        for (const c of [...cand.slice(1), ...cand.slice(0, 1)]) {
          valor = valorNumerico(c.replace(/^(resultado|leitura|indice)\s*[:.]*/, ""), "num", milhar);
          if (valor) break;
        }
      }
    } else {
      for (const c of cand) {
        valor = valorNumerico(c.replace(/^(resultado|leitura)\s*(60 minutos)?\s*[:.]*/, ""), tipo, milhar);
        if (valor) break;
        if (/(nao reagente|negativo|reagente|positivo)/.test(c)) {
          valor = valorQualitativo(c);
          if (valor) break;
        }
      }
    }

    if (valor) {
      if (sigla === "PCR") {
        const janela = [resto, ...cand.slice(0, 3)].join(" ");
        if (/mg\s*\/\s*dl/.test(janela)) valor += "mg/dl";
        else if (/mg\s*\/\s*l\b/.test(janela)) valor += "mg/l";
      } else if (sigla === "HbA1c" && !valor.endsWith("%")) {
        valor += "%";
      } else if ((sigla === "Leuc" || sigla === "PQT") && /^\d{1,3}(,\d+)?$/.test(valor)) {
        col.aviso(`${sigla} ${valor}: o laudo parece usar milhares (x10³). Conferir.`);
      }
      if (sigla === "Creatina") col.aviso("O laudo traz CREATINA (não creatinina). Conferir.");
      col.lab(iso, sigla, valor);
    } else {
      col.semValor.add(sigla);
    }
    i += 1;
  }
}

// ------------------------------------------------------------------ imagem
const TITULO_IMG = /^(ultrassonografia|ultra-?sonografia|ultrassom|ecografia|usg\b|us\s*-|ressonancia magnetica|rm\s*-|tomografia|angiotomografia|radiografia|raio.?x|rx\s*-|densitometria|ecocardiograma|eletroneuromiografia|relatorio de monitorizacao ambulatorial|eletrocardiograma)/;
const CONCLUSAO = /^(conclus|impress(ao|oes)\s*(diagnostica)?|opiniao|parecer|diagnostico)/;
const FIM_LAUDO = /^(documentacao|recife|sao paulo|goiania|laudo assinado|assinado|dr\.?\s|dra\.?\s|dr\(a\)|crm|rqe|medico|liberado|nota\b|a interpretacao|este laudo|este e um exame|exame realizado|1a versao|endereco|telefone|diretor|responsavel|caso queira|falar com|www\.|\d{1,2}\/\d{1,2}\/\d{4}$)/;
const FIM_DENTRO = /(\bcrm\b|\brqe\b|radiologista|whatsapp|sapp\b|\.med\.br|\.com|www|assinad|telefone|\(\d{2}\)\s*\d|diretor tecnico)/;
const ACHADOS = /(sinovite|tenossinovite|derrame|edema|eros|tendinopatia|tendinose|bursite|rotura|ruptura|nodul|calcifica|artrose|osteofit|espessamento|cist|fratura|lesao|atelect|persistencia|epicondil|rizartrose|subluxa|irregularidade|hipoecogenic|degenera|esclerose|osteopenia|osteoporose|estenose|protrus|hernia|abaulamento|aumento|reducao)/;
const NEGATIVOS = /^(ausencia|sem\b|demais|nao ha|nao se|nao foram|tendoes? .* preservad|preservad|normal)/;

function tituloParaSigla(original) {
  const t = norm(original);
  let mod = null;
  for (const [rx, sig] of MODALIDADES) if (new RegExp(rx).test(t)) { mod = sig; break; }
  if (mod === "MAPA") return "MAPA";
  const saida = [];
  for (const w of original.trim().split(/\s+/)) {
    const wn = norm(w).replace(/^[,.:;()]+|[,.:;()]+$/g, "");
    if (["tecnica", "metodo", "analise", "integrada", "laudo", "indicacao"].includes(wn)) break;
    if (!wn || ["-", "do", "da", "dos", "das", "de", "magnetica", "computadorizada", "digital", "articular"].includes(wn) ||
        /^(ultrassonografia|ultra-?sonografia|ultrassom|ecografia|usg|us|ressonancia|tomografia|radiografia|raio-?x|rx|rm|tc|densitometria|ecocardiograma|eletroneuromiografia|ossea)$/.test(wn)) continue;
    if (/^direit/.test(wn)) saida.push("D");
    else if (/^esquerd/.test(wn)) saida.push("E");
    else if (wn === "com") saida.push("c/");
    else if (wn === "doppler") saida.push("Doppler");
    else saida.push(w.toLowerCase().replace(/^[,.:;]+|[,.:;]+$/g, ""));
  }
  return (mod || "Exame") + (saida.length ? " " + saida.join(" ") : "");
}

function lerMapa(t) {
  const par = (rot) => { const m = t.match(new RegExp(rot + String.raw`\s*:?\s*(\d{2,3})\s*/\s*(\d{2,3})`)); return m ? `${m[1]}/${m[2]}` : null; };
  const tot = par("periodo total"), vig = par("periodo da vigilia"), sono = par("periodo do sono");
  const desc = t.match(/descenso noturno\s*:?\s*(\d{1,2})\s*%\s*\/\s*(\d{1,2})\s*%/);
  const tipo = t.match(/\(\s*x\s*\)\s*(?:[^.\n]*?)\.\s*(ausente|atenuado|fisiologico|acentuado)/);
  const concl = t.match(/conclus[^\n]*\n+\s*([^\n]+)/);
  const partes = [];
  if (tot) partes.push(`24h ${tot}`);
  if (vig) partes.push(`vigília ${vig}`);
  if (sono) partes.push(`sono ${sono}`);
  const d = [];
  if (desc) d.push(`${desc[1]}%/${desc[2]}%`);
  if (tipo) d.push(tipo[1].replace("fisiologico", "fisiológico"));
  if (d.length) partes.push("descenso " + d.join(" "));
  let txt = partes.join(", ");
  if (concl) txt = (txt ? txt + "; " : "") + concl[1].trim().replace(/\.+$/, "").replace("pressao arterial", "PA");
  return txt || null;
}

const POUCAS = new Set(["de", "da", "do", "e", "a", "o", "em", "no", "na", "c", "se", "os", "as", "ao", "à", "ou"]);
function ruido(f) {
  const pal = f.match(/[A-Za-zÀ-ÿ]+/g) || [];
  if (!pal.length) return true;
  return pal.filter((w) => w.length <= 2 && !POUCAS.has(w.toLowerCase())).length / pal.length > 0.25;
}

function processarImagem(texto, iso, col) {
  const linhas = texto.split("\n");
  const linhasN = linhas.map(norm);
  const idxT = linhasN.findIndex((l) => TITULO_IMG.test(limpaInicio(l)));
  if (idxT < 0) return;
  let titulo = linhas[idxT].trim();
  if (titulo.endsWith("-") && idxT + 1 < linhas.length) titulo += " " + linhas[idxT + 1].trim();
  const sigla = tituloParaSigla(titulo);

  if (sigla === "MAPA") {
    const v = lerMapa(linhasN.join("\n"));
    col.bloco(iso).imgs.push(v ? `MAPA: ${v}` : "MAPA: ver laudo");
    if (!v) col.aviso("MAPA: não consegui ler as médias. Conferir.");
    return;
  }

  // Laudo completo: tudo entre o título e a assinatura, sem cabeçalhos/rodapés repetidos.
  const CABECALHO = /^(paciente|nome|exame de|ao dr|data|dt\.?\s|idade|sexo|nascimento|dn\b|medico solicitante|solicitante|requisitante|convenio|plano|atendimento|pedido|os\b|codigo|cod\.|protocolo|prontuario|registro|unidade|origem|pagina|pag\.|folha|\d+\s*\/\s*\d+$|\d+\s*de\s*\d+$)/;
  const ASSINATURA = /^(dr\.?\s|dra\.?\s|dr\(a\)|crm|rqe|laudo assinado|assinado|medico radiologista|radiologista)|\bcrm\b|\brqe\b|assinad/;
  const SECAO = /^(tecnica|metodo|metodologia|indicacao|indicacao clinica|informacoes clinicas|dados clinicos|historia|comparacao|analise|relatorio|achados|descricao|laudo|resultado|conclus|impress(ao|oes)|opiniao|parecer|diagnostico|observac|nota)\b[^:]{0,40}:?\s*$/;
  const tituloN = limpaInicio(norm(titulo));
  const paragrafos = [];
  let atual = "", viuConclusao = false;
  const fecha = () => { if (atual.trim()) paragrafos.push(atual.trim()); atual = ""; };
  for (let i = idxT + 1; i < linhas.length; i++) {
    const bruta = linhas[i].trim();
    const b = limpaInicio(norm(bruta));
    if (!b) { fecha(); continue; }
    if (b === tituloN || (titulo.endsWith("-") && i === idxT + 1)) continue;
    if (CONCLUSAO.test(b)) viuConclusao = true;
    if (ASSINATURA.test(b)) { if (viuConclusao || paragrafos.length >= 3) break; fecha(); continue; }
    if (FIM_DENTRO.test(b) || FIM_LAUDO.test(b) && !CONCLUSAO.test(b) && !/^(exame realizado|este exame|nota\b)/.test(b)) { fecha(); continue; }
    if (CABECALHO.test(b) && bruta.length < 120 && !paragrafos.length && !atual) continue;
    if (CABECALHO.test(b) && /:\s*\S/.test(bruta) && bruta.length < 90) { fecha(); continue; }
    if (ruido(bruta) && bruta.length < 60) continue;
    const ehSecao = SECAO.test(b) || (/:\s*$/.test(bruta) && bruta.length < 60);
    const marcador = /^[-•*]\s*/.test(bruta) || /^\d{1,2}[.)]\s/.test(bruta);
    if (ehSecao) { fecha(); paragrafos.push(bruta.replace(/\s*:?\s*$/, ":")); continue; }
    if (marcador || (atual && /[.;:]$/.test(atual.trim()))) fecha();
    atual = (atual + " " + bruta).replace(/\s+/g, " ");
  }
  fecha();
  // remove repetições (cabeçalho de página repetido) mantendo a ordem
  const vistos = new Set();
  const corpo = paragrafos.filter((p) => { const k = norm(p); if (vistos.has(k) && k.length > 3) return false; vistos.add(k); return true; })
    .filter((p) => !/(acesse|digitadas|impressas|documenta[cç][aã]o dispon)/i.test(p));
  // tira títulos de seção soltos no fim
  const lixoFinal = (p) => /:$/.test(p) || p.length < 25 && !/\.$/.test(p) || !/[a-zà-ÿ]/.test(p) || /falar com|central de atendimento/i.test(p);
  while (corpo.length && lixoFinal(corpo[corpo.length - 1])) corpo.pop();
  if (corpo.length) {
    col.bloco(iso).imgs.push(`${sigla}:\n` + corpo.join("\n"));
  } else {
    col.bloco(iso).imgs.push(`${sigla}: ver laudo`);
    col.aviso(`${sigla}: não consegui ler o texto do laudo. Conferir.`);
  }
}

// ------------------------------------------------------------------ principal
function ehPaginaImagem(linhasN) {
  return linhasN.slice(0, 45).some((l) => { const b = limpaInicio(l); return TITULO_IMG.test(b) && b.length < 140; });
}
const contagem = (col) => [...col.porData.values()].reduce((s, b) => s + b.labs.size + b.imgs.length, 0);

function processarGrupo(arquivo, tipo, pags, col, ultimaData) {
  if (pags.some((p) => p.ocr)) col.aviso(`${arquivo}: lido por OCR (foto/escaneado). Confira os números com atenção.`);
  if (tipo === "img") {
    const linhas = pags.map((p) => p.texto).join("\n").split("\n");
    const inicios = [];
    linhas.forEach((l, i) => { if (TITULO_IMG.test(limpaInicio(norm(l))) && l.length < 140) inicios.push(i); });
    let cortes = [];
    for (const i of inicios) if (!cortes.length || i - cortes[cortes.length - 1] > 6) cortes.push(i);
    if (!cortes.length) cortes = [0];
    if (cortes.some((c) => /monitorizacao ambulatorial|m\.a\.p\.a/.test(norm(linhas[c])))) cortes = cortes.slice(0, 1);
    cortes.forEach((ini, n) => {
      const inicioReal = n ? cortes[n - 1] : 0;
      const fim = n + 1 < cortes.length ? cortes[n + 1] : linhas.length;
      const cabIni = n === 0 ? 0 : Math.max(inicioReal, ini - 14);
      const datas = datasDaPagina(linhas.slice(cabIni, fim).map(norm));
      const iso = datas.length ? datas[0][1] : ultimaData.get(arquivo);
      processarImagem(linhas.slice(ini, fim).join("\n"), iso, col);
      if (iso) ultimaData.set(arquivo, iso);
    });
  } else {
    for (const p of pags) {
      const linhas = p.texto.split("\n");
      const datas = datasDaPagina(linhas.map(norm));
      const fallback = ultimaData.get(arquivo);
      if (datas.length) ultimaData.set(arquivo, datas[datas.length - 1][1]);
      processarLaboratorio(linhas, (i) => dataParaLinha(i, datas) || fallback, col);
    }
  }
}

export function transcrever(paginas, avisosExtracao = []) {
  const col = new Coletor();
  avisosExtracao.forEach((a) => col.aviso(a));
  const pacientes = acharPacientes(paginas.map((p) => p.texto).join("\n"));
  if (pacientes.length) {
    const arquivos = [...new Set(paginas.map((p) => p.arquivo))];
    const semNome = arquivos.filter((a) => !acharPacientes(paginas.filter((p) => p.arquivo === a).map((p) => p.texto).join("\n")).length);
    if (semNome.length) col.aviso("Nome do paciente não encontrado em: " + semNome.join(", ") + ". Confira se é o mesmo paciente.");
  }
  const ultimaData = new Map();
  const grupos = [];
  for (const p of paginas) {
    const ln = p.texto.split("\n").map(norm);
    const tipo = ehPaginaImagem(ln) ? "img" : "lab";
    const ult = grupos[grupos.length - 1];
    if (ult && ult[0] === p.arquivo && ult[1] === "img" && (tipo === "img" || !ln.slice(0, 40).some((x) => casaExame(x)))) {
      ult[2].push(p);
      continue;
    }
    grupos.push([p.arquivo, tipo, [p]]);
  }
  const porArquivo = new Map();
  for (const [arquivo, tipo, pags] of grupos) {
    const antes = contagem(col);
    processarGrupo(arquivo, tipo, pags, col, ultimaData);
    porArquivo.set(arquivo, (porArquivo.get(arquivo) || 0) + contagem(col) - antes);
  }
  for (const [arquivo, n] of porArquivo) if (n === 0) col.aviso(`${arquivo}: nenhum exame reconhecido neste arquivo. Conferir manualmente.`);

  if (pacientes.length > 1) col.aviso("Mais de um nome de paciente nos arquivos: " + pacientes.join(" / ") + ". Conferir.");
  const blocos = [];
  const isos = [...col.porData.keys()].sort((a, b) => (a === "0000-00-00") - (b === "0000-00-00") || (a < b ? -1 : a > b ? 1 : 0));
  for (const iso of isos) {
    const b = col.porData.get(iso);
    if (!b.labs.size && !b.imgs.length) continue;
    const linhas = [iso !== "0000-00-00" ? dataBr(iso) : "Data não identificada"];
    if (b.labs.size) {
      const pos = (k) => (ORDEM.includes(k) ? ORDEM.indexOf(k) : 999);
      const ordem = [...b.labs.entries()].sort((x, y) => pos(x[0]) - pos(y[0]));
      linhas.push(ordem.map(([k, v]) => (v.startsWith(":") ? k + v : `${k} ${v}`)).join("    "));
    }
    linhas.push(...b.imgs);
    blocos.push(linhas.join("\n"));
  }
  if (col.porData.has("0000-00-00")) col.aviso("Alguns exames ficaram sem data de coleta identificada.");
  const achados = new Set([...col.porData.values()].flatMap((b) => [...b.labs.keys()]));
  const faltou = [...col.semValor].filter((s) => !achados.has(s)).sort();
  if (faltou.length) col.aviso("Exame citado mas sem valor encontrado: " + faltou.join(", ") + ". Conferir no laudo.");
  if (col.siglasExtras.size) col.aviso("Siglas fora da lista principal: " + [...col.siglasExtras].sort().join(", ") + ".");
  return { paciente: pacientes.join(" / "), texto: blocos.join("\n\n"), avisos: col.avisos };
}
