<#
Gera dist\Morrigan-Setup-<versão>.exe (e o dist\Morrigan.zip de sempre).
Precisa do Inno Setup 6 (gratuito): winget install JRSoftware.InnoSetup
#>
$ErrorActionPreference = 'Stop'
$Raiz = Split-Path -Parent $PSScriptRoot
Set-Location $Raiz

$iscc = @("$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe", "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe") |
    Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $iscc) { Write-Host "Falta o Inno Setup 6: winget install JRSoftware.InnoSetup" -ForegroundColor Red; exit 1 }

$versao = [regex]::Match((Get-Content "$Raiz\morrigan\__init__.py" -Raw), '__version__ = "([^"]+)"').Groups[1].Value
$dist = Join-Path $Raiz 'dist'
$pacote = Join-Path $dist 'Morrigan'
$icone = Join-Path $dist 'morrigan.ico'

# O mesmo pacote do zip (sem dados pessoais, cidade em branco), mantendo a pasta para o Inno.
& powershell -NoProfile -ExecutionPolicy Bypass -File "$PSScriptRoot\empacotar.ps1" -Manter
if ($LASTEXITCODE -ne 0) { exit 1 }
try {
    # Ícone do instalador: o mesmo corvo do ícone da bandeja.
    $env:MORRIGAN_ICONE = $icone
    & "$Raiz\.venv\Scripts\python.exe" -c "import os; from morrigan.bandeja import _imagem; _imagem((150, 80, 200)).save(os.environ['MORRIGAN_ICONE'], sizes=[(16,16),(32,32),(48,48),(64,64)])"
    if ($LASTEXITCODE -ne 0) { throw "Não consegui gerar o ícone." }
    & $iscc /Q "/DVersao=$versao" "/DPacote=$pacote" "/DIcone=$icone" "$PSScriptRoot\morrigan.iss"
    if ($LASTEXITCODE -ne 0) { throw "O Inno Setup não conseguiu gerar o .exe." }
} finally {
    Remove-Item $pacote -Recurse -Force -ErrorAction SilentlyContinue
    Remove-Item $icone -Force -ErrorAction SilentlyContinue
}
$exe = Join-Path $dist "Morrigan-Setup-$versao.exe"
Write-Host ("Instalador: {0} ({1:N1} MB)" -f $exe, ((Get-Item $exe).Length / 1MB))
