# Transcrição de exames: site gratuito

Site que transforma laudos de exames na linha compacta do prontuário. Funciona **no próprio navegador**, sem servidor, sem cadastro e sem IA. Os arquivos **nunca saem do aparelho** de quem usa, e o site funciona no celular, com a câmera, e no computador.

```
14/11/2026
Hb 14,5    Leuc 6030    PQT 293000    VHs 9    PCR 1,3mg/dl    U 22    Cr 0,88    TFG 87 ...
USG mão E: sinais de rizartrose; leve espessamento das polias A1 dos quirodáctilos
```

## Publicar de graça no GitHub Pages (uns 10 minutos, sem programar)

1. Crie uma conta em **https://github.com**.
2. Clique em **+** (canto superior direito) → **New repository**.
   - Nome: `exames` (ou o que quiser)
   - Marque **Public**. No plano gratuito, o GitHub Pages só publica repositórios públicos. Só o código do site fica público; nenhum laudo vai para lá.
   - Clique em **Create repository**.
3. Na página do repositório, clique em **uploading an existing file**.
4. Abra a pasta do site no seu computador, **selecione tudo o que está dentro dela** (as pastas `js`, `vendor`, `icones` e os arquivos `index.html`, `sw.js` etc.) e **arraste para a página do GitHub**. Espere terminar de subir e clique em **Commit changes**.
   - Arraste o *conteúdo* da pasta, e não a pasta em si: o `index.html` precisa ficar na raiz do repositório.
5. Vá em **Settings → Pages**. Em **Branch**, escolha **main** e **/ (root)** e clique em **Save**.
6. Espere 1 ou 2 minutos e recarregue a página. Aparece o endereço do site, algo como:
   **`https://seu-usuario.github.io/exames/`**

Esse é o link para usar e compartilhar.

### No iPhone, como "app"

Abra o link no **Safari** → botão **Compartilhar** → **Adicionar à Tela de Início**. Depois do primeiro uso, o site funciona **até sem internet**.

### Para atualizar o site

Edite o arquivo, por exemplo `js/regras.js`, direto no GitHub (abra o arquivo → ícone de lápis → **Commit changes**), ou suba o arquivo novo do mesmo jeito do passo 4. Em 1 ou 2 minutos o site atualiza.

## Testar no computador antes de publicar

O site não abre com dois cliques no `index.html`, porque o navegador bloqueia por segurança. Use o `testar-no-computador.bat`, que precisa do Python instalado, e abra **http://localhost:8000**.

## Como usar

1. **Fotografar laudo** (celular) ou **Escolher arquivos** / arrastar (PDF, fotos, Word, TXT).
2. **Transcrever**. Na primeira vez que uma foto for lida, o leitor de fotos demora alguns segundos para carregar.
3. Confira o texto e os **Avisos** → **Copiar** ou **Baixar PDF**.

## Limitações (importante)

A transcrição é feita por **regras fixas, não por inteligência artificial**:
- **PDF digital de laboratório:** bom resultado na maioria dos laboratórios testados (Fleury, Dasa, Hermes Pardini, Hapvida, DB, Unimed e outros).
- **Fotos:** dependem de luz, foco e papel reto. Números podem sair errados.
- **Laudos de imagem:** copia a conclusão. Sem conclusão, resume as frases com achados alterados.
- **PDF corrompido:** alguns não abrem no navegador. Nesse caso, mande uma foto ou print.

**Sempre confira os valores com o laudo original antes de colar no prontuário.** Os avisos mostram o que merece atenção.

## Personalizar

- `js/regras.js`: siglas, nomes dos exames (como aparecem no laudo, em minúsculas e sem acento) e ordem da linha.
- `js/parser.js`: lógica da transcrição.
- `index.html`: textos e cores da página.

## Privacidade

Tudo roda no aparelho de quem usa: os arquivos não são enviados, e o site não tem servidor, cadastro nem rastreamento. O histórico das últimas transcrições fica salvo só naquele navegador, e o botão **Apagar histórico** limpa tudo.

## Créditos

Usa bibliotecas livres, incluídas na pasta `vendor`: pdf.js (Mozilla), Tesseract.js, Mammoth e jsPDF.
