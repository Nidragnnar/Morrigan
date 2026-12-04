<#
Testa o instalador num Windows limpo (Windows Sandbox).

Precisa do Windows Sandbox ativado (uma vez, PowerShell como administrador, depois reiniciar):
    Enable-WindowsOptionalFeature -Online -FeatureName Containers-DisposableClientVM -All

O que faz: gera o pacote dos amigos, abre a Sandbox com ele (somente leitura) e uma pasta de
resultados, roda o instalador lá dentro e grava tudo em .cache\sandbox-resultados.
A Sandbox não tem placa de vídeo nem microfone: testa o pior caso de instalação.
Ao fechar a janela da Sandbox, tudo o que foi instalado lá dentro é apagado.

-SemWebView2: o instalador finge que falta o WebView2 e que o download falhou (deve só avisar).
-Anterior X.zip: teste de atualização. Instala o zip de uma versão anterior (o da Release), cria
    dados de um usuário (memória, lembrete, histórico, ajustes), descompacta o pacote novo por cima,
    roda o instalador de novo e confere que nada se perdeu (atualizacao.json).
-Exe: testa o instalador .exe (gera pelo gerar_exe.ps1): instalação nova em silêncio, por cima com a
    Morrigan aberta, desinstalar sem e com os dados. Com -Anterior, a primeira instalação traz os dados
    da pasta antiga do zip (a página "Já usava a Morrigan?").
#>
param([switch] $SemWebView2, [string] $Anterior = "", [switch] $Exe)
$ErrorActionPreference = 'Stop'
$Raiz = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
# A Sandbox cresce no C: (disco virtual e arquivo de paginação): exige folga antes de começar.
$livreC = (Get-PSDrive C).Free / 1GB
if ($livreC -lt 10) {
    Write-Host ("O C: tem só {0:N1} GB livres; o teste precisa de pelo menos 10 GB." -f $livreC) -ForegroundColor Red
    exit 1
}
$sandboxExe = "$env:WINDIR\System32\WindowsSandbox.exe"
if (-not (Test-Path $sandboxExe)) {
    Write-Host "O Windows Sandbox não está ativado. Veja o comando no topo deste arquivo." -ForegroundColor Red
    exit 1
}

# Pacote dos amigos + roteiros do teste numa pasta só (vai somente leitura para a Sandbox).
if ($Exe) { & powershell -NoProfile -ExecutionPolicy Bypass -File "$Raiz\ferramentas\gerar_exe.ps1" }
else { & powershell -NoProfile -ExecutionPolicy Bypass -File "$Raiz\ferramentas\empacotar.ps1" }
if ($LASTEXITCODE -ne 0) { Write-Host "Não consegui gerar o pacote." -ForegroundColor Red; exit 1 }
$versao = [regex]::Match((Get-Content "$Raiz\morrigan\__init__.py" -Raw), '__version__ = "([^"]+)"').Groups[1].Value
$entrada = Join-Path $Raiz '.cache\sandbox-entrada'
$saida = Join-Path $Raiz '.cache\sandbox-resultados'
# A instalação de teste vai para cá (no disco da Morrigan), não para o C: da Sandbox.
$trabalho = Join-Path $Raiz '.cache\sandbox-trabalho'
if (Test-Path $trabalho) {
    Write-Host "Já existe $trabalho de um teste anterior. Apague essa pasta e rode de novo." -ForegroundColor Yellow
    exit 1
}
New-Item -ItemType Directory -Force $entrada, $saida, $trabalho | Out-Null
Get-ChildItem $saida -File -ErrorAction SilentlyContinue | Remove-Item -Force  # resultados antigos
Copy-Item "$Raiz\dist\Morrigan.zip", "$PSScriptRoot\rodar_teste.ps1", "$PSScriptRoot\checagem.py" $entrada -Force
$marca = Join-Path $entrada 'sem-webview2.txt'
if ($SemWebView2) { Set-Content $marca 'sim' } else { Remove-Item $marca -ErrorAction SilentlyContinue }
$velho = Join-Path $entrada 'Morrigan-anterior.zip'
$setup = Join-Path $entrada 'Morrigan-Setup.exe'
Remove-Item $velho, $setup, (Join-Path $entrada 'versao-nova.txt'), (Join-Path $entrada 'atualizacao.py') -ErrorAction SilentlyContinue
if ($Anterior) { Copy-Item $Anterior $velho -Force }
if ($Exe) { Copy-Item "$Raiz\dist\Morrigan-Setup-$versao.exe" $setup -Force }
if ($Anterior -or $Exe) {
    Copy-Item "$PSScriptRoot\atualizacao.py" $entrada -Force
    Set-Content (Join-Path $entrada 'versao-nova.txt') $versao
}

$desk = 'C:\Users\WDAGUtilityAccount\Desktop'
$wsb = @"
<Configuration>
  <VGpu>Disable</VGpu>
  <Networking>Enable</Networking>
  <AudioInput>Disable</AudioInput>
  <MemoryInMB>4096</MemoryInMB>
  <MappedFolders>
    <MappedFolder><HostFolder>$entrada</HostFolder><SandboxFolder>$desk\pacote</SandboxFolder><ReadOnly>true</ReadOnly></MappedFolder>
    <MappedFolder><HostFolder>$saida</HostFolder><SandboxFolder>$desk\resultados</SandboxFolder><ReadOnly>false</ReadOnly></MappedFolder>
    <MappedFolder><HostFolder>$trabalho</HostFolder><SandboxFolder>$desk\trabalho</SandboxFolder><ReadOnly>false</ReadOnly></MappedFolder>
  </MappedFolders>
  <LogonCommand>
    <Command>powershell -NoProfile -ExecutionPolicy Bypass -File $desk\pacote\rodar_teste.ps1</Command>
  </LogonCommand>
</Configuration>
"@
$arqWsb = Join-Path $Raiz '.cache\teste-instalador.wsb'
Set-Content -Path $arqWsb -Value $wsb -Encoding UTF8
Start-Process $arqWsb
Write-Host "Sandbox aberta. Resultados em: $saida (o arquivo FIM.txt aparece quando terminar)."
