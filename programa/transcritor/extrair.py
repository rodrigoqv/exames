"""Extração de texto dos arquivos, sem internet.

- PDF digital: lê o texto embutido (pdfium).
- PDF escaneado / página sem texto: renderiza a página e faz OCR (Tesseract).
- Fotos (JPG, PNG, HEIC...): OCR.
- Word (.docx), TXT, CSV, HTML: lê o texto.
"""

import os
import sys
import re
import shutil
from dataclasses import dataclass, field


@dataclass
class Pagina:
    arquivo: str
    numero: int
    texto: str
    ocr: bool = False


ESTRANHOS = set("…«»⁄ÛÌÒ˙ıÈ·„‚ÙÁÍ")
BONS = set("çãõáéíóúâêôàÇÃÕÁÉÍÓÚÂÊÔÀ")


def consertar_acentos(txt):
    """Alguns PDFs trazem acentos trocados (ex.: "laboratÛrio", "M…TODO").
    Isso acontece quando o texto foi gravado em Latin-1 e lido como MacRoman."""
    if not any(c in ESTRANHOS for c in txt):
        return txt
    try:
        novo = txt.encode("mac_roman").decode("cp1252")
    except (UnicodeEncodeError, UnicodeDecodeError):
        return txt

    def nota(t):
        return sum(c in BONS for c in t) - 2 * sum(c in "…«»⁄˙ı·„‚" for c in t)

    if nota(novo) <= nota(txt):
        return txt
    return novo.replace("ÇÌ", "ÇÃ").replace("çÌ", "çã")


@dataclass
class Resultado:
    paginas: list = field(default_factory=list)
    avisos: list = field(default_factory=list)


# ------------------------------------------------------------------ Tesseract
_TESS = None


def localizar_tesseract():
    """Procura o tesseract.exe nos lugares onde o instalador costuma pôr."""
    global _TESS
    if _TESS is not None:
        return _TESS or None
    base = os.path.dirname(sys.executable) if getattr(sys, "frozen", False) else os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    candidatos = [
        os.path.join(base, "tesseract", "tesseract.exe"),  # o que vem junto no instalador
        os.environ.get("TESSERACT_CMD", ""),
        shutil.which("tesseract") or "",
        r"C:\Program Files\Tesseract-OCR\tesseract.exe",
        r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
        os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs", "Tesseract-OCR", "tesseract.exe"),
        os.path.join(os.environ.get("LOCALAPPDATA", ""), "Tesseract-OCR", "tesseract.exe"),
    ]
    for c in candidatos:
        if c and os.path.isfile(c):
            _TESS = c
            return c
    _TESS = ""
    return None


def _tessdata_local():
    """Pasta "tessdata" ao lado do programa (criada pelo instalador, com o português)."""
    import sys

    base = os.path.dirname(sys.executable) if getattr(sys, "frozen", False) else os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    pasta = os.path.join(base, "tessdata")
    return pasta if os.path.isfile(os.path.join(pasta, "por.traineddata")) else None


def _cfg(extra=""):
    # usa a pasta "tessdata" do programa (com o português) quando ela existir
    pasta = _tessdata_local()
    if pasta:
        os.environ["TESSDATA_PREFIX"] = pasta
    return extra


def ocr_disponivel():
    caminho = localizar_tesseract()
    if not caminho:
        return False, "Tesseract não encontrado (fotos e PDFs escaneados não serão lidos)."
    try:
        import pytesseract

        pytesseract.pytesseract.tesseract_cmd = caminho
        langs = pytesseract.get_languages(config=_cfg())
        if "por" not in langs:
            return True, "Tesseract sem o idioma Português: a leitura de fotos pode piorar."
        return True, ""
    except Exception as e:  # noqa: BLE001
        return False, f"Tesseract com problema: {e}"


def _preparar_imagem(img):
    from PIL import ImageOps

    img = ImageOps.exif_transpose(img)
    img = img.convert("L")
    # OCR funciona melhor com letras de ~30 px: aumenta imagens pequenas
    lado = max(img.size)
    if lado < 2600:
        fator = 2600 / lado
        img = img.resize((int(img.width * fator), int(img.height * fator)))
    elif lado > 4200:
        fator = 4200 / lado
        img = img.resize((int(img.width * fator), int(img.height * fator)))
    # tira a sombra/iluminação desigual das fotos (divide pelo fundo borrado)
    try:
        import numpy as np
        from PIL import Image, ImageFilter

        fundo = img.filter(ImageFilter.GaussianBlur(25))
        a = np.asarray(img, dtype=np.float32)
        b = np.asarray(fundo, dtype=np.float32) + 1.0
        img = Image.fromarray(np.clip(a / b * 255.0, 0, 255).astype("uint8"))
    except Exception:  # noqa: BLE001
        img = ImageOps.autocontrast(img)
    return img


def _girar_se_preciso(img):
    """Usa a detecção de orientação do Tesseract para endireitar fotos."""
    import pytesseract

    try:
        pequena = img.copy()
        pequena.thumbnail((2000, 2000))
        osd = pytesseract.image_to_osd(pequena, config=_cfg("--psm 0"))
        m = re.search(r"Rotate:\s*(\d+)", osd)
        conf = re.search(r"Orientation confidence:\s*([\d.]+)", osd)
        if m and int(m.group(1)) and (not conf or float(conf.group(1)) > 1.5):
            return img.rotate(-int(m.group(1)), expand=True)
    except Exception:  # noqa: BLE001
        pass
    return img


def ocr_imagem(img):
    import pytesseract

    caminho = localizar_tesseract()
    if not caminho:
        raise RuntimeError("Tesseract não instalado")
    pytesseract.pytesseract.tesseract_cmd = caminho
    img = _girar_se_preciso(_preparar_imagem(img))
    langs = pytesseract.get_languages(config=_cfg())
    lang = "por" if "por" in langs else "eng"
    return pytesseract.image_to_string(img, lang=lang, config=_cfg("--psm 4 -c preserve_interword_spaces=1"))


# ----------------------------------------------------------------- por tipo
def _pdf(caminho, nome, res, progresso):
    import pypdfium2 as pdfium
    import pypdfium2.raw as pdfium_c

    tem_ocr, _ = ocr_disponivel()
    doc = pdfium.PdfDocument(caminho)
    try:
        total = len(doc)
        for i in range(total):
            progresso(f"Lendo {nome} — página {i + 1} de {total}…")
            pg = doc[i]
            try:
                txt = pg.get_textpage().get_text_range().replace("\r\n", "\n").replace("\r", "\n")
            except Exception:  # noqa: BLE001
                txt = ""
            uteis = len(re.sub(r"\s", "", txt))
            precisa_ocr = uteis < 150 or (uteis < 700 and _imagem_grande(pg, pdfium_c))
            if precisa_ocr and tem_ocr:
                progresso(f"Reconhecendo texto (OCR) de {nome} — página {i + 1}…")
                try:
                    largura = pg.get_width() or 595
                    img = pg.render(scale=min(5.0, 3000 / largura)).to_pil()
                    t_ocr = ocr_imagem(img)
                    if len(re.sub(r"\s", "", t_ocr)) > uteis:
                        res.paginas.append(Pagina(nome, i + 1, t_ocr, ocr=True))
                        continue
                except Exception as e:  # noqa: BLE001
                    res.avisos.append(f"{nome} p.{i + 1}: falha no OCR ({e})")
            elif precisa_ocr:
                res.avisos.append(f"{nome} p.{i + 1}: página parece escaneada e o OCR não está instalado.")
            res.paginas.append(Pagina(nome, i + 1, consertar_acentos(txt)))
    finally:
        doc.close()


def _imagem_grande(pg, pdfium_c):
    area = float(pg.get_width() * pg.get_height()) or 1
    try:
        for obj in pg.get_objects():
            if obj.type == pdfium_c.FPDF_PAGEOBJ_IMAGE:
                l, b, r, t = obj.get_pos()
                if abs((r - l) * (t - b)) / area > 0.25:
                    return True
    except Exception:  # noqa: BLE001
        return False
    return False


def _imagem(caminho, nome, res, progresso):
    from PIL import Image

    try:
        import pillow_heif

        pillow_heif.register_heif_opener()
    except ImportError:
        pass
    tem_ocr, msg = ocr_disponivel()
    if not tem_ocr:
        res.avisos.append(f"{nome}: {msg}")
        return
    progresso(f"Reconhecendo texto (OCR) de {nome}…")
    with Image.open(caminho) as img:
        img.load()
        res.paginas.append(Pagina(nome, 1, ocr_imagem(img), ocr=True))


def _docx(caminho, nome, res, progresso):
    from docx import Document

    doc = Document(caminho)
    partes = [p.text for p in doc.paragraphs]
    for t in doc.tables:
        for linha in t.rows:
            partes.append("  ".join(c.text.strip() for c in linha.cells))
    res.paginas.append(Pagina(nome, 1, "\n".join(partes)))


def _html(caminho, nome, res, progresso):
    from html.parser import HTMLParser

    class X(HTMLParser):
        def __init__(self):
            super().__init__()
            self.p, self.ign = [], 0

        def handle_starttag(self, tag, a):
            if tag in ("script", "style"):
                self.ign += 1
            if tag in ("br", "p", "div", "tr", "li", "h1", "h2", "h3", "h4"):
                self.p.append("\n")

        def handle_endtag(self, tag):
            if tag in ("script", "style") and self.ign:
                self.ign -= 1

        def handle_data(self, d):
            if not self.ign:
                self.p.append(d)

    x = X()
    with open(caminho, encoding="utf-8", errors="replace") as f:
        x.feed(f.read())
    res.paginas.append(Pagina(nome, 1, "".join(x.p)))


def _texto(caminho, nome, res, progresso):
    with open(caminho, encoding="utf-8", errors="replace") as f:
        res.paginas.append(Pagina(nome, 1, f.read()))


IMAGENS = (".jpg", ".jpeg", ".png", ".webp", ".bmp", ".gif", ".tif", ".tiff", ".heic", ".heif")
FORMATOS = (".pdf", ".docx", ".txt", ".csv", ".md", ".htm", ".html") + IMAGENS


def extrair(caminhos, progresso=lambda s: None):
    """Lê todos os arquivos e devolve as páginas com texto + avisos."""
    res = Resultado()
    for caminho in caminhos:
        nome = os.path.basename(caminho)
        ext = os.path.splitext(nome)[1].lower()
        try:
            if ext == ".pdf":
                _pdf(caminho, nome, res, progresso)
            elif ext in IMAGENS:
                _imagem(caminho, nome, res, progresso)
            elif ext == ".docx":
                _docx(caminho, nome, res, progresso)
            elif ext in (".htm", ".html"):
                _html(caminho, nome, res, progresso)
            elif ext in (".txt", ".csv", ".md"):
                _texto(caminho, nome, res, progresso)
            elif ext == ".doc":
                res.avisos.append(f"{nome}: formato .doc antigo não é suportado; salve como .docx ou PDF.")
            else:
                res.avisos.append(f"{nome}: formato não suportado.")
        except Exception as e:  # noqa: BLE001
            res.avisos.append(f"{nome}: não foi possível ler ({e.__class__.__name__}: {e}).")
    return res
