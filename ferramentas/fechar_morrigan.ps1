<#
Fecha a Morrigan aberta (e o corvo e o painel) antes de atualizar ou desinstalar.
-Pastas "a|b": só a Morrigan que roda pela .venv dessas pastas, com todos os processos filhos dela
(o Python de base, o corvo, o painel). Uma Morrigan de outra pasta continua aberta.
Sem -Pastas não fecha nada. Sai sempre com 0.
#>
param([string[]] $Pastas = @())
$ErrorActionPreference = 'Continue'
# Separadas por "|" (não existe em nome de pasta; o -File do PowerShell não passa listas).
$bases = @($Pastas | ForEach-Object { $_ -split '\|' } | Where-Object { $_.Trim('" ') } | ForEach-Object {
    ([IO.Path]::GetFullPath($_.Trim('"'))).TrimEnd('\') + '\.venv\' })
if (-not $bases) { exit 0 }

$todos = @(Get-CimInstance Win32_Process)
$raizes = @($todos | Where-Object {
    $exe = $_.ExecutablePath
    $_.CommandLine -match '-m\s+morrigan(\.\S+)?(\s|$)' -and $exe -and
        @($bases | Where-Object { $exe.StartsWith($_, [StringComparison]::OrdinalIgnoreCase) }).Count -gt 0
})
# Os filhos, netos... (o lançador da .venv abre o Python de base, que abre o corvo e o painel)
$alvos = @{}
$fila = New-Object Collections.Queue
foreach ($r in $raizes) { $fila.Enqueue([int]$r.ProcessId) }
while ($fila.Count -gt 0) {
    $id = $fila.Dequeue()
    if ($alvos.ContainsKey($id)) { continue }
    $alvos[$id] = $true
    foreach ($f in $todos | Where-Object { $_.ParentProcessId -eq $id }) { $fila.Enqueue([int]$f.ProcessId) }
}
foreach ($id in $alvos.Keys) { Stop-Process -Id $id -Force -ErrorAction SilentlyContinue }
# Espera até 5 s os processos sumirem (o Windows solta os arquivos da .venv).
for ($i = 0; $i -lt 50; $i++) {
    if (-not ($alvos.Keys | Where-Object { Get-Process -Id $_ -ErrorAction SilentlyContinue })) { break }
    Start-Sleep -Milliseconds 100
}
exit 0
