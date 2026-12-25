"""Teste automático da janela no Windows: abre o programa, transcreve as amostras, salva prints e o resultado."""
import os, sys, json, traceback
AQUI = os.path.dirname(os.path.abspath(__file__))
PROG = os.path.join(AQUI, "..", "programa")
RES = os.path.join(AQUI, "..", "resultado")
os.makedirs(RES, exist_ok=True)
sys.path.insert(0, PROG); os.chdir(PROG)
rel = {}
try:
    import tkinter
    rel["tk_version"] = tkinter.TkVersion
    import app
    from tkinter import filedialog
    from PIL import ImageGrab
    a = app.App()
    rel["dnd"] = getattr(a, "TkdndVersion", None)
    import tkinter.font as tkf
    rel["tem_segoe"] = "Segoe UI" in tkf.families()
    amostras = [os.path.join(AQUI, "..", "amostras", f) for f in ("laboratorio-teste.pdf", "usg-teste.png")]
    filedialog.asksaveasfilename = lambda **k: os.path.join(RES, "saida" + k.get("defaultextension", ".txt"))

    def foto(nome):
        a.update(); x, y = a.winfo_rootx(), a.winfo_rooty()
        ImageGrab.grab(bbox=(x, y, x + a.winfo_width(), y + a.winfo_height())).save(os.path.join(RES, nome))

    def p1():
        rel["ocr"] = a.selo_ocr.cget("text")
        foto("1-inicio.png")
        a._incluir(amostras)
        a.after(700, p2)

    def p2():
        foto("2-arquivos.png")
        a.transcrever(); a.after(500, espera)

    def espera():
        if a.ocupado: a.after(500, espera)
        else: a.after(800, p3)

    def p3():
        foto("3-resultado.png")
        rel["texto"] = a._texto(); rel["status"] = a.status.cget("text")
        a.salvar_pdf(); a.salvar_txt(); a.copiar()
        rel["clipboard_ok"] = a.clipboard_get().strip() == rel["texto"]
        rel["pdf_salvo"] = os.path.exists(os.path.join(RES, "saida.pdf"))
        a._carregar_historico(); rel["historico"] = list(a.recentes.cget("values"))[:3]
        a.after(400, lambda: (foto("4-copiado.png"), a.destroy()))

    a.after(1200, lambda: rel.update(janela=a.winfo_width() and f"{a.winfo_width()}x{a.winfo_height()} tela {a.winfo_screenwidth()}x{a.winfo_screenheight()}"))
    a.after(2500, p1)
    a.mainloop()
    rel["ok"] = True
except Exception:
    rel["ok"] = False; rel["erro"] = traceback.format_exc()
with open(os.path.join(RES, "relatorio.json"), "w", encoding="utf-8") as f:
    json.dump(rel, f, ensure_ascii=False, indent=2)
print(json.dumps(rel, ensure_ascii=False, indent=2))
