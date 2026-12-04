<#
Fecha a Morrigan aberta (e o corvo e o painel) antes de atualizar ou desinstalar.
Só pega python/pythonw rodando "-m morrigan" ou "-m morrigan.algo". Sai com 0 mesmo sem achar nada.
-Modulo: outro nome de módulo (os testes usam um falso, para nunca fechar a Morrigan de verdade).
#>
param([string] $Modulo = 'morrigan')
$ErrorActionPreference = 'Continue'
$padrao = '-m\s+' + [regex]::Escape($Modulo) + '(\.\S+)?(\s|$)'
$alvos = @(Get-CimInstance Win32_Process -Filter "Name='python.exe' or Name='pythonw.exe'" |
    Where-Object { $_.CommandLine -and $_.CommandLine -match $padrao })
foreach ($p in $alvos) { Stop-Process -Id $p.ProcessId -Force -ErrorAction SilentlyContinue }
# Espera até 5 s os processos sumirem (o Windows solta os arquivos da .venv).
for ($i = 0; $i -lt 50; $i++) {
    if (-not ($alvos | Where-Object { Get-Process -Id $_.ProcessId -ErrorAction SilentlyContinue })) { break }
    Start-Sleep -Milliseconds 100
}
exit 0
