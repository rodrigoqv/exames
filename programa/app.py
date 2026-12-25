"""Transcrição de exames — programa para Windows que funciona sem internet.

Abra com dois cliques no atalho "Transcrição de Exames" (ou rode: python app.py).
Nada é enviado para a internet: tudo é lido e transcrito no próprio computador.
"""

import json
import os
import queue
import threading
import tkinter as tk
from datetime import datetime
from tkinter import filedialog, messagebox

import customtkinter as ctk

from transcritor.extrair import FORMATOS, extrair, ocr_disponivel
from transcritor.parser import transcrever

try:  # arrastar e soltar arquivos (opcional)
    from tkinterdnd2 import DND_FILES, TkinterDnD

    DnDWrapper = TkinterDnD.DnDWrapper
except Exception:  # noqa: BLE001
    DND_FILES = None
    TkinterDnD = None

    class DnDWrapper:  # substituto vazio
        pass


LIMITE = 40
HISTORICO = os.path.join(os.path.expanduser("~"), ".transcricao_exames_historico.json")

# Cores
AZUL = "#1446a0"
AZUL_ESCURO = "#0f3680"
AZUL_CLARO = "#eef3fb"
BORDA = "#d6deeb"
TEXTO = "#16202e"
CINZA = "#5b6676"
LARANJA = "#b4460b"
FUNDO_AVISO = "#fff3ec"
VERDE = "#15803d"
FUNDO = "#f5f7fb"

TIPOS = [
    ("Laudos (PDF, fotos, Word, texto)", " ".join("*" + e for e in FORMATOS)),
    ("PDF", "*.pdf"),
    ("Fotos", "*.jpg *.jpeg *.png *.webp *.heic *.bmp *.tif *.tiff"),
    ("Todos os arquivos", "*.*"),
]


def fonte(tam=14, peso="normal"):
    return ctk.CTkFont(family="Segoe UI", size=tam, weight=peso)


class App(ctk.CTk, DnDWrapper):
    def __init__(self):
        super().__init__()
        if TkinterDnD is not None:
            try:
                self.TkdndVersion = TkinterDnD._require(self)
            except Exception:  # noqa: BLE001
                pass
        ctk.set_appearance_mode("light")
        self.title("Transcrição de exames")
        self._ajustar_tamanho()
        self.after(300, self._icone)
        self.configure(fg_color=FUNDO)
        self.arquivos = []
        self.fila = queue.Queue()
        self.ocupado = False
        self._montar()
        self._carregar_historico()
        self.after(200, self._verificar_ocr)
        self.after(100, self._ler_fila)

    # ------------------------------------------------------------ tela
    def _icone(self):
        import sys
        base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
        for c in (os.path.join(base, "icone.ico"), os.path.join(base, "instalador", "icone.ico")):
            if os.path.isfile(c) and os.name == "nt":
                try:
                    self.iconbitmap(c)
                except tk.TclError:
                    pass
                break

    def _ajustar_tamanho(self):
        """Abre num tamanho que cabe na tela (notebooks de 1366x768 inclusive)."""
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        w, h = min(1240, sw - 40), min(820, sh - 90)
        self.minsize(min(900, w), min(560, h))
        self.geometry(f"{w}x{h}+{max(0, (sw - w) // 2)}+{max(0, (sh - h - 40) // 2)}")
        if sw < 1300 or sh < 820:
            try:
                self.after(50, lambda: self.state("zoomed"))  # tela pequena: abre maximizado
            except tk.TclError:
                pass

    def _montar(self):
        # Cabeçalho
        topo = ctk.CTkFrame(self, fg_color=AZUL, corner_radius=0, height=110)
        topo.pack(fill="x")
        topo.pack_propagate(False)
        ctk.CTkLabel(topo, text="Transcrição de exames", text_color="white",
                     font=fonte(28, "bold")).place(x=32, y=18)
        ctk.CTkLabel(topo, text="Anexe os laudos e receba a data e os exames no formato do prontuário. "
                     "Funciona sem internet: nada sai deste computador.",
                     text_color="#dbe6fb", font=fonte(14)).place(x=34, y=64)
        self.selo_ocr = ctk.CTkLabel(topo, text="Verificando leitor de fotos…", text_color="white",
                                     fg_color=AZUL_ESCURO, corner_radius=14, font=fonte(12), padx=12, pady=4)
        self.selo_ocr.place(relx=1.0, x=-32, y=24, anchor="ne")

        # Rodapé / status
        base = ctk.CTkFrame(self, fg_color="white", corner_radius=0, height=36,
                            border_width=1, border_color=BORDA)
        base.pack(fill="x", side="bottom")
        self.status = ctk.CTkLabel(base, text="Pronto para começar.", text_color=CINZA, font=fonte(13))
        self.status.pack(side="left", padx=20, pady=6)
        self.barra = ctk.CTkProgressBar(base, width=180, mode="indeterminate", progress_color=AZUL)

        corpo = ctk.CTkFrame(self, fg_color="transparent")
        corpo.pack(fill="both", expand=True, padx=28, pady=22)
        corpo.grid_columnconfigure(0, weight=5, uniform="c")
        corpo.grid_columnconfigure(1, weight=7, uniform="c")
        corpo.grid_rowconfigure(0, weight=1)

        self._montar_esquerda(corpo)
        self._montar_direita(corpo)

    def _cartao(self, pai, titulo, coluna):
        cx = ctk.CTkFrame(pai, fg_color="white", corner_radius=14, border_width=1, border_color=BORDA)
        cx.grid(row=0, column=coluna, sticky="nsew", padx=(0, 12) if coluna == 0 else (12, 0))
        ctk.CTkLabel(cx, text=titulo, font=fonte(16, "bold"), text_color=TEXTO).pack(anchor="w", padx=20, pady=(16, 8))
        return cx

    def _montar_esquerda(self, pai):
        cx = self._cartao(pai, "1. Arquivos dos exames", 0)

        self.zona = ctk.CTkFrame(cx, fg_color=AZUL_CLARO, corner_radius=12, border_width=2, border_color="#b9c8e6")
        self.zona.pack(fill="x", padx=20, pady=(0, 10))
        ctk.CTkLabel(self.zona, text="⬆", font=fonte(30, "bold"), text_color=AZUL).pack(pady=(14, 0))
        ctk.CTkLabel(self.zona, text="Arraste os laudos para cá" if DND_FILES else "Escolha os laudos",
                     font=fonte(16, "bold"), text_color=TEXTO).pack()
        ctk.CTkLabel(self.zona, text="PDF (digital ou escaneado), fotos, Word e texto",
                     font=fonte(13), text_color=CINZA).pack(pady=(2, 8))
        ctk.CTkButton(self.zona, text="Escolher arquivos", command=self.adicionar, height=40, width=190,
                      corner_radius=10, fg_color=AZUL, hover_color=AZUL_ESCURO, font=fonte(14, "bold")).pack()
        ctk.CTkLabel(self.zona, text=f"Limite: até {LIMITE} arquivos por vez. O ideal é um paciente por vez.",
                     font=fonte(12), text_color=CINZA).pack(pady=(8, 14))
        if DND_FILES:
            for w in [self.zona] + list(self.zona.winfo_children()):
                try:
                    w.drop_target_register(DND_FILES)
                    w.dnd_bind("<<Drop>>", self._soltar)
                except Exception:  # noqa: BLE001
                    pass

        linha = ctk.CTkFrame(cx, fg_color="transparent")
        linha.pack(fill="x", padx=20)
        self.rotulo_lista = ctk.CTkLabel(linha, text="Nenhum arquivo", font=fonte(13), text_color=CINZA)
        self.rotulo_lista.pack(side="left")
        self.btn_limpar = ctk.CTkButton(linha, text="Limpar", command=self.limpar, width=80, height=28,
                                        fg_color="white", text_color=TEXTO, border_width=1, border_color=BORDA,
                                        hover_color=AZUL_CLARO, font=fonte(13))
        self.btn_limpar.pack(side="right")

        self.btn_go = ctk.CTkButton(cx, text="Transcrever", command=self.transcrever, height=48, corner_radius=12,
                                    fg_color=AZUL, hover_color=AZUL_ESCURO, font=fonte(16, "bold"),
                                    state="disabled", text_color_disabled="#e6ecf7")
        self.btn_go.pack(fill="x", padx=20, pady=(4, 18), side="bottom")  # sempre visível

        self.lista = ctk.CTkScrollableFrame(cx, fg_color="white", corner_radius=10, border_width=1,
                                            border_color=BORDA, height=60)
        self.lista.pack(fill="both", expand=True, padx=20, pady=8)

    def _montar_direita(self, pai):
        cx = self._cartao(pai, "2. Transcrição para o prontuário", 1)

        barra = ctk.CTkFrame(cx, fg_color="transparent")
        barra.pack(fill="x", padx=20)
        self.btn_copiar = ctk.CTkButton(barra, text="Copiar", command=self.copiar, width=110, height=36,
                                        corner_radius=10, fg_color=AZUL, hover_color=AZUL_ESCURO,
                                        font=fonte(14, "bold"), state="disabled",
                                        text_color_disabled="white")
        self.btn_copiar.configure(fg_color="#9db3dc")
        self.btn_copiar.pack(side="right")
        self.btn_pdf = ctk.CTkButton(barra, text="Salvar PDF", command=self.salvar_pdf, width=110, height=36,
                                     corner_radius=10, fg_color="white", text_color=TEXTO, border_width=1,
                                     border_color=BORDA, hover_color=AZUL_CLARO, font=fonte(14), state="disabled")
        self.btn_pdf.pack(side="right", padx=8)
        self.btn_txt = ctk.CTkButton(barra, text="Salvar .txt", command=self.salvar_txt, width=100, height=36,
                                     corner_radius=10, fg_color="white", text_color=TEXTO, border_width=1,
                                     border_color=BORDA, hover_color=AZUL_CLARO, font=fonte(14), state="disabled")
        self.btn_txt.pack(side="right")
        self.paciente = ctk.CTkLabel(cx, text="", font=fonte(14, "bold"), text_color=AZUL, anchor="w",
                                     justify="left", wraplength=640)
        self.paciente.pack(fill="x", padx=20, pady=(6, 0))

        self.saida = ctk.CTkTextbox(cx, font=ctk.CTkFont(family="Consolas", size=14), wrap="word",
                                    fg_color="#fbfcfe", border_width=1, border_color=BORDA, corner_radius=10,
                                    text_color=TEXTO)
        self.saida.insert("1.0", "A transcrição aparece aqui. Você pode editar o texto antes de copiar.")
        self.saida.configure(text_color=CINZA)
        self.saida.bind("<Key>", lambda e: self._texto_editado())

        self.caixa_aviso = ctk.CTkFrame(cx, fg_color=FUNDO_AVISO, corner_radius=10)
        self.texto_aviso = ctk.CTkLabel(self.caixa_aviso, text="", font=fonte(13), text_color=LARANJA,
                                        justify="left", anchor="w", wraplength=620)
        self.texto_aviso.pack(fill="x", padx=14, pady=10)

        baixo = ctk.CTkFrame(cx, fg_color="transparent")
        baixo.pack(fill="x", padx=20, pady=(0, 16), side="bottom")
        ctk.CTkLabel(baixo, text="Transcrições recentes:", font=fonte(13), text_color=CINZA).pack(side="left")
        self.recentes = ctk.CTkOptionMenu(baixo, values=["(nenhuma ainda)"], command=self._abrir_recente,
                                          width=380, fg_color="white", text_color=TEXTO, button_color=AZUL,
                                          button_hover_color=AZUL_ESCURO, font=fonte(13),
                                          dropdown_font=fonte(13))
        self.recentes.pack(side="left", padx=8)
        ctk.CTkLabel(cx, text="Confira sempre os valores com o laudo original, principalmente em fotos.",
                     font=fonte(12), text_color=CINZA).pack(anchor="w", padx=20, side="bottom")
        self.saida.pack(fill="both", expand=True, padx=20, pady=10)

    # ------------------------------------------------------------ arquivos
    def adicionar(self):
        caminhos = filedialog.askopenfilenames(title="Escolha os laudos", filetypes=TIPOS)
        self._incluir(caminhos)

    def _soltar(self, evento):
        self._incluir(self.tk.splitlist(evento.data))

    def _incluir(self, caminhos):
        cortados = 0
        lista = []
        for c in caminhos:
            if os.path.isdir(c):  # pasta: pega os laudos de dentro
                for raiz, _, nomes in os.walk(c):
                    lista += [os.path.join(raiz, n) for n in sorted(nomes) if os.path.splitext(n)[1].lower() in FORMATOS]
            else:
                lista.append(c)
        for c in lista:
            if c in self.arquivos:
                continue
            if len(self.arquivos) >= LIMITE:
                cortados += 1
                continue
            self.arquivos.append(c)
        self._atualizar_lista()
        if cortados:
            self._status(f"Limite de {LIMITE} arquivos por vez: {cortados} arquivo(s) não foram adicionados.", erro=True)

    def _remover(self, caminho):
        if caminho in self.arquivos and not self.ocupado:
            self.arquivos.remove(caminho)
            self._atualizar_lista()

    def limpar(self):
        if not self.ocupado:
            self.arquivos = []
            self._atualizar_lista()

    def _atualizar_lista(self):
        for w in self.lista.winfo_children():
            w.destroy()
        for c in self.arquivos:
            ln = ctk.CTkFrame(self.lista, fg_color=AZUL_CLARO, corner_radius=8)
            ln.pack(fill="x", pady=3, padx=2)
            ext = os.path.splitext(c)[1].lower()
            icone = "Foto" if ext in (".jpg", ".jpeg", ".png", ".webp", ".heic", ".bmp", ".tif", ".tiff") else ext[1:].upper()
            try:
                tam = os.path.getsize(c)
                tam_txt = f"{tam / 1048576:.1f} MB".replace(".", ",") if tam > 1048576 else f"{max(1, tam // 1024)} KB"
            except OSError:
                tam_txt = ""
            ctk.CTkLabel(ln, text=icone, font=fonte(11, "bold"), text_color="white", fg_color=AZUL, corner_radius=6,
                         width=44).pack(side="left", padx=(8, 0), pady=6)
            ctk.CTkLabel(ln, text=f"{os.path.basename(c)}", font=fonte(13), text_color=TEXTO,
                         anchor="w").pack(side="left", padx=10, pady=6, fill="x", expand=True)
            ctk.CTkButton(ln, text="✕", width=28, height=28, fg_color="transparent", text_color=CINZA,
                          hover_color="#dde6f5", command=lambda c=c: self._remover(c)).pack(side="right", padx=4)
            ctk.CTkLabel(ln, text=tam_txt, font=fonte(12), text_color=CINZA).pack(side="right", padx=4)
        n = len(self.arquivos)
        self.rotulo_lista.configure(text=f"{n} de {LIMITE} arquivos" if n else "Nenhum arquivo")
        ativo = bool(n) and not self.ocupado
        self.btn_go.configure(state="normal" if ativo else "disabled", fg_color=AZUL if ativo else "#9db3dc")

    def _verificar_ocr(self):
        ok, msg = ocr_disponivel()
        if ok:
            self.selo_ocr.configure(text="✓ Leitor de fotos pronto", fg_color=VERDE)
        else:
            self.selo_ocr.configure(text="⚠ Leitor de fotos indisponível", fg_color=LARANJA)
            self._status(msg, erro=True)

    # ------------------------------------------------------------ transcrição
    def transcrever(self):
        if self.ocupado or not self.arquivos:
            return
        self.ocupado = True
        self.btn_go.configure(state="disabled", text="Transcrevendo…")
        self.barra.pack(side="right", padx=20)
        self.barra.start()
        threading.Thread(target=self._trabalho, args=(list(self.arquivos),), daemon=True).start()

    def _trabalho(self, arquivos):
        try:
            r = extrair(arquivos, progresso=lambda s: self.fila.put(("status", s)))
            self.fila.put(("status", "Montando a transcrição…"))
            self.fila.put(("fim", transcrever(r.paginas, r.avisos)))
        except Exception as e:  # noqa: BLE001
            self.fila.put(("erro", str(e)))

    def _ler_fila(self):
        try:
            while True:
                tipo, dado = self.fila.get_nowait()
                if tipo == "status":
                    self._status(dado)
                elif tipo == "fim":
                    self._mostrar(dado)
                    self._terminar()
                elif tipo == "erro":
                    self._terminar()
                    self._status("Erro: " + dado, erro=True)
                    messagebox.showerror("Transcrição de exames", dado)
        except queue.Empty:
            pass
        self.after(100, self._ler_fila)

    def _mostrar(self, res, salvar=True):
        self.ultimo = res
        texto = res.get("texto", "").strip()
        self.saida.configure(text_color=TEXTO)
        self.saida.delete("1.0", "end")
        self.saida.insert("1.0", texto or "Nenhum exame reconhecido. Confira os arquivos.")
        pac = res.get("paciente", "")
        self.paciente.configure(text=("Paciente: " + pac) if pac else "")
        avisos = res.get("avisos", [])
        if avisos:
            self.texto_aviso.configure(text="Atenção:\n" + "\n".join("• " + a for a in avisos))
            self.caixa_aviso.pack(fill="x", padx=20, pady=(0, 10), before=self.saida)
        else:
            self.caixa_aviso.pack_forget()
        estado = "normal" if texto else "disabled"
        for b in (self.btn_copiar, self.btn_pdf, self.btn_txt):
            b.configure(state=estado)
        self.btn_copiar.configure(fg_color=AZUL if texto else "#9db3dc")
        if texto and salvar:
            self._guardar_historico(pac, texto, avisos)
            self._status("Pronto. Confira com o laudo e clique em Copiar.")

    def _terminar(self):
        self.ocupado = False
        self.barra.stop()
        self.barra.pack_forget()
        self.btn_go.configure(text="Transcrever")
        self._atualizar_lista()

    def _status(self, t, erro=False):
        self.status.configure(text=t, text_color=LARANJA if erro else CINZA)

    def _texto_editado(self):
        if str(self.saida.cget("text_color")) == CINZA:
            self.saida.configure(text_color=TEXTO)

    def _texto(self):
        return self.saida.get("1.0", "end").strip()

    # ------------------------------------------------------------ saídas
    def copiar(self):
        t = self._texto()
        if not t:
            return
        self.clipboard_clear()
        self.clipboard_append(t)
        self.update()
        self.btn_copiar.configure(text="Copiado ✓", fg_color=VERDE)
        self.after(1600, lambda: self.btn_copiar.configure(text="Copiar", fg_color=AZUL))
        self._status("Texto copiado. Cole no prontuário com Ctrl+V.")

    def _nome_sugerido(self, ext):
        pac = self.paciente.cget("text").replace("Paciente: ", "").split(" / ")[0].strip()
        base = "".join(ch for ch in pac if ch.isalnum() or ch in " -_").strip() or "transcricao"
        return f"Exames {base} {datetime.now():%Y-%m-%d}{ext}"

    def salvar_txt(self):
        t = self._texto()
        if not t:
            return
        cam = filedialog.asksaveasfilename(defaultextension=".txt", initialfile=self._nome_sugerido(".txt"),
                                           filetypes=[("Texto", "*.txt")])
        if cam:
            with open(cam, "w", encoding="utf-8") as f:
                f.write(t + "\n")
            self._status("Arquivo salvo: " + cam)

    def salvar_pdf(self):
        t = self._texto()
        if not t:
            return
        cam = filedialog.asksaveasfilename(defaultextension=".pdf", initialfile=self._nome_sugerido(".pdf"),
                                           filetypes=[("PDF", "*.pdf")])
        if not cam:
            return
        try:
            from fpdf import FPDF
        except ImportError:
            messagebox.showerror("Transcrição de exames", "Falta o componente fpdf2. Rode o instalador de novo.")
            return

        def latin(s):
            return s.replace("µ", "u").replace("–", "-").replace("—", "-").replace("…", "...").replace("•", "-") \
                .encode("latin-1", "replace").decode("latin-1")

        pdf = FPDF(format="A4")
        pdf.set_margins(18, 18, 18)
        pdf.set_auto_page_break(True, 16)
        pdf.add_page()
        pdf.set_font("Helvetica", "B", 15)
        pdf.cell(0, 9, latin("Resultados de exames complementares"), new_x="LMARGIN", new_y="NEXT")
        pac = self.paciente.cget("text")
        if pac:
            pdf.set_font("Helvetica", "", 11)
            pdf.cell(0, 7, latin(pac), new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("Helvetica", "", 9)
        pdf.set_text_color(110)
        pdf.cell(0, 6, latin(f"Transcrição gerada em {datetime.now():%d/%m/%Y}. Conferir com os laudos originais."),
                 new_x="LMARGIN", new_y="NEXT")
        pdf.ln(3)
        pdf.set_text_color(20)
        pdf.set_font("Courier", "", 10)
        for linha in t.splitlines():
            pdf.multi_cell(0, 5, latin(linha) or " ", new_x="LMARGIN", new_y="NEXT")
        pdf.output(cam)
        self._status("PDF salvo: " + cam)

    # ------------------------------------------------------------ histórico
    def _ler_historico(self):
        try:
            with open(HISTORICO, encoding="utf-8") as f:
                return json.load(f)
        except Exception:  # noqa: BLE001
            return []

    def _carregar_historico(self):
        self.hist = self._ler_historico()
        if self.hist:
            self.recentes.configure(values=[self._rotulo(h) for h in self.hist])
            self.recentes.set("Escolha para abrir…")
        else:
            self.recentes.configure(values=["(nenhuma ainda)"])
            self.recentes.set("(nenhuma ainda)")

    @staticmethod
    def _rotulo(h):
        return f"{h.get('quando', '')} · {h.get('paciente') or 'Paciente não identificado'}"

    def _guardar_historico(self, pac, texto, avisos):
        h = self._ler_historico()
        h.insert(0, {"quando": datetime.now().strftime("%d/%m/%Y %H:%M"), "paciente": pac, "texto": texto,
                     "avisos": avisos})
        try:
            with open(HISTORICO, "w", encoding="utf-8") as f:
                json.dump(h[:15], f, ensure_ascii=False)
        except OSError:
            pass
        self._carregar_historico()

    def _abrir_recente(self, escolha):
        for h in self.hist:
            if self._rotulo(h) == escolha:
                self._mostrar({"texto": h["texto"], "paciente": h.get("paciente", ""),
                               "avisos": h.get("avisos", [])}, salvar=False)
                self._status("Transcrição recente aberta.")
                break


def _autoteste(app, pasta):
    """Usado só no teste automático do instalador (variável TRANSCRICAO_AUTOTESTE)."""
    from PIL import ImageGrab
    rel = {}
    os.makedirs(pasta, exist_ok=True)
    amostras = [os.path.join(pasta, f) for f in sorted(os.listdir(pasta)) if f.lower().endswith(FORMATOS)]
    filedialog.asksaveasfilename = lambda **k: os.path.join(pasta, "saida" + k.get("defaultextension", ".txt"))

    def foto(nome):
        app.update()
        x, y = app.winfo_rootx(), app.winfo_rooty()
        ImageGrab.grab(bbox=(x, y, x + app.winfo_width(), y + app.winfo_height())).save(os.path.join(pasta, nome))

    def p1():
        rel["ocr"] = app.selo_ocr.cget("text")
        app._incluir(amostras)
        app.after(800, lambda: (app.transcrever(), app.after(500, espera)))

    def espera():
        if app.ocupado:
            app.after(500, espera)
        else:
            app.after(800, p2)

    def gravar():
        with open(os.path.join(pasta, "relatorio.json"), "w", encoding="utf-8") as f:
            json.dump(rel, f, ensure_ascii=False, indent=2)

    def p2():
        try:
            p2_()
        except Exception:  # noqa: BLE001
            import traceback
            rel["erro"] = traceback.format_exc()
        gravar()
        app.destroy()

    def p2_():
        rel["avisos"] = getattr(app, "ultimo", {}).get("avisos")
        rel["status"] = app.status.cget("text")
        rel["amostras"] = amostras
        gravar()
        rel["texto"] = app._texto()
        rel["paciente"] = app.paciente.cget("text")
        from transcritor.extrair import localizar_tesseract, ocr_disponivel
        rel["tesseract"] = localizar_tesseract()
        rel["ocr_disponivel"] = ocr_disponivel()
        gravar()
        app.salvar_pdf()
        rel["pdf_ok"] = os.path.exists(os.path.join(pasta, "saida.pdf"))
        gravar()
        app.copiar()
        rel["copiar_ok"] = app.clipboard_get().strip() == rel["texto"]
        gravar()
        gravar()
        foto("tela.png")

    app.after(2500, p1)


def main():
    import sys
    if sys.stderr is None or sys.stdout is None:  # programa sem console (.exe): erros vão para um arquivo
        try:
            log = open(os.path.join(os.path.expanduser("~"), ".transcricao_exames_erros.log"), "a", encoding="utf-8")
            sys.stderr = sys.stderr or log
            sys.stdout = sys.stdout or log
        except OSError:
            pass
    app = App()
    pasta = os.environ.get("TRANSCRICAO_AUTOTESTE")
    if pasta:
        _autoteste(app, pasta)
    app.mainloop()


if __name__ == "__main__":
    main()
