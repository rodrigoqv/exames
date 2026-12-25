# Transcrição de exames (offline)

Programa para Windows que transforma laudos de exames na linha compacta do prontuário, **sem internet e sem custo**. Os laudos nunca saem do seu computador.

```
14/11/2026
Hb 14,5    Leuc 6030    PQT 293000    VHs 9    PCR 1,3mg/dl    U 22    Cr 0,88    TFG 87 ...
USG mao E:
ANÁLISE:
Tendões flexores e extensores de ecotextura e espessura preservadas.
...
OPINIÃO:
Sinais de rizartrose.
```

## Instalação (uma vez só, automática)

1. Descompacte esta pasta num lugar fixo (ex.: `Documentos\Transcricao`).
2. Dê dois cliques em **`INSTALAR.bat`** e espere (5 a 15 minutos, precisa de internet só agora).

O instalador faz tudo sozinho:

| Passo | O que instala |
|---|---|
| 1 | **Python 3.12**, se ainda não tiver |
| 2 | **Tesseract**, o leitor de fotos e PDFs escaneados. O Windows pede permissão de administrador: clique em **Sim** |
| 3 | O **idioma português** do Tesseract, na pasta `tessdata` do programa |
| 4 | As bibliotecas do programa, na pasta `.venv` |
| 5 | Um **atalho "Transcricao de exames"** na área de trabalho |

Depois disso, abra sempre pelo atalho, sem internet.

> Se o Windows mostrar "O Windows protegeu o computador", clique em **Mais informações → Executar assim mesmo**.
> Se algo falhar, a janela mostra a mensagem de erro em vermelho. Rode o `INSTALAR.bat` de novo: ele pula o que já está instalado.

**Opcional, programa .exe:** depois de instalar, rode `criar_exe.bat`. Ele cria `dist\Transcricao de Exames\Transcricao de Exames.exe`, que abre sem janela preta.

**Instalação manual (se o automático não funcionar):** instale o Python em python.org marcando "Add Python to PATH". Instale o Tesseract pelo instalador do UB Mannheim (github.com/UB-Mannheim/tesseract/wiki), marcando *Portuguese* em *Additional language data*. Depois rode o `INSTALAR.bat` de novo.

## Como usar

1. Clique em **Escolher arquivos** ou **arraste** os laudos para a área azul (PDF, JPG, PNG, HEIC, Word .docx, TXT, HTML; pode arrastar uma pasta inteira). Limite: até 40 arquivos por vez.
2. Clique em **Transcrever**.
3. Confira o resultado e os avisos em laranja, edite se precisar e clique em **Copiar** (ou **Salvar PDF** / **Salvar .txt**).
4. As últimas 15 transcrições ficam em **Transcrições recentes**, no pé da tela.

## O que ele faz bem e o que não faz

| Situação | Resultado esperado |
|---|---|
| PDF digital de laboratório (Fleury, Dasa, Hermes Pardini, Hapvida, DB, Unimed etc.) | Bom: a maioria dos exames sai certa |
| PDF escaneado com boa qualidade | Razoável |
| Foto de celular do laudo | Variável: depende de luz, foco e papel reto. Confira sempre |
| Laudos de imagem (USG, RM, TC, RX, DMO) | Copia o **laudo completo** (indicação, técnica, análise e conclusão), sem cabeçalho, rodapé e assinatura |
| MAPA | Resume as médias, o descenso e a conclusão numa linha |

**Este programa usa regras fixas, não inteligência artificial.** Ele pode errar ou deixar de fora exames com formato diferente do esperado. Por isso:
- leia os **Avisos** (exames sem valor encontrado, páginas lidas por OCR, nomes de paciente diferentes, creatina × creatinina);
- **confira os números com o laudo original** antes de colar no prontuário.

Dicas para fotos: uma página por foto, celular paralelo ao papel, boa luz, sem sombra e sem marca-texto sobre os números.

## Personalizar

- **Siglas, nomes de exames e ordem:** edite `transcritor/regras.py`. Cada linha tem a sigla, o jeito como o nome aparece no laudo (sem acentos, em minúsculas) e o tipo de resultado. A lista `ORDEM` define a sequência da linha.
- **Lógica de leitura:** `transcritor/parser.py`.
- **Janela (feita com CustomTkinter):** `app.py`.

## Problemas comuns

- **"Tesseract não encontrado"**: rode o `INSTALAR.bat` de novo e clique em *Sim* quando o Windows pedir permissão. Se instalou em outra pasta, crie a variável de ambiente `TESSERACT_CMD` com o caminho completo do `tesseract.exe`.
- **Exame que não aparece**: provavelmente o nome está escrito de outra forma no laudo. Acrescente o nome em `transcritor/regras.py`.
- **Arrastar e soltar não funciona**: use o botão *Escolher arquivos* (o arrastar depende da biblioteca `tkinterdnd2`).
