<#
Gera dist\Morrigan.zip para mandar aos amigos.
Leva só os arquivos do projeto: sem modelos, caches, lembretes, memória nem a sua cidade.
-Manter: deixa também a pasta dist\Morrigan (o gerar_exe.ps1 monta o .exe a partir dela).
#>
param([switch] $Manter)
$ErrorActionPreference = 'Stop'
$Raiz = Split-Path -Parent $PSScriptRoot
Set-Location $Raiz

$dist = Join-Path $Raiz 'dist'
$tmp = Join-Path $dist 'Morrigan'
if (Test-Path $tmp) { Remove-Item $tmp -Recurse -Force }
New-Item -ItemType Directory -Force $tmp | Out-Null

# Arquivos do git (inclui novos ainda não commitados), menos testes e roteiros de teste.
$arquivos = git ls-files --cached --others --exclude-standard | Where-Object {
    # O teste da própria voz vai junto (o amigo também pode rodar); os outros testes ficam de fora.
    $_ -notmatch '^(tests/|dist/)' -and ($_ -notmatch '^ferramentas/teste_' -or $_ -eq 'ferramentas/teste_minha_voz.py')
}
foreach ($a in $arquivos) {
    if (-not (Test-Path $a)) { continue }  # apagado e ainda não commitado
    $destino = Join-Path $tmp $a
    New-Item -ItemType Directory -Force (Split-Path $destino) | Out-Null
    Copy-Item $a $destino
}

# config.toml com a cidade em branco (a sua fica só no seu PC).
$cfg = [IO.File]::ReadAllText("$tmp\config.toml")
$cfg = $cfg -replace '(?m)^cidade = "[^"]*"', 'cidade = ""'
[IO.File]::WriteAllText("$tmp\config.toml", $cfg, (New-Object Text.UTF8Encoding $false))

$zip = Join-Path $dist 'Morrigan.zip'
if (Test-Path $zip) { Remove-Item $zip -Force }
Compress-Archive -Path $tmp -DestinationPath $zip
if (-not $Manter) { Remove-Item $tmp -Recurse -Force }
Write-Host ("Pacote: {0} ({1:N0} KB, {2} arquivos)" -f $zip, ((Get-Item $zip).Length / 1KB), $arquivos.Count)
