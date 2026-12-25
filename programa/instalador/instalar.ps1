# Instalador do "Transcricao de exames (offline)"
# Instala automaticamente: Python, Tesseract (OCR), idioma Portugues do OCR,
# as bibliotecas do programa e um atalho na area de trabalho.
# Precisa de internet apenas durante a instalacao.

$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12

$App = Split-Path -Parent $PSScriptRoot
$Temp = Join-Path $env:TEMP "transcricao-instalador"
New-Item -ItemType Directory -Force -Path $Temp | Out-Null

$PY_URL = "https://www.python.org/ftp/python/3.12.8/python-3.12.8-amd64.exe"
$TESS_URL = "https://digi.bib.uni-mannheim.de/tesseract/tesseract-ocr-w64-setup-5.4.0.20240606.exe"
$POR_URL = "https://github.com/tesseract-ocr/tessdata_fast/raw/main/por.traineddata"
$ENG_URL = "https://github.com/tesseract-ocr/tessdata_fast/raw/main/eng.traineddata"
$OSD_URL = "https://github.com/tesseract-ocr/tessdata/raw/main/osd.traineddata"

function Passo($n, $txt) { Write-Host ""; Write-Host "[$n/5] $txt" -ForegroundColor Cyan }
function Ok($txt) { Write-Host "      OK - $txt" -ForegroundColor Green }
function Aviso($txt) { Write-Host "      $txt" -ForegroundColor Yellow }

function Atualizar-Path {
    $env:Path = [Environment]::GetEnvironmentVariable("Path", "Machine") + ";" + [Environment]::GetEnvironmentVariable("Path", "User")
}

function Tem-Winget { return [bool](Get-Command winget -ErrorAction SilentlyContinue) }

function Baixar($url, $destino) {
    Write-Host "      Baixando $(Split-Path -Leaf $destino)..."
    Invoke-WebRequest -Uri $url -OutFile $destino -UseBasicParsing
}

function Achar-Python {
    Atualizar-Path
    $cands = @()
    if (Get-Command py -ErrorAction SilentlyContinue) {
        try { $p = & py -3 -c "import sys,tkinter;print(sys.executable) if sys.version_info>=(3,10) else None" 2>$null; if ($p) { $cands += $p.Trim() } } catch {}
    }
    if (Get-Command python -ErrorAction SilentlyContinue) {
        try { $p = & python -c "import sys,tkinter;print(sys.executable) if sys.version_info>=(3,10) else None" 2>$null; if ($p) { $cands += $p.Trim() } } catch {}
    }
    $cands += Get-ChildItem "$env:LOCALAPPDATA\Programs\Python\Python3*\python.exe" -ErrorAction SilentlyContinue | Sort-Object FullName -Descending | ForEach-Object FullName
    $cands += Get-ChildItem "$env:ProgramFiles\Python3*\python.exe" -ErrorAction SilentlyContinue | Sort-Object FullName -Descending | ForEach-Object FullName
    foreach ($c in $cands) {
        if ($c -and (Test-Path $c) -and ($c -notmatch "WindowsApps")) { return $c }
    }
    return $null
}

function Achar-Tesseract {
    foreach ($c in @("$env:ProgramFiles\Tesseract-OCR\tesseract.exe", "${env:ProgramFiles(x86)}\Tesseract-OCR\tesseract.exe", "$env:LOCALAPPDATA\Programs\Tesseract-OCR\tesseract.exe")) {
        if ($c -and (Test-Path $c)) { return $c }
    }
    $g = Get-Command tesseract -ErrorAction SilentlyContinue
    if ($g) { return $g.Source }
    return $null
}

Write-Host "=============================================" -ForegroundColor Cyan
Write-Host "  Instalador - Transcricao de exames (offline)" -ForegroundColor Cyan
Write-Host "=============================================" -ForegroundColor Cyan
Write-Host "Pasta do programa: $App"

# ------------------------------------------------------------------ 1. Python
Passo 1 "Python"
$py = Achar-Python
if ($py) {
    Ok "ja instalado ($py)"
} else {
    $instalado = $false
    if (Tem-Winget) {
        Write-Host "      Instalando Python pelo winget..."
        try {
            winget install -e --id Python.Python.3.12 --scope user --silent --accept-package-agreements --accept-source-agreements | Out-Host
            $py = Achar-Python; $instalado = [bool]$py
        } catch { Aviso "winget falhou, tentando o instalador oficial." }
    }
    if (-not $instalado) {
        $exe = Join-Path $Temp "python-setup.exe"
        Baixar $PY_URL $exe
        Write-Host "      Instalando Python (pode levar alguns minutos)..."
        Start-Process -FilePath $exe -ArgumentList "/quiet InstallAllUsers=0 PrependPath=1 Include_launcher=1 Include_tcltk=1 Include_test=0" -Wait
        $py = Achar-Python
    }
    if (-not $py) { throw "Nao foi possivel instalar o Python. Instale manualmente em https://www.python.org/downloads (marque 'Add Python to PATH') e rode o instalador de novo." }
    Ok "Python instalado ($py)"
}

# ------------------------------------------------------------------ 2. Tesseract
Passo 2 "Tesseract (leitura de fotos e PDFs escaneados)"
$tess = Achar-Tesseract
if ($tess) {
    Ok "ja instalado ($tess)"
} else {
    Aviso "O Windows vai pedir permissao de administrador para instalar o Tesseract. Clique em 'Sim'."
    $ok = $false
    if (Tem-Winget) {
        try {
            winget install -e --id UB-Mannheim.TesseractOCR --silent --accept-package-agreements --accept-source-agreements | Out-Host
            $tess = Achar-Tesseract; $ok = [bool]$tess
        } catch { Aviso "winget falhou, tentando o instalador direto." }
    }
    if (-not $ok) {
        $exe = Join-Path $Temp "tesseract-setup.exe"
        Baixar $TESS_URL $exe
        Start-Process -FilePath $exe -ArgumentList "/S" -Verb RunAs -Wait
        $tess = Achar-Tesseract
    }
    if ($tess) { Ok "Tesseract instalado ($tess)" }
    else { Aviso "Tesseract NAO foi instalado. O programa vai funcionar so com PDFs digitais. Veja o LEIA-ME para instalar manualmente." }
}

# ------------------------------------------------------------------ 3. Idioma portugues
Passo 3 "Idioma portugues do OCR"
$tessdata = Join-Path $App "tessdata"
New-Item -ItemType Directory -Force -Path $tessdata | Out-Null
if ($tess) {
    $origem = Join-Path (Split-Path -Parent $tess) "tessdata"
    foreach ($f in @("eng.traineddata", "osd.traineddata", "por.traineddata")) {
        $src = Join-Path $origem $f
        if ((Test-Path $src) -and -not (Test-Path (Join-Path $tessdata $f))) { Copy-Item $src $tessdata }
    }
}
$falta = @{ "por.traineddata" = $POR_URL; "eng.traineddata" = $ENG_URL; "osd.traineddata" = $OSD_URL }
foreach ($f in $falta.Keys) {
    $dest = Join-Path $tessdata $f
    if (-not (Test-Path $dest)) {
        try { Baixar $falta[$f] $dest } catch { Aviso "Nao consegui baixar $f." }
    }
}
if (Test-Path (Join-Path $tessdata "por.traineddata")) { Ok "portugues pronto" } else { Aviso "Sem o portugues: a leitura de fotos fica pior." }

# ------------------------------------------------------------------ 4. Bibliotecas
Passo 4 "Bibliotecas do programa"
$venv = Join-Path $App ".venv"
$vpy = Join-Path $venv "Scripts\python.exe"
if (-not (Test-Path $vpy)) { & $py -m venv $venv }
if (-not (Test-Path $vpy)) { throw "Falha ao criar o ambiente do programa (.venv)." }
& $vpy -m pip install --upgrade pip --disable-pip-version-check -q
& $vpy -m pip install -r (Join-Path $App "requirements.txt") --disable-pip-version-check -q
if ($LASTEXITCODE -ne 0) { throw "Falha ao instalar as bibliotecas. Verifique a internet e tente de novo." }
Ok "bibliotecas instaladas"

# ------------------------------------------------------------------ 5. Atalho
Passo 5 "Atalho na area de trabalho"
$desk = [Environment]::GetFolderPath("Desktop")
$lnk = Join-Path $desk "Transcricao de exames.lnk"
$ws = New-Object -ComObject WScript.Shell
$s = $ws.CreateShortcut($lnk)
$s.TargetPath = Join-Path $venv "Scripts\pythonw.exe"
$s.Arguments = "`"" + (Join-Path $App "app.py") + "`""
$s.WorkingDirectory = $App
$s.Description = "Transcricao de exames (offline)"
$s.Save()
Ok "atalho criado: $lnk"

New-Item -ItemType File -Force -Path (Join-Path $App ".instalado") | Out-Null
Write-Host ""
Write-Host "Instalacao concluida! Abra pelo atalho 'Transcricao de exames' na area de trabalho." -ForegroundColor Green
