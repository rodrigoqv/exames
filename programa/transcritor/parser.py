"""Transforma o texto dos laudos na transcrição do prontuário (sem internet)."""

import re
import unicodedata
from collections import OrderedDict

from .regras import EXAMES, MODALIDADES, ORDEM, SIGLAS_EXTRAS

# ------------------------------------------------------------------ utilidades


def norm(s):
    """minúsculas, sem acentos, espaços simples."""
    s = unicodedata.normalize("NFKD", s)
    s = "".join(c for c in s if not unicodedata.combining(c))
    s = s.replace("º", "o").replace("ª", "a").replace("°", "o").replace("–", "-").replace("—", "-")
    return re.sub(r"[ \t ]+", " ", s.lower()).strip()


def limpa_inicio(s):
    return re.sub(r"^[\s\-\*•·>|_.:]+", "", s)


_EXAMES = [(sig, re.compile(r"^" + pad), tipo, mil) for sig, pad, tipo, mil in EXAMES]

NUM = r"(?:\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d+(?:[.,]\d+)?)"
RE_NUM = re.compile(r"(?<![\w/,.^])(" + NUM + r")(?![\w^]|[.,]\d)")
RE_COMP = re.compile(
    r"^[\s:.\-]*(?:resultado\s*(?:60 minutos)?\s*[:.]*)?\s*(inferior|menor|<|superior|maior|>)\s*(?:a|que|ou igual a)?\s*:?\s*(" + NUM + r")"
)

PULAR = re.compile(r"^(material|metodo|\[?data|coleta|amostra|liberad|unidade|exame realizado|local de|resultado anterior|$)")
PARAR = re.compile(r"^(valor|valores|refer|tabela|historico|nota|notas|obs|assinad|interpreta|normal\b|adultos?\b|homens?\b|mulheres?\b|criancas|recem|gestantes|categoria)")
ACEITA = re.compile(r"^(resultado|leitura|\(|<|>|inferior|superior|" + NUM + r")")

DATA_RX = re.compile(r"(\d{1,2})/(\d{1,2})/(\d{2,4})")
DATA_FORTE = re.compile(
    r"(data (da )?coleta|coletado em|data coleta|coleta\s*:|data do exame|data exame|data de instalacao|realizado em)\D{0,45}?(\d{1,2}/\d{1,2}/\d{2,4})"
)
DATA_FRACA = re.compile(r"(\bdata\s*:\s*|data entrada\D{0,40}?)(\d{1,2}/\d{1,2}/\d{4})")
DATA_PROIBIDA = re.compile(r"(nasc|emiss|liberad|impress|geracao|cadastro|assinad|\bdn\b|versao)")

QUAL_NEG = re.compile(r"(nao reagente|nao-reagente|negativo|nao detectad|ausente)")
QUAL_POS = re.compile(r"(\breagente\b|positivo|\bdetectado|presente)")


def fmt_num(txt, milhar):
    txt = txt.strip()
    if re.fullmatch(r"\d{1,3}(?:\.\d{3})+(?:,\d+)?", txt) and (milhar or "," in txt):
        return txt.replace(".", "")
    if "," in txt:
        return txt
    if re.fullmatch(r"\d{1,3}(?:\.\d{3})+", txt) and milhar:
        return txt.replace(".", "")
    return txt.replace(".", ",")


def limpar_segmento(s):
    s = DATA_RX.sub(" ", s)
    s = re.sub(r"\b\d{1,2}:\d{2}(:\d{2})?\b", " ", s)
    s = re.sub(r"\b1\s*[a°o]?\s*hora\b", " ", s)
    s = re.sub(r"\b60\s*minutos\b", " ", s)
    s = re.sub(r"10\s*\^\s*\d+", " ", s)
    s = re.sub(r"\b25\s*-?\s*(\(oh\)|hidroxi)", " ", s)
    s = re.sub(r"\b1\s*(e|/|-)\s*2\b", " ", s)  # HIV 1 e 2
    return s


def valor_numerico(seg, tipo, milhar):
    s = limpar_segmento(seg)
    m = RE_COMP.match(s)
    if m:
        sinal = "<" if m.group(1) in ("inferior", "menor", "<") else ">"
        return f"{sinal} {fmt_num(m.group(2), milhar)}"
    for m in RE_NUM.finditer(s):
        depois = s[m.end():m.end() + 3]
        if tipo != "pct" and re.match(r"\s*%", depois):
            continue
        return fmt_num(m.group(1), milhar)
    return None


def valor_qualitativo(seg):
    s = norm(seg)
    if QUAL_NEG.search(s):
        return "NR"
    if QUAL_POS.search(s):
        t = re.search(r"(?<!\d)1\s*[:/]\s*(\d{1,5})", s)
        return "R" + (f" 1/{t.group(1)}" if t else "")
    return None


RE_VALOR_ANTES = re.compile(
    r"^((?:(?:inferior|superior) a\s*)?" + NUM + r"\s*[^\s\d]*|nao reagente|reagente|negativo|positivo)\s+(.*)$"
)


def casa_exame(linha_n):
    base = limpa_inicio(linha_n)
    for sig, rx, tipo, mil in _EXAMES:
        m = rx.match(base)
        if m:
            return sig, tipo, mil, re.sub(r"^[a-z]+", "", base[m.end():])  # resto da palavra do nome
    # layout com o valor antes do nome (ex.: "14,0 g/dL HEMOGLOBINA 11,5 a 15,0")
    m = RE_VALOR_ANTES.match(base)
    if m:
        resto_linha = m.group(2)
        for sig, rx, tipo, mil in _EXAMES:
            m2 = rx.match(resto_linha)
            if m2:
                return sig, tipo, mil, m.group(1) + " " + resto_linha[m2.end():]
    return None


CORTE_REF = re.compile(r"(nao reagente|reagente|negativo|positivo|fracamente|moderadamente|fortemente|indeterminado)[\s.]*:")


def cortar_referencia(c):
    m = CORTE_REF.search(c)
    return c[:m.start()] if m else c


def data_iso(d):
    m = DATA_RX.search(d)
    if not m:
        return None
    dia, mes, ano = int(m.group(1)), int(m.group(2)), int(m.group(3))
    if ano < 100:
        ano += 2000
    if not (1 <= dia <= 31 and 1 <= mes <= 12 and 1980 <= ano <= 2100):
        return None
    return f"{ano:04d}-{mes:02d}-{dia:02d}"


def data_br(iso):
    a, m, d = iso.split("-")
    return f"{d}/{m}/{a}"


# ------------------------------------------------------------------ datas


def datas_da_pagina(linhas_n):
    """Lista (índice_da_linha, data_iso, força) das datas de coleta/exame."""
    achadas = []
    for i, ln in enumerate(linhas_n):
        if not DATA_RX.search(ln) and i + 1 < len(linhas_n) and re.search(r"(coleta|coletado|data do exame|data de instalacao)\b", ln):
            ln = " ".join([ln] + linhas_n[i + 1:i + 3])
        for m in DATA_FORTE.finditer(ln):
            antes = ln[max(0, m.start() - 25):m.start()]
            if not DATA_PROIBIDA.search(antes):
                iso = data_iso(m.group(3))
                if iso:
                    achadas.append((i, iso, 2))
        if not any(a[0] == i for a in achadas):
            for m in DATA_FRACA.finditer(ln):
                antes = ln[max(0, m.start() - 25):m.start()]
                if not DATA_PROIBIDA.search(antes + m.group(1)):
                    iso = data_iso(m.group(2))
                    if iso:
                        achadas.append((i, iso, 1))
    fortes = [a for a in achadas if a[2] == 2]
    return fortes or achadas


def data_para_linha(i, datas):
    if not datas:
        return None
    distintas = {d for _, d, _ in datas}
    if len(distintas) == 1:
        return datas[0][1]
    anteriores = [d for j, d, _ in datas if j <= i]
    if anteriores:
        return anteriores[-1]
    return min(datas, key=lambda x: x[0])[1]


# ------------------------------------------------------------------ paciente


def achar_pacientes(texto):
    nomes = []
    for m in re.finditer(r"(?im)(?:paciente|nome|exame de)\s*\.*\s*[:]\s*(?:\d+\s*-\s*)?([A-Za-zÀ-ÿ][A-Za-zÀ-ÿ' ]{5,60})", texto):
        nome = re.split(r"\s{2,}|\b(?:Idade|DN|Data|Sexo|Protocolo|CPF|Reg|Same|G[eê]nero|C[oó]d|C[oó]digo)\b", m.group(1))[0].strip()
        if len(nome.split()) >= 2 and not re.search(r"(?i)\b(n[aã]o|m[eé]dico|identificad|solicitante|exame)\b", nome):
            nomes.append(" ".join(w.capitalize() if len(w) > 2 else w.lower() for w in nome.split()))
    vistos, unicos = set(), []
    for n in nomes:
        k = norm(n)
        if k not in vistos:
            vistos.add(k)
            unicos.append(n)
    return unicos


# ------------------------------------------------------------------ laboratório


class Coletor:
    def __init__(self):
        self.porData = OrderedDict()  # iso -> {"labs": OrderedDict, "imgs": []}
        self.avisos = []
        self.sem_valor = set()
        self.siglas_extras = set()

    def bloco(self, iso):
        iso = iso or "0000-00-00"
        if iso not in self.porData:
            self.porData[iso] = {"labs": OrderedDict(), "imgs": []}
        return self.porData[iso]

    def lab(self, iso, sigla, valor):
        b = self.bloco(iso)
        if sigla not in b["labs"]:
            b["labs"][sigla] = valor
            if sigla in SIGLAS_EXTRAS:
                self.siglas_extras.add(sigla)

    def aviso(self, a):
        if a not in self.avisos:
            self.avisos.append(a)


def eh_titulo_exame(linha_n):
    return casa_exame(linha_n) is not None


def ler_fan(linhas, linhas_n, i):
    titulo = padrao = None
    neg = False
    for k in range(i, min(i + 30, len(linhas))):
        ln = linhas_n[k]
        if k > i + 1 and re.match(r"^(anti.?dna|anti.?sm|anti.?rnp|c3|c4|fator reumat)", limpa_inicio(ln)):
            break
        if re.search(r"triagem|diluid|referenc|consenso|www\.", ln):
            continue
        if not titulo:
            t = re.search(r"(?<!\d)1\s*[:/]\s*(\d{2,5})", ln)
            if t:
                titulo = "1/" + t.group(1)
        if not padrao:
            p = re.search(r"padr[aã]o\s*[:.]?\s*(.+)", linhas[k], flags=re.I)
            if p and len(p.group(1).strip()) > 3:
                padrao = p.group(1).strip().rstrip(".").lower()
        if re.search(r"(resultado|anticorpos nucleares|fan)\W.*nao reagente", ln) and not titulo:
            neg = True
    if titulo:
        if padrao:
            padrao = re.sub(r"\bac-?\s*(\d+)", lambda m: "AC-" + m.group(1), padrao)
        return "FAN " + titulo + (" " + padrao if padrao else "")
    if neg:
        return "FAN NR"
    return None


def ler_efp(linhas_n, i):
    gama = None
    pico = None
    for k in range(i, min(i + 45, len(linhas_n))):
        b = limpa_inicio(linhas_n[k])
        if gama is None and re.match(r"^gama( globulina)?\b(?!.*percentual)", b):
            gama = valor_numerico(b[4:], "num", False)
        if re.match(r"^(pico monoclonal|componente monoclonal)", b):
            resto = " ".join(linhas_n[k:k + 2])
            pico = "sem pico monoclonal" if re.search(r"nao detect|ausente|nao observ", resto) else "pico monoclonal presente"
    if gama is None and pico is None:
        return None
    partes = []
    if gama:
        partes.append(f"gama {gama}")
    if pico:
        partes.append(pico)
    return "EFP " + ", ".join(partes)


EAS_ITENS = [
    (r"proteina", "proteína"), (r"glicose", "glicose"), (r"(hemoglobina|sangue)", "hemoglobina"),
    (r"(corpos cetonicos|cetonas)", "cetonas"), (r"nitrito", "nitrito"),
    (r"(pigmentos biliares|bilirrubina)", "bilirrubina"), (r"(esterase|leucocitos esterase)", "esterase leucocitária"),
]


def ler_eas(linhas_n, i):
    achados = []
    for k in range(i + 1, min(i + 45, len(linhas_n))):
        b = limpa_inicio(linhas_n[k])
        if re.match(r"^(assinad|responsavel|sedimento|$)", b) and k > i + 12:
            break
        for rx, nome in EAS_ITENS:
            m = re.match(r"^" + rx + r"\b", b)
            if m:
                resto = b[m.end():]
                valor_resultado = re.split(r"\s{2,}|negativo\s*$", resto.strip())[0] if resto else ""
                primeiro = resto.split("negativo")[0] if resto.count("negativo") >= 2 else resto
                if re.search(r"positiv|presente|\+|tracos", primeiro) and not re.search(r"^\s*negativ", resto):
                    q = re.search(r"(\+{1,4}|tracos|positivo|presente)", primeiro)
                    achados.append(f"{nome} {q.group(1).replace('tracos', 'traços') if q else '+'}")
                _ = valor_resultado
    if achados:
        return ": " + "; ".join(dict.fromkeys(achados))
    return "normal"


def processar_laboratorio(linhas, iso_por_linha, col, ocr):
    linhas_n = [norm(x) for x in linhas]
    secao_urina = False
    eas_feito = set()
    i = 0
    while i < len(linhas_n):
        ln = linhas_n[i]
        base = limpa_inicio(ln)
        iso = iso_por_linha(i)

        if re.match(r"^(historico|resultados anteriores|evolucao do paciente)", base):
            i += 1
            inicio_hist = i
            while i < len(linhas_n) and i <= inicio_hist + 3 and re.match(r"^(data|resultado|\d{1,2}/\d{1,2})", limpa_inicio(linhas_n[i])):
                i += 1
            continue

        # Urina tipo 1 / EAS
        if re.match(r"^(urina tipo|eas\b|sumario de urina|urina rotina|urinalise|exame de urina|elementos anormais)", base):
            if iso not in eas_feito:
                col.lab(iso, "EAS", ler_eas(linhas_n, i))
                eas_feito.add(iso)
            secao_urina = True
            i += 1
            continue
        if secao_urina:
            if re.match(r"^(assinad|responsavel|local de execu)", base) or (eh_titulo_exame(ln) and not re.match(r"^(proteina|glicose|hemoglobina|leucocitos|hemacias|nitrito|bilirrubina|cetona|corpos|pigmentos|densidade|ph\b|cor\b|aspecto|celulas|cilindros|cristais|bacterias|muco|urobilinogenio)", base)):
                secao_urina = False
            else:
                i += 1
                continue

        if re.match(r"^(fan\b|fator antinuclear|pesquisa de anticorpos? anti.?nucleo|anticorpos? anti.?nucleo|pesquisa de autoanticorpos|fan - pesquisa)", base):
            v = ler_fan(linhas, linhas_n, i)
            if v:
                col.lab(iso, "FAN", v[4:])
            i += 1
            continue

        if re.match(r"^(eletroforese de proteinas|eletroforese proteinas|eletroforese de proteinas sericas)", base):
            v = ler_efp(linhas_n, i)
            if v:
                col.lab(iso, "EFP", v[4:])
                col.siglas_extras.add("EFP")

        achado = casa_exame(ln)
        if not achado:
            i += 1
            continue
        sigla, tipo, milhar, resto = achado
        if sigla == "Alb" and re.search(r"percentual", resto):
            i += 1
            continue

        # junta o resto da linha com as próximas linhas úteis:
        # primeiro as linhas que começam com "Resultado"/"Leitura", depois as demais
        # (as linhas de valor de referência só são usadas se nada mais servir)
        diretas, rotuladas, livres = [], [], []
        parou = False
        k = i + 1
        while k < len(linhas_n) and k <= i + 14:
            b = limpa_inicio(linhas_n[k])
            if eh_titulo_exame(linhas_n[k]) and not ACEITA.match(b):
                break
            if re.match(r"^(assinad|liberado por|responsavel|historico|_{5,})", b):
                break
            if re.search(r"(superior|inferior)\s*a?\s*$", b) and k + 1 < len(linhas_n) and re.match(r"^\s*" + NUM, linhas_n[k + 1]):
                diretas.insert(0, re.sub(r"^.*?((superior|inferior)\s*a?\s*)$", r"\1", b) + " " + linhas_n[k + 1].strip())
                k += 2
                continue
            if re.match(r"^(resultado\b|leitura\b|conclusao\b|amostra nao reagente|amostra reagente)", b):
                prox = limpa_inicio(linhas_n[k + 1]) if k + 1 < len(linhas_n) else ""
                if prox and not eh_titulo_exame(prox) and not PARAR.match(prox) and not PULAR.match(prox):
                    b = b + " " + prox
                rotuladas.append(b)
            elif k <= i + 2 and re.match(r"^(" + NUM + r")\s*\D", b) and re.search(r"resultado|^" + NUM + r"\s*[^\s\d]*\s*$", b):
                diretas.append(b)
            elif k <= i + 2 and re.match(r"^((inferior|superior) a " + NUM + r"|nao reagente|reagente)\b.*resultado", b):
                diretas.append(b)
            elif PARAR.match(b):
                parou = True
            elif not PULAR.match(b) and not parou and k <= i + 4:
                livres.append(b)
            k += 1
        candidatos = [cortar_referencia(c) for c in [resto] + diretas + rotuladas + livres]
        # "Superior a" sem número na linha do título e o número numa linha abaixo
        comp = re.search(r"\b(superior|inferior) a\b(?!.*\d)", candidatos[0])
        if comp:
            com_num = next((c for c in candidatos[1:] if re.match(r"^" + NUM, c)), None)
            if com_num:
                candidatos[0] = comp.group(1) + " a " + com_num
        for n in range(len(candidatos) - 1):
            if re.search(r"(superior|inferior)\s*a?\s*$", candidatos[n]) and re.match(r"^" + NUM, candidatos[n + 1]):
                candidatos[n] = candidatos[n] + " " + candidatos[n + 1]

        valor = None
        if tipo == "qual":
            for c in [x for x in candidatos if re.match(r"^(resultado|conclusao|amostra)", x)] + candidatos:
                valor = valor_qualitativo(c)
                if valor:
                    break
            if not valor:
                for c in candidatos[1:] + candidatos[:1]:
                    valor = valor_numerico(re.sub(r"^(resultado|leitura|indice)\s*[:.]*", "", c), "num", milhar)
                    if valor:
                        break
        else:
            for c in candidatos:
                c2 = re.sub(r"^(resultado|leitura)\s*(60 minutos)?\s*[:.]*", "", c)
                valor = valor_numerico(c2, tipo, milhar)
                if valor:
                    break
                if re.search(r"(nao reagente|negativo|reagente|positivo)", c):
                    valor = valor_qualitativo(c)
                    if valor:
                        break

        if valor:
            if sigla == "PCR":
                janela = " ".join([resto] + candidatos[:3])
                if re.search(r"mg\s*/\s*dl", janela):
                    valor += "mg/dl"
                elif re.search(r"mg\s*/\s*l\b", janela):
                    valor += "mg/l"
            elif sigla == "HbA1c" and not valor.endswith("%"):
                valor += "%"
            elif sigla in ("Leuc", "PQT") and re.fullmatch(r"\d{1,3}(,\d+)?", valor):
                col.aviso(f"{sigla} {valor}: o laudo parece usar milhares (x10³). Conferir.")
            if sigla == "Creatina":
                col.aviso("O laudo traz CREATINA (não creatinina). Conferir.")
            col.lab(iso, sigla, valor)
        else:
            col.sem_valor.add(sigla)
        i += 1


# ------------------------------------------------------------------ imagem


TITULO_IMG = re.compile(
    r"^(ultrassonografia|ultra-?sonografia|ultrassom|ecografia|usg\b|us\s*-|ressonancia magnetica|rm\s*-|tomografia|angiotomografia|radiografia|raio.?x|rx\s*-|densitometria|ecocardiograma|eletroneuromiografia|relatorio de monitorizacao ambulatorial|eletrocardiograma)"
)
CONCLUSAO = re.compile(r"^(conclus|impress(ao|oes)\s*(diagnostica)?|opiniao|parecer|diagnostico)")
FIM_LAUDO = re.compile(
    r"^(documentacao|recife|sao paulo|goiania|laudo assinado|assinado|dr\.?\s|dra\.?\s|dr\(a\)|crm|rqe|medico|liberado|nota\b|a interpretacao|este laudo|este e um exame|exame realizado|1a versao|endereco|telefone|diretor|responsavel|caso queira|falar com|www\.|\d{1,2}/\d{1,2}/\d{4}$)"
)
FIM_DENTRO = re.compile(r"(\bcrm\b|\brqe\b|radiologista|whatsapp|sapp\b|\.med\.br|\.com|www|assinad|telefone|\(\d{2}\)\s*\d|diretor tecnico)")
ACHADOS = re.compile(
    r"(sinovite|tenossinovite|derrame|edema|eros|tendinopatia|tendinose|bursite|rotura|ruptura|nodul|calcifica|artrose|osteofit|espessamento|cist|fratura|lesao|atelect|persistencia|epicondil|rizartrose|subluxa|irregularidade|hipoecogenic|degenera|esclerose|osteopenia|osteoporose|estenose|protrus|hernia|abaulamento|aumento|reducao)"
)
NEGATIVOS = re.compile(r"^(ausencia|sem\b|demais|nao ha|nao se|nao foram|tendoes? .* preservad|preservad|normal)")


CABECALHO = re.compile(r"^(paciente|nome|exame de|ao dr|data|dt\.?\s|idade|sexo|nascimento|dn\b|medico solicitante|solicitante|requisitante|convenio|plano|atendimento|pedido|os\b|codigo|cod\.|protocolo|prontuario|registro|unidade|origem|pagina|pag\.|folha|\d+\s*/\s*\d+$|\d+\s*de\s*\d+$)")
ASSINATURA = re.compile(r"^(dr\.?\s|dra\.?\s|dr\(a\)|crm|rqe|laudo assinado|assinado|medico radiologista|radiologista)|\bcrm\b|\brqe\b|assinad")
SECAO = re.compile(r"^(tecnica|metodo|metodologia|indicacao|indicacao clinica|informacoes clinicas|dados clinicos|historia|comparacao|analise|relatorio|achados|descricao|laudo|resultado|conclus|impress(ao|oes)|opiniao|parecer|diagnostico|observac|nota)\b[^:]{0,40}:?\s*$")
_POUCAS = {"de", "da", "do", "e", "a", "o", "em", "no", "na", "c", "se", "os", "as", "ao", "à", "ou"}


def ruido(f):
    pal = re.findall(r"[A-Za-zÀ-ÿ]+", f)
    if not pal:
        return True
    return sum(1 for w in pal if len(w) <= 2 and w.lower() not in _POUCAS) / len(pal) > 0.25


def titulo_para_sigla(titulo_original):
    t = norm(titulo_original)
    mod = None
    for rx, sig in MODALIDADES:
        if re.search(rx, t):
            mod = sig
            break
    if mod == "MAPA":
        return "MAPA"
    palavras = re.split(r"\s+", titulo_original.strip())
    saida = []
    for w in palavras:
        wn = norm(w).strip(",.:;()")
        if wn in ("tecnica", "metodo", "analise", "integrada", "laudo", "indicacao"):
            break
        if not wn or wn in ("-", "do", "da", "dos", "das", "de", "magnetica", "computadorizada", "digital", "articular") or re.fullmatch(r"(ultrassonografia|ultra-?sonografia|ultrassom|ecografia|usg|us|ressonancia|tomografia|radiografia|raio-?x|rx|rm|tc|densitometria|ecocardiograma|eletroneuromiografia|ossea)", wn):
            continue
        if re.match(r"direit", wn):
            saida.append("D")
        elif re.match(r"esquerd", wn):
            saida.append("E")
        elif wn == "com":
            saida.append("c/")
        elif wn == "doppler":
            saida.append("Doppler")
        else:
            saida.append(w.lower().strip(",.:;"))
    return (mod or "Exame") + (" " + " ".join(saida) if saida else "")


def ler_mapa(texto_n):
    def par(rotulo):
        m = re.search(rotulo + r"\s*:?\s*(\d{2,3})\s*/\s*(\d{2,3})", texto_n)
        return f"{m.group(1)}/{m.group(2)}" if m else None

    tot, vig, sono = par(r"periodo total"), par(r"periodo da vigilia"), par(r"periodo do sono")
    desc = re.search(r"descenso noturno\s*:?\s*(\d{1,2})\s*%\s*/\s*(\d{1,2})\s*%", texto_n)
    tipo = re.search(r"\(\s*x\s*\)\s*(?:[^.\n]*?)\.\s*(ausente|atenuado|fisiologico|acentuado)", texto_n)
    concl = re.search(r"conclus[^\n]*\n+\s*([^\n]+)", texto_n)
    partes = []
    if tot:
        partes.append(f"24h {tot}")
    if vig:
        partes.append(f"vigília {vig}")
    if sono:
        partes.append(f"sono {sono}")
    d = []
    if desc:
        d.append(f"{desc.group(1)}%/{desc.group(2)}%")
    if tipo:
        d.append(tipo.group(1).replace("fisiologico", "fisiológico"))
    if d:
        partes.append("descenso " + " ".join(d))
    txt = ", ".join(partes)
    if concl:
        c = concl.group(1).strip().rstrip(".")
        c = c.replace("pressao arterial", "PA")
        txt = (txt + "; " if txt else "") + c
    return txt or None


def processar_imagem(texto, iso, col, ocr):
    linhas = [l for l in texto.splitlines()]
    linhas_n = [norm(l) for l in linhas]
    idx_t = next((i for i, l in enumerate(linhas_n) if TITULO_IMG.match(limpa_inicio(l))), None)
    if idx_t is None:
        return
    titulo = linhas[idx_t].strip()
    # título em duas linhas (ex.: "... DIREITOS -" / "ANÁLISE INTEGRADA")
    if titulo.endswith("-") and idx_t + 1 < len(linhas):
        titulo = titulo + " " + linhas[idx_t + 1].strip()
    sigla = titulo_para_sigla(titulo)

    if sigla == "MAPA":
        v = ler_mapa("\n".join(linhas_n))
        col.bloco(iso)["imgs"].append(f"MAPA: {v}" if v else "MAPA: ver laudo")
        if not v:
            col.aviso("MAPA: não consegui ler as médias. Conferir.")
        return

    # Laudo completo: tudo entre o título e a assinatura, sem cabeçalhos/rodapés repetidos.
    titulo_n = limpa_inicio(norm(titulo))
    paragrafos, atual, viu_conclusao = [], "", False

    def fecha():
        nonlocal atual
        if atual.strip():
            paragrafos.append(atual.strip())
        atual = ""

    for i in range(idx_t + 1, len(linhas)):
        bruta = linhas[i].strip()
        b = limpa_inicio(norm(bruta))
        if not b:
            fecha()
            continue
        if b == titulo_n or (titulo.endswith("-") and i == idx_t + 1):
            continue
        if CONCLUSAO.match(b):
            viu_conclusao = True
        if ASSINATURA.search(b):
            if viu_conclusao or len(paragrafos) >= 3:
                break
            fecha()
            continue
        if FIM_DENTRO.search(b) or (FIM_LAUDO.match(b) and not CONCLUSAO.match(b) and not re.match(r"exame realizado|este exame|nota\b", b)):
            fecha()
            continue
        if CABECALHO.match(b) and len(bruta) < 120 and not paragrafos and not atual:
            continue
        if CABECALHO.match(b) and re.search(r":\s*\S", bruta) and len(bruta) < 90:
            fecha()
            continue
        if ruido(bruta) and len(bruta) < 60:
            continue
        eh_secao = bool(SECAO.match(b)) or (bruta.endswith(":") and len(bruta) < 60)
        marcador = bool(re.match(r"^[-•*]\s*", bruta) or re.match(r"^\d{1,2}[.)]\s", bruta))
        if eh_secao:
            fecha()
            paragrafos.append(re.sub(r"\s*:?\s*$", ":", bruta, count=1))
            continue
        if marcador or (atual and re.search(r"[.;:]$", atual.strip())):
            fecha()
        atual = re.sub(r"\s+", " ", atual + " " + bruta)
    fecha()
    vistos, corpo = set(), []
    for p_ in paragrafos:
        k = norm(p_)
        if k in vistos and len(k) > 3:
            continue
        vistos.add(k)
        if re.search(r"(acesse|digitadas|impressas|documenta[cç][aã]o dispon)", p_, flags=re.I):
            continue
        corpo.append(p_)

    def lixo_final(p_):
        return (p_.endswith(":") or (len(p_) < 25 and not p_.endswith(".")) or not re.search(r"[a-zà-ÿ]", p_)
                or re.search(r"falar com|central de atendimento", p_, flags=re.I))
    while corpo and lixo_final(corpo[-1]):
        corpo.pop()
    if corpo:
        col.bloco(iso)["imgs"].append(f"{sigla}:\n" + "\n".join(corpo))
    else:
        col.bloco(iso)["imgs"].append(f"{sigla}: ver laudo")
        col.aviso(f"{sigla}: não consegui ler o texto do laudo. Conferir.")


# ------------------------------------------------------------------ principal


def eh_pagina_imagem(linhas_n):
    for l in linhas_n[:45]:
        b = limpa_inicio(l)
        if TITULO_IMG.match(b) and len(b) < 140:
            return True
    return False


def transcrever(paginas, avisos_extracao=()):
    """paginas: lista de objetos com .arquivo, .numero, .texto, .ocr"""
    col = Coletor()
    for a in avisos_extracao:
        col.aviso(a)

    # agrupa páginas por arquivo; laudos de imagem podem ocupar várias páginas
    texto_total = "\n".join(p.texto for p in paginas)
    pacientes = achar_pacientes(texto_total)
    if pacientes:
        sem_nome = []
        for arq in dict.fromkeys(p.arquivo for p in paginas):
            if not achar_pacientes("\n".join(p.texto for p in paginas if p.arquivo == arq)):
                sem_nome.append(arq)
        if sem_nome:
            col.aviso("Nome do paciente não encontrado em: " + ", ".join(sem_nome) + ". Confira se é o mesmo paciente.")
    ultima_data_arquivo = {}

    grupos = []  # (arquivo, [páginas]) com páginas contíguas do mesmo tipo
    for p in paginas:
        ln = [norm(x) for x in p.texto.splitlines()]
        tipo = "img" if eh_pagina_imagem(ln) else "lab"
        if grupos and grupos[-1][0] == p.arquivo and grupos[-1][1] == "img" and (tipo == "img" or not any(casa_exame(x) for x in ln[:40])):
            grupos[-1][2].append(p)  # continuação de laudo de imagem
            continue
        grupos.append([p.arquivo, tipo, [p]])

    por_arquivo = {}
    for arquivo, tipo, pags in grupos:
        antes = _contagem(col)
        _processar_grupo(arquivo, tipo, pags, col, ultima_data_arquivo)
        por_arquivo[arquivo] = por_arquivo.get(arquivo, 0) + _contagem(col) - antes
    for arquivo, n in por_arquivo.items():
        if n == 0:
            col.aviso(f"{arquivo}: nenhum exame reconhecido neste arquivo. Conferir manualmente.")
    return _montar(col, pacientes)


def _contagem(col):
    return sum(len(b["labs"]) + len(b["imgs"]) for b in col.porData.values())


def _processar_grupo(arquivo, tipo, pags, col, ultima_data_arquivo):
    if any(p.ocr for p in pags):
        col.aviso(f"{arquivo}: lido por OCR (foto/escaneado). Confira os números com atenção.")
    if tipo == "img":
        texto = "\n".join(p.texto for p in pags)
        # vários laudos no mesmo arquivo: separa pelos títulos
        linhas = texto.splitlines()
        inicios = [i for i, l in enumerate(linhas) if TITULO_IMG.match(limpa_inicio(norm(l))) and len(l) < 140]
        # junta títulos consecutivos (título repetido no cabeçalho)
        cortes = []
        for i in inicios:
            if not cortes or i - cortes[-1] > 6:
                cortes.append(i)
        cortes = cortes or [0]
        if any(re.search(r"monitorizacao ambulatorial|m\.a\.p\.a", norm(linhas[c])) for c in cortes):
            cortes = cortes[:1]
        for n, ini in enumerate(cortes):
            inicio_real = max(0, (cortes[n - 1] if n else 0))
            fim = cortes[n + 1] if n + 1 < len(cortes) else len(linhas)
            # o cabeçalho (com a data) costuma vir antes do título
            cab_ini = 0 if n == 0 else max(inicio_real, ini - 14)
            trecho = linhas[cab_ini:fim]
            tn = [norm(x) for x in trecho]
            datas = datas_da_pagina(tn)
            iso = datas[0][1] if datas else ultima_data_arquivo.get(arquivo)
            processar_imagem("\n".join(linhas[ini:fim]), iso, col, any(p.ocr for p in pags))
            if iso:
                ultima_data_arquivo[arquivo] = iso
    else:
        for p in pags:
            linhas = p.texto.splitlines()
            tn = [norm(x) for x in linhas]
            datas = datas_da_pagina(tn)
            fallback = ultima_data_arquivo.get(arquivo)
            if datas:
                ultima_data_arquivo[arquivo] = datas[-1][1]

            def iso_por_linha(i, datas=datas, fallback=fallback):
                return data_para_linha(i, datas) or fallback

            processar_laboratorio(linhas, iso_por_linha, col, p.ocr)


def _montar(col, pacientes):
    if len(pacientes) > 1:
        col.aviso("Mais de um nome de paciente nos arquivos: " + " / ".join(pacientes) + ". Conferir.")
    blocos = []
    for iso in sorted(col.porData, key=lambda d: (d == "0000-00-00", d)):
        b = col.porData[iso]
        if not b["labs"] and not b["imgs"]:
            continue
        cab = data_br(iso) if iso != "0000-00-00" else "Data não identificada"
        linhas = [cab]
        if b["labs"]:
            ordem = sorted(b["labs"].items(), key=lambda kv: (ORDEM.index(kv[0]) if kv[0] in ORDEM else 999))
            linhas.append("    ".join((k + v) if v.startswith(":") else f"{k} {v}" for k, v in ordem))
        linhas.extend(b["imgs"])
        blocos.append("\n".join(linhas))
    if "0000-00-00" in col.porData:
        col.aviso("Alguns exames ficaram sem data de coleta identificada.")
    achados = {k for b in col.porData.values() for k in b["labs"]}
    faltou = sorted(col.sem_valor - achados)
    if faltou:
        col.aviso("Exame citado mas sem valor encontrado: " + ", ".join(faltou) + ". Conferir no laudo.")
    if col.siglas_extras:
        col.aviso("Siglas fora da lista principal: " + ", ".join(sorted(col.siglas_extras)) + ".")
    return {
        "paciente": " / ".join(pacientes),
        "texto": "\n\n".join(blocos),
        "avisos": col.avisos,
    }
