<#
Instalador da Morrigan para Windows 10/11. Rode pelo instalar.bat (dois cliques).
Pode rodar de novo à vontade: pula o que já estiver instalado.

Parâmetros (para testes):
  -Automatico   não pergunta nada (modelo qwen3:8b, sem cidade)
  -SemAtalho    não cria o atalho na área de trabalho
  -Modelo X     força o modelo do Ollama
  -SemWebView2  finge que falta o WebView2 e que o download falhou (mostra o aviso)

Parâmetros do instalador .exe (Morrigan-Setup):
  -Voz kokoro|piper  -Cidade "..."  respostas vindas das janelas
  -SemPerguntas      nunca pergunta no console (o que faltar fica no padrão)
  -Status arq.txt    escreve o andamento: "n|9|texto", "aviso|texto", "erro|texto" e "fim|ok"
  -Antiga pasta      traz os dados de uma instalação antiga pelo zip (sem apagar nada lá)
Voz e modelo já gravados no config.local.toml não são perguntados de novo.
#>
param(
    [switch] $Automatico,
    [switch] $SemAtalho,
    [string] $Modelo = "",
    [switch] $SemWebView2,
    [ValidateSet('', 'kokoro', 'piper')] [string] $Voz = "",
    [string] $Cidade = "",
    [switch] $SemPerguntas,
    [string] $Status = "",
    [string] $Antiga = ""
)

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'  # sem isso, downloads no PowerShell 5.1 ficam 30x mais lentos
$Raiz = Split-Path -Parent $PSScriptRoot
Set-Location $Raiz
. "$PSScriptRoot\instalar_funcoes.ps1"
$local = Join-Path $Raiz 'config.local.toml'

function Passo($n, $msg) { $script:passo = $n; Write-Host ""; Write-Host "[$n/9] $msg" -ForegroundColor Cyan; Escrever-Status $Status "$n|9|$msg" }
function Ok($msg)        { Write-Host "      $msg" -ForegroundColor Green }
function Aviso($msg)     { Write-Host "      $msg" -ForegroundColor Yellow; Escrever-Status $Status "aviso|$msg" }
function Falha($msg)     { Write-Host ""; Write-Host "ERRO: $msg" -ForegroundColor Red; Escrever-Status $Status "erro|$msg"; throw $msg }

# Qualquer erro que não passou pelo Falha (internet caiu, disco cheio...) chega à tela com o passo.
$script:passo = 0
trap { Erro-Inesperado $Status $script:passo $_.Exception.Message; break }

# Única pergunta no console; o instalador .exe nunca chega aqui.
function Perguntar($texto) {
    if ($SemPerguntas -or $Automatico) { throw "Pergunta sem console: $texto" }
    return Read-Host $texto
}

function Salvar-Pessoal($secao, $chave, $valor) {
    # O valor vai por variável de ambiente para acentos chegarem certos ao Python.
    $env:MORRIGAN_VALOR = $valor
    & "$Raiz\.venv\Scripts\python.exe" -c "import os; from morrigan.config import salvar_valor; salvar_valor('$secao', '$chave', os.environ['MORRIGAN_VALOR'])"
    if ($LASTEXITCODE -ne 0) { Falha "Não consegui salvar $chave no config.local.toml." }
}

function Atualizar-Path {
    $m = [Environment]::GetEnvironmentVariable('Path', 'Machine')
    $u = [Environment]::GetEnvironmentVariable('Path', 'User')
    $env:Path = [Environment]::ExpandEnvironmentVariables("$m;$u")
}

Write-Host "=========================================" -ForegroundColor Magenta
Write-Host "  Instalador da Morrigan" -ForegroundColor Magenta
Write-Host "  Assistente de voz que roda no seu PC" -ForegroundColor Magenta
Write-Host "=========================================" -ForegroundColor Magenta
Write-Host "Vai baixar de 5 a 12 GB no total (a maior parte é o 'cérebro')."
Write-Host "Pasta: $Raiz"
# O instalador .exe usa o número do processo para o botão Cancelar.
Escrever-Status $Status "pid|$PID"

# Quem usava a Morrigan pelo zip: traz memórias, lembretes, ajustes, vozes e reconhecimento.
if ($Antiga) {
    try { $copiados = Copiar-Antiga $Antiga $Raiz } catch { Falha $_.Exception.Message }
    Limpar-AtalhosAntigos $Antiga @((Join-Path ([Environment]::GetFolderPath('Desktop')) 'Morrigan.lnk'),
                                    (Join-Path ([Environment]::GetFolderPath('Startup')) 'Morrigan.lnk'))
    Ok ("Trouxe da pasta antiga: " + ($(if ($copiados) { $copiados -join ', ' } else { 'nada novo' })))
}
# Primeira vez = voz e cérebro ainda não escolhidos (se a instalação parar no meio, pergunta de novo).
$primeira = -not ((Ler-Pessoal $local 'voz' 'motor') -and (Ler-Pessoal $local 'cerebro' 'modelo'))

# ---------------------------------------------------------------- 1. Windows
Passo 1 "Conferindo o Windows"
if ([Environment]::OSVersion.Version.Build -lt 17763) { Falha "Precisa do Windows 10 (versão 1809) ou mais novo." }
Ok "Windows ok."

# ---------------------------------------------------------------- 2. WebView2 (o painel precisa)
Passo 2 "Conferindo o WebView2 (o painel precisa)"
# Já vem no Windows 11 e na maioria dos Windows 10. Falhar aqui nunca para a instalação.
function Tem-WebView2 {
    if ($SemWebView2) { return $false }
    $id = '{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}'
    foreach ($k in "HKLM:\SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients\$id",
                   "HKCU:\Software\Microsoft\EdgeUpdate\Clients\$id") {
        $v = (Get-ItemProperty -Path $k -Name pv -ErrorAction SilentlyContinue).pv
        if ($v -and $v -ne '0.0.0.0') { return $true }
    }
    return $false
}
if (Tem-WebView2) {
    Ok "WebView2 ok."
} else {
    $aviso = "O painel não vai abrir; o resto funciona. Veja o GUIA (parte do painel)."
    try {
        Write-Host "      Instalando o WebView2 da Microsoft (uns 2 MB, mais o download dele)..."
        $wv = Join-Path $env:TEMP 'MicrosoftEdgeWebview2Setup.exe'
        $url = 'https://go.microsoft.com/fwlink/p/?LinkId=2124703'
        if ($SemWebView2) { $url = 'https://invalido.morrigan.test/MicrosoftEdgeWebview2Setup.exe' }  # teste: download falha
        Invoke-WebRequest -Uri $url -OutFile $wv -UseBasicParsing -TimeoutSec 120
        # Espera só o instalador: no PowerShell 5.1 o Start-Process com espera aguarda também os filhos
        # (o atualizador da Microsoft fica rodando) e o passo parecia travado.
        $p = Start-Process -FilePath $wv -ArgumentList '/silent /install' -PassThru
        $terminou = $p.WaitForExit(300000)  # até 5 minutos
        Remove-Item $wv -ErrorAction SilentlyContinue
        if (Tem-WebView2) { Ok "WebView2 instalado." }
        elseif (-not $terminou) { Aviso "O WebView2 demorou demais para instalar. $aviso" }
        else { Aviso "O WebView2 não ficou instalado (código $($p.ExitCode)). $aviso" }
    } catch {
        Aviso "Não consegui instalar o WebView2. $aviso"
    }
}

# ---------------------------------------------------------------- 3. uv (traz o Python junto)
Passo 3 "Instalando o uv (gerenciador do Python)"
Atualizar-Path
if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
    Invoke-RestMethod -Uri 'https://astral.sh/uv/install.ps1' -UseBasicParsing | Invoke-Expression
    $env:Path = "$env:USERPROFILE\.local\bin;$env:Path"
    if (-not (Get-Command uv -ErrorAction SilentlyContinue)) { Falha "Não consegui instalar o uv. Feche, abra de novo e rode o instalador outra vez." }
}
Ok "uv pronto."

# ---------------------------------------------------------------- 4. Ollama (o 'cérebro')
Passo 4 "Instalando o Ollama (roda o cérebro da Morrigan)"
$ollama = (Get-Command ollama -ErrorAction SilentlyContinue).Source
if (-not $ollama -and (Test-Path "$env:LOCALAPPDATA\Programs\Ollama\ollama.exe")) { $ollama = "$env:LOCALAPPDATA\Programs\Ollama\ollama.exe" }
if (-not $ollama) {
    $setup = Join-Path $env:TEMP 'OllamaSetup.exe'
    Write-Host "      Baixando o Ollama (~2 GB)..."
    Invoke-WebRequest -Uri 'https://ollama.com/download/OllamaSetup.exe' -OutFile $setup -UseBasicParsing
    Write-Host "      Instalando (pode levar alguns minutos)..."
    # O instalador do Ollama é Inno Setup. Não usar Start-Process -Wait: ele espera também o
    # aplicativo do Ollama que a instalação abre no fim (e que nunca fecha), travando aqui.
    $proc = Start-Process -FilePath $setup -ArgumentList '/VERYSILENT', '/SUPPRESSMSGBOXES', '/NORESTART', '/SP-' -PassThru
    if (-not $proc.WaitForExit(30 * 60 * 1000)) { Falha "A instalação do Ollama passou de 30 minutos. Instale pelo site ollama.com e rode este instalador de novo." }
    Remove-Item $setup -ErrorAction SilentlyContinue
    Atualizar-Path
    $ollama = "$env:LOCALAPPDATA\Programs\Ollama\ollama.exe"
    if (-not (Test-Path $ollama)) { Falha "O Ollama não ficou instalado. Instale pelo site ollama.com e rode este instalador de novo." }
}
# Espera o serviço do Ollama responder.
$pronto = $false
for ($i = 0; $i -lt 60; $i++) {
    try { Invoke-RestMethod 'http://127.0.0.1:11434/api/tags' -TimeoutSec 2 | Out-Null; $pronto = $true; break } catch { }
    if ($i -eq 3) { Start-Process -FilePath $ollama -ArgumentList 'serve' -WindowStyle Hidden }
    Start-Sleep -Seconds 1
}
if (-not $pronto) { Falha "O Ollama não respondeu. Abra o Ollama pelo Menu Iniciar e rode este instalador de novo." }
Ok "Ollama pronto."

# ---------------------------------------------------------------- 5. Programa e bibliotecas
Passo 5 "Instalando a Morrigan e as bibliotecas (Python incluso)"
# Reconhecimento de fala e vozes precisam do Visual C++ Redistributable (Windows limpo não tem).
function Tem-VCRedist {
    foreach ($k in 'HKLM:\SOFTWARE\Microsoft\VisualStudio\14.0\VC\Runtimes\X64',
                   'HKLM:\SOFTWARE\WOW6432Node\Microsoft\VisualStudio\14.0\VC\Runtimes\X64') {
        $v = Get-ItemProperty -Path $k -ErrorAction SilentlyContinue
        if ($v -and $v.Installed -eq 1) { return $true }
    }
    return $false
}
if (-not (Tem-VCRedist)) {
    Write-Host "      Instalando o Visual C++ da Microsoft (o Windows vai pedir permissão)..."
    $vc = Join-Path $env:TEMP 'vc_redist.x64.exe'
    Invoke-WebRequest -Uri 'https://aka.ms/vs/17/release/vc_redist.x64.exe' -OutFile $vc -UseBasicParsing
    # Pelo .exe o pedido de permissão pode aparecer só como um escudo piscando na barra de tarefas.
    Escrever-Status $Status "5|9|O Windows vai pedir permissão para o Visual C++: clique em Sim (se não aparecer, procure o escudo piscando na barra de tarefas)"
    $p = Start-Process -FilePath $vc -ArgumentList '/install', '/quiet', '/norestart' -Verb RunAs -PassThru
    if (-not $p.WaitForExit(20 * 60 * 1000)) {
        Falha "O Visual C++ não terminou em 20 minutos (a permissão do Windows ficou sem resposta?). Rode o instalador de novo."
    }
    Escrever-Status $Status "5|9|Instalando a Morrigan e as bibliotecas (Python incluso)"
    Remove-Item $vc -ErrorAction SilentlyContinue
    # 0 = ok, 3010 = ok (pede reiniciar depois), 1638 = já havia versão mais nova
    if ($p.ExitCode -notin 0, 3010, 1638 -or -not (Tem-VCRedist)) {
        Falha "Não consegui instalar o Visual C++ (código $($p.ExitCode)). Instale pelo site da Microsoft: https://aka.ms/vs/17/release/vc_redist.x64.exe"
    }
    Ok "Visual C++ instalado."
}
& uv sync --python 3.13 --no-dev
if ($LASTEXITCODE -ne 0) { Falha "uv sync falhou. Veja as mensagens acima." }
Ok "Programa instalado."

# Respostas: parâmetro > o que já está no config.local.toml > pergunta. Gravadas antes dos downloads.
$motorVoz = $Voz
if (-not $motorVoz) { $motorVoz = Ler-Pessoal $local 'voz' 'motor' }
if (-not $motorVoz) {
    $motorVoz = 'piper'
    if (-not ($Automatico -or $SemPerguntas)) {
        Write-Host "      Qual voz você prefere para a Morrigan?"
        Write-Host "        1) Feminina (mais natural, começa a falar um pouco depois)"
        Write-Host "        2) Masculina (a mais rápida)"
        if ((Perguntar "      Digite 1 ou 2 e aperte Enter") -eq '1') { $motorVoz = 'kokoro' }
    }
}
if (-not $Modelo) { $Modelo = Ler-Pessoal $local 'cerebro' 'modelo' }
if (-not $Modelo) {
    if ($Automatico) { $Modelo = 'qwen3:8b' }
    elseif ($SemPerguntas) { $Modelo = 'qwen3:1.7b' }
    else {
        Write-Host "      Qual é a placa de vídeo do seu PC?"
        Write-Host "        1) 8 GB ou mais (ex.: RX 7600, RTX 3060/4060)  -> mais esperto (5 GB + 2,5 GB de reserva)"
        Write-Host "        2) 4 a 6 GB (ex.: GTX 1650, RX 580)              -> médio (2,5 GB)"
        Write-Host "        3) Não sei / sem placa de vídeo                  -> leve (1,4 GB)"
        $r = Perguntar "      Digite 1, 2 ou 3 e aperte Enter"
        $Modelo = switch ($r) { '1' { 'qwen3:8b' } '2' { 'qwen3:4b' } default { 'qwen3:1.7b' } }
    }
}
# Escolhas pessoais vão para config.local.toml (o config.toml fica como veio).
Salvar-Pessoal 'voz' 'motor' $motorVoz
Salvar-Pessoal 'cerebro' 'modelo' $Modelo
if ($Cidade) { Salvar-Pessoal 'clima' 'cidade' $Cidade.Replace('"', '') }

# ---------------------------------------------------------------- 6. Voz
Passo 6 "Baixando as vozes em português (175 MB)"
$vozes = Join-Path $Raiz 'vozes'
New-Item -ItemType Directory -Force $vozes | Out-Null
$base = 'https://huggingface.co/rhasspy/piper-voices/resolve/main/pt/pt_BR/faber/medium/pt_BR-faber-medium.onnx'
Baixar $base "$vozes\pt_BR-faber-medium.onnx"
Baixar "$base.json" "$vozes\pt_BR-faber-medium.onnx.json"
# Voz feminina (Kokoro, ~115 MB).
$kok = 'https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0'
foreach ($f in 'kokoro-v1.0.int8.onnx', 'voices-v1.0.bin') { Baixar "$kok/$f" "$vozes\$f" }
Ok "Vozes prontas."

# ---------------------------------------------------------------- 7. Cérebro (modelo)
Passo 7 "Baixando o cérebro ($Modelo)"
# Já baixado (atualização): não baixa de novo, e assim funciona até sem internet.
$lista = & $ollama list
foreach ($m in Modelos-Para-Baixar $Modelo) {
    $busca = $m -eq $ModeloBusca  # qwen3-embedding: busca por significado na memória
    if ($busca -and -not (Tem-Modelo $lista $m)) { Write-Host "      Baixando a busca por significado na memória ($m, 640 MB)..." }
    elseif ($m -ne $Modelo -and -not (Tem-Modelo $lista $m)) { Write-Host "      Baixando o cérebro de reserva ($m, 2,5 GB)..." }
    if (-not (Tem-Modelo $lista $m)) {
        & $ollama pull $m
        if ($LASTEXITCODE -eq 0) { continue }
        # Sem a reserva ela funciona como antes (com a placa cheia usa o leve): só avisa.
        if ($m -eq $Modelo) { Falha "Não consegui baixar o modelo $m." }
        # Sem a busca por significado, a memória busca só por palavras: também só avisa.
        if ($busca) { Aviso "Não consegui baixar a busca por significado ($m). A Morrigan funciona sem ele, buscando só por palavras." }
        else { Aviso "Não consegui baixar o cérebro de reserva $m. A Morrigan funciona sem ele." }
    }
}
Ok "Cérebro $Modelo pronto."

# ---------------------------------------------------------------- 8. Reconhecimento de fala
Passo 8 "Baixando o reconhecimento de fala e a voz do dono (530 MB)"
& "$Raiz\.venv\Scripts\python.exe" -c "from morrigan.config import carregar; from morrigan.ouvido import Transcritor; Transcritor(carregar())"
if ($LASTEXITCODE -ne 0) { Falha "Não consegui baixar o reconhecimento de fala." }
# Voz do dono (26,5 MB, assinatura conferida): sem ele, ela baixa na hora de aprender a primeira voz.
& "$Raiz\.venv\Scripts\python.exe" -c "import sys; from morrigan.voz_dono import baixar_modelo; sys.exit(0 if baixar_modelo() else 1)"
if ($LASTEXITCODE -ne 0) { Aviso "Não consegui baixar o modelo da voz do dono. Ela baixa quando você pedir: Morrigan, aprende a minha voz." }
Ok "Reconhecimento pronto."

# ---------------------------------------------------------------- 9. Cidade, ícone e atalho
Passo 9 "Últimos ajustes"
if ($primeira -and -not $Cidade -and -not ($Automatico -or $SemPerguntas)) {
    $cidade = Perguntar "      Sua cidade, para a previsão do tempo (Enter para pular)"
    if ($cidade) { Salvar-Pessoal 'clima' 'cidade' $cidade.Replace('"', '') }
}
& "$Raiz\.venv\Scripts\python.exe" -c "from morrigan.bandeja import _imagem; _imagem((150, 80, 200)).save('morrigan.ico', sizes=[(16,16),(32,32),(48,48),(64,64)])"
if (-not $SemAtalho) {
    $atalho = Join-Path ([Environment]::GetFolderPath('Desktop')) 'Morrigan.lnk'
    $sh = New-Object -ComObject WScript.Shell
    $lnk = $sh.CreateShortcut($atalho)
    $lnk.TargetPath = "$Raiz\.venv\Scripts\pythonw.exe"
    $lnk.Arguments = '-m morrigan'
    $lnk.WorkingDirectory = $Raiz
    $lnk.IconLocation = "$Raiz\morrigan.ico"
    $lnk.Description = 'Morrigan, assistente de voz'
    $lnk.Save()
    Ok "Atalho 'Morrigan' criado na área de trabalho."
}

Write-Host ""
Write-Host "=========================================" -ForegroundColor Green
Write-Host "  Pronto! A Morrigan está instalada." -ForegroundColor Green
Write-Host "=========================================" -ForegroundColor Green
Write-Host "Abra pelo atalho 'Morrigan' na área de trabalho."
Write-Host "Espere ela dizer 'Morrigan pronta' e fale: 'Morrigan, que horas são?'"
Write-Host "O guia completo está em GUIA.md."
Escrever-Status $Status 'fim|ok'
