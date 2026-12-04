<#
Roda DENTRO do Windows Sandbox (um Windows limpo e descartável).
Descompacta o Morrigan.zip, roda o instalador no modo automático e faz uma checagem.
Com Morrigan-Setup.exe no pacote: testa o instalador .exe (primeira, por cima, desinstalar).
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
function Instalar($zip, $nome, $registro, $base = $destino) {
    $morrigan = "$base\Morrigan"
    try {
        Expand-Archive $zip -DestinationPath $base -Force  # por cima: troca os arquivos do programa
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

function Atualizacao($modo, $mais, $pasta = $morrigan, $nome = $modo) {
    Copy-Item "$pacote\atualizacao.py" "$pasta\atualizacao.py" -Force
    Push-Location $pasta
    & "$pasta\.venv\Scripts\python.exe" -X utf8 atualizacao.py $modo "$res" @mais *>&1 | Tee-Object -FilePath "$res\atualizacao-$nome.txt" | Out-Null
    Marca "dados $nome" ($LASTEXITCODE -eq 0) "codigo $LASTEXITCODE"
    Pop-Location
    Remove-Item "$pasta\atualizacao.py" -Force  # não fica sobrando na pasta (a desinstalação confere)
}

# Instalador .exe em silêncio; o registro do Inno e o do instalar.ps1 vão para os resultados.
function RodarExe($nome, $mais) {
    $a = @('/VERYSILENT', '/SUPPRESSMSGBOXES', '/NORESTART', "/DIR=`"$morrigan`"", "/LOG=`"$res\setup-$nome.txt`"") + $mais
    if (Test-Path "$pacote\sem-webview2.txt") { $a += '/SEMWEBVIEW2=1' }
    $p = Start-Process "$pacote\Morrigan-Setup.exe" -ArgumentList $a -PassThru
    $null = $p.Handle  # guarda o código de saída
    $p.WaitForExit()
    if (Test-Path "$morrigan\instalacao.log") { Copy-Item "$morrigan\instalacao.log" "$res\instalacao-$nome.txt" -Force }
    return $p.ExitCode
}

function MorriganAberta {
    [bool](Get-CimInstance Win32_Process -Filter "Name='pythonw.exe' or Name='python.exe'" |
        Where-Object { $_.CommandLine -match '-m\s+morrigan(\s|$)' })
}

# O desinstalador se relança de uma cópia no Temp: espera o unins000.exe sumir da pasta.
function Desinstalar($mais) {
    if (-not (Test-Path "$morrigan\unins000.exe")) { return $false }
    Start-Process "$morrigan\unins000.exe" -ArgumentList (@('/VERYSILENT', '/SUPPRESSMSGBOXES', '/NORESTART') + $mais) | Out-Null
    for ($i = 0; $i -lt 600 -and (Test-Path "$morrigan\unins000.exe"); $i++) { Start-Sleep 1 }
    Start-Sleep 5
    return -not (Test-Path "$morrigan\unins000.exe")
}

$exe = Test-Path "$pacote\Morrigan-Setup.exe"
$versaoNova = if (Test-Path "$pacote\versao-nova.txt") { (Get-Content "$pacote\versao-nova.txt" -Raw).Trim() } else { "" }
$menu = "$env:APPDATA\Microsoft\Windows\Start Menu\Programs\Morrigan.lnk"
$mesa = "$env:USERPROFILE\Desktop\Morrigan.lnk"
if ($exe) {
    # 1. Primeira instalação pelo .exe (com -Anterior: trazendo os dados da pasta antiga do zip)
    $antiga = ""
    if (Test-Path "$pacote\Morrigan-anterior.zip") {
        Instalar "$pacote\Morrigan-anterior.zip" "anterior" "instalador-anterior.txt" "$destino\Antiga"
        $antiga = "$destino\Antiga\Morrigan"
        Atualizacao "semear" @() $antiga "semear-antiga"
    } else {
        # Sem pasta antiga: pasta com espaço e acento, e antes uma tentativa cancelada no meio
        $morrigan = "$destino\Pasta Ação\Morrigan"
        # A cidade vai já aqui: se esta tentativa passar do passo 5, a próxima não é mais "primeira vez"
        $c = RodarExe "cancelado" @('/VOZ=piper', '/MODELO=qwen3:1.7b', '/CIDADE="São José d''Ávila (SP) & 1^!"', '/CANCELARTESTE=90')
        Start-Sleep 10
        $sobrou = @(Get-CimInstance Win32_Process | Where-Object {
            $_.CommandLine -match 'instalar\.ps1' -or $_.Name -match '^(uv|OllamaSetup|vc_redist)' })
        # Código 1 por cancelamento de verdade (não por uma falha qualquer antes dos 90 s)
        $cancelou = [bool](Select-String -Path "$res\setup-cancelado.txt" -Pattern 'foi cancelada' -Quiet)
        $passo = (Select-String -Path "$res\setup-cancelado.txt" -Pattern 'Cancelado no passo \d+' | Select-Object -Last 1).Matches.Value
        Marca "exe cancelado" ($c -eq 1 -and $cancelou -and $sobrou.Count -eq 0) ("codigo {0}, {1}, sobrou: {2}" -f $c, $passo, (($sobrou | ForEach-Object { $_.Name }) -join ', '))
    }
    $mais = @('/VOZ=piper', '/MODELO=qwen3:1.7b')
    if ($antiga) { $mais += "/ANTIGA=`"$antiga`"" }
    else { $mais += '/CIDADE="São José d''Ávila (SP) & 1^!"' }
    $ti = Get-Date
    $c = RodarExe "primeira" $mais
    Marca "exe primeira" ($c -eq 0 -and (Test-Path "$morrigan\.venv\Scripts\python.exe") -and (Test-Path $menu) -and (Test-Path $mesa)) ("{0:N0} s, codigo {1}, atalho na area de trabalho {2}" -f ((Get-Date) - $ti).TotalSeconds, $c, (Test-Path $mesa))
    if ($antiga) { Atualizacao "conferir" @($versaoNova) $morrigan "conferir-migrou" }
    else {
        # A cidade com acento, apóstrofo, parênteses, & ^ ! chega igual (antes do semear, que troca a cidade)
        $linhas = @(Get-Content "$morrigan\config.local.toml" -Encoding UTF8)
        Marca "cidade dificil" ($linhas -contains 'cidade = "São José d''Ávila (SP) & 1^!"') (($linhas | Select-String 'cidade') -join ' ')
        Atualizacao "semear" @()
    }

    # 2. Por cima, com a Morrigan aberta: fecha, troca os arquivos, não pergunta, dados ficam
    Start-Process "$morrigan\.venv\Scripts\pythonw.exe" -ArgumentList '-m', 'morrigan' -WorkingDirectory $morrigan | Out-Null
    Start-Sleep 20
    $aberta = MorriganAberta
    $ti = Get-Date
    $c = RodarExe "por-cima" @()
    $fechada = -not (MorriganAberta)
    $modelo = [bool](Select-String -Path "$morrigan\config.local.toml" -Pattern 'qwen3:1.7b' -SimpleMatch -Quiet)
    Marca "exe por cima" ($c -eq 0 -and $fechada -and $modelo) ("{0:N0} s, codigo {1}, aberta antes {2}, fechada {3}, modelo mantido {4}" -f ((Get-Date) - $ti).TotalSeconds, $c, $aberta, $fechada, $modelo)
    Atualizacao "conferir" @($versaoNova) $morrigan "conferir-por-cima"
} elseif (Test-Path "$pacote\Morrigan-anterior.zip") {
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
    Remove-Item "$morrigan\checagem.py" -Force
}

# 4. Espaço usado e configuração pessoal gerada
foreach ($p in $morrigan, "$destino\ollama-models", "$destino\uv-cache", "$env:LOCALAPPDATA\Programs\Ollama") {
    $gb = (Get-ChildItem $p -Recurse -File -Force -ErrorAction SilentlyContinue | Measure-Object Length -Sum).Sum / 1GB
    Marca "espaco" $true ("{0:N2} GB em {1}" -f $gb, $p)
}
if (Test-Path "$morrigan\config.local.toml") { Copy-Item "$morrigan\config.local.toml" "$res\config.local.toml" }

# 5. Desinstalar pelo .exe: sem os dados (ficam) e, depois de reinstalar, com os dados (some tudo)
if ($exe) {
    $ok = Desinstalar @()
    $foram = -not (Test-Path "$morrigan\.venv") -and -not (Test-Path "$morrigan\vozes") -and -not (Test-Path "$morrigan\morrigan") -and -not (Test-Path $menu) -and -not (Test-Path $mesa)
    $ficaram = (Test-Path "$morrigan\memoria.json") -and (Test-Path "$morrigan\config.local.toml")
    Marca "desinstalar sem dados" ($ok -and $foram -and $ficaram) ("desinstalou {0}, programa saiu {1}, dados ficaram {2}: {3}" -f $ok, $foram, $ficaram, ((Get-ChildItem $morrigan -Force -Name -ErrorAction SilentlyContinue) -join ', '))
    $c = RodarExe "reinstalar" @()
    Marca "reinstalar" ($c -eq 0 -and (Test-Path "$morrigan\.venv\Scripts\python.exe") -and (Test-Path $mesa)) "codigo $c, atalho na area de trabalho $(Test-Path $mesa)"
    $ok = Desinstalar @('/APAGARDADOS=1')
    $sumiu = -not (Test-Path $morrigan)
    Marca "desinstalar com dados" ($ok -and $sumiu) ("desinstalou {0}, pasta sumiu {1}: {2}" -f $ok, $sumiu, ((Get-ChildItem $morrigan -Force -Name -ErrorAction SilentlyContinue) -join ', '))
}

Marca "fim" $true ("{0:N0} s no total" -f ((Get-Date) - $t0).TotalSeconds)
Stop-Transcript | Out-Null
Set-Content -Path "$res\FIM.txt" -Value "terminou" -Encoding UTF8
# Desliga a Sandbox sozinha (descarta tudo e solta os arquivos da pasta de trabalho).
shutdown /s /t 15 /f
