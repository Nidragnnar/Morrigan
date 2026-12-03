<#
Roda DENTRO do Windows Sandbox (um Windows limpo e descartável).
Descompacta o Morrigan.zip, roda o instalador no modo automático e faz uma checagem.
Tudo vai para a pasta "resultados" (mapeada para o PC de verdade).
#>
$ErrorActionPreference = 'Continue'
$ProgressPreference = 'SilentlyContinue'
$desk = "$env:USERPROFILE\Desktop"
$res = "$desk\resultados"
$pacote = "$desk\pacote"
# Pasta de trabalho mapeada para o Z: do PC (o C: do PC tem pouco espaço livre).
$destino = "$desk\trabalho"
$morrigan = "$destino\Morrigan"
New-Item -ItemType Directory -Force $res | Out-Null
# Modelos do Ollama, cache do uv e Temp (instalador do Ollama ~1,8 GB) vão para a pasta de trabalho.
[Environment]::SetEnvironmentVariable('OLLAMA_MODELS', "$destino\ollama-models", 'User')
$env:OLLAMA_MODELS = "$destino\ollama-models"
$env:UV_CACHE_DIR = "$destino\uv-cache"
New-Item -ItemType Directory -Force "$destino\temp" | Out-Null
$env:TEMP = "$destino\temp"; $env:TMP = "$destino\temp"

# Vigia: desliga a Sandbox (descartando tudo) se o disco encher ou se o PC pedir (PARAR.txt).
Start-Job -ArgumentList $res -ScriptBlock {
    param($res)
    while ($true) {
        $livre = (Get-PSDrive C).Free / 1GB
        if ($livre -lt 4 -or (Test-Path "$res\PARAR.txt")) {
            Add-Content "$res\etapas.tsv" ("{0:HH:mm:ss}`tvigia`tFALHA`tparada de emergencia (C: {1:N1} GB livres)" -f (Get-Date), $livre)
            Set-Content "$res\FIM.txt" "parado pelo vigia"
            shutdown /s /t 0 /f
            break
        }
        Start-Sleep -Seconds 5
    }
} | Out-Null
Start-Transcript -Path "$res\transcricao.txt" -Force | Out-Null

function Marca($etapa, $ok, $detalhe = "") {
    $linha = "{0:HH:mm:ss}`t{1}`t{2}`t{3}" -f (Get-Date), $etapa, $(if ($ok) { 'OK' } else { 'FALHA' }), $detalhe
    Add-Content -Path "$res\etapas.tsv" -Value $linha -Encoding UTF8
    Write-Host $linha
}

$t0 = Get-Date
Marca "inicio" $true ("Windows build " + [Environment]::OSVersion.Version.Build)
Marca "python no sistema" (-not (Get-Command python -ErrorAction SilentlyContinue)) "esperado: nao existir"

# 1 e 2. Descompactar e rodar o instalador (automático, modelo pequeno, sem atalho)
function Instalar($zip, $nome, $registro) {
    try {
        Expand-Archive $zip -DestinationPath $destino -Force  # por cima: troca os arquivos do programa
        Marca "descompactar $nome" (Test-Path "$morrigan\instalar.bat") $morrigan
    } catch { Marca "descompactar $nome" $false $_.Exception.Message; return }
    $ti = Get-Date
    try {
        $extra = @()
        if (Test-Path "$pacote\sem-webview2.txt") { $extra = @('-SemWebView2') }  # rodada do aviso do WebView2
        & powershell -NoProfile -ExecutionPolicy Bypass -File "$morrigan\ferramentas\instalar.ps1" -Automatico -SemAtalho -Modelo "qwen3:1.7b" @extra *>&1 |
            Tee-Object -FilePath "$res\$registro" | Out-Null
        $ok = $LASTEXITCODE -eq 0 -and (Test-Path "$morrigan\.venv\Scripts\python.exe")
        Marca "instalador $nome" $ok ("{0:N0} s, codigo {1}" -f ((Get-Date) - $ti).TotalSeconds, $LASTEXITCODE)
    } catch { Marca "instalador $nome" $false $_.Exception.Message }
}

function Atualizacao($modo, $mais) {
    Copy-Item "$pacote\atualizacao.py" "$morrigan\atualizacao.py" -Force
    Push-Location $morrigan
    & "$morrigan\.venv\Scripts\python.exe" -X utf8 atualizacao.py $modo "$res" @mais *>&1 | Tee-Object -FilePath "$res\atualizacao-$modo.txt" | Out-Null
    Marca "dados $modo" ($LASTEXITCODE -eq 0) "codigo $LASTEXITCODE"
    Pop-Location
}

if (Test-Path "$pacote\Morrigan-anterior.zip") {
    # Atualização: a versão anterior, os dados de um usuário, e a nova por cima.
    Instalar "$pacote\Morrigan-anterior.zip" "anterior" "instalador-anterior.txt"
    Atualizacao "semear" @()
    Instalar "$pacote\Morrigan.zip" "por cima" "instalador.txt"
    Atualizacao "conferir" @((Get-Content "$pacote\versao-nova.txt" -Raw).Trim())
} else {
    Instalar "$pacote\Morrigan.zip" "" "instalador.txt"
}

# 3. Checagem da Morrigan instalada
if (Test-Path "$morrigan\.venv\Scripts\python.exe") {
    Copy-Item "$pacote\checagem.py" "$morrigan\checagem.py" -Force
    Push-Location $morrigan
    & "$morrigan\.venv\Scripts\python.exe" -X utf8 checagem.py "$res" *>&1 | Tee-Object -FilePath "$res\checagem.txt" | Out-Null
    Marca "checagem" ($LASTEXITCODE -eq 0) "codigo $LASTEXITCODE"
    Pop-Location
}

# 4. Espaço usado e configuração pessoal gerada
foreach ($p in $morrigan, "$destino\ollama-models", "$destino\uv-cache", "$env:LOCALAPPDATA\Programs\Ollama") {
    $gb = (Get-ChildItem $p -Recurse -File -Force -ErrorAction SilentlyContinue | Measure-Object Length -Sum).Sum / 1GB
    Marca "espaco" $true ("{0:N2} GB em {1}" -f $gb, $p)
}
if (Test-Path "$morrigan\config.local.toml") { Copy-Item "$morrigan\config.local.toml" "$res\config.local.toml" }

Marca "fim" $true ("{0:N0} s no total" -f ((Get-Date) - $t0).TotalSeconds)
Stop-Transcript | Out-Null
Set-Content -Path "$res\FIM.txt" -Value "terminou" -Encoding UTF8
# Desliga a Sandbox sozinha (descarta tudo e solta os arquivos da pasta de trabalho).
shutdown /s /t 15 /f
