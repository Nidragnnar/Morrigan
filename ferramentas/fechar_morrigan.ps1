<#
Fecha a Morrigan aberta (e o corvo e o painel) antes de atualizar ou desinstalar.
-Pastas "a|b": só a Morrigan que roda pela .venv dessas pastas, com os processos Python filhos dela
(o Python de base, o corvo, o painel). Uma Morrigan de outra pasta e os programas que ela abriu continuam abertos.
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
# Os filhos, netos... (o lançador da .venv abre o Python de base, que abre o corvo e o painel).
# Só os Python: o navegador, o Word ou o Spotify que a Morrigan abriu por voz também são filhos dela
# e continuam abertos. O filho tem de ser mais novo que o pai (um número de processo pode ser reaproveitado).
$alvos = @{}
$fila = New-Object Collections.Queue
foreach ($r in $raizes) { $fila.Enqueue($r) }
while ($fila.Count -gt 0) {
    $p = $fila.Dequeue()
    $id = [int]$p.ProcessId
    if ($alvos.ContainsKey($id)) { continue }
    $alvos[$id] = $true
    foreach ($f in $todos | Where-Object { $_.ParentProcessId -eq $id -and $_.Name -match '^pythonw?\.exe$' -and
                                           $_.CreationDate -ge $p.CreationDate }) { $fila.Enqueue($f) }
}
foreach ($id in $alvos.Keys) { Stop-Process -Id $id -Force -ErrorAction SilentlyContinue }
# Espera até 5 s os processos sumirem (o Windows solta os arquivos da .venv).
for ($i = 0; $i -lt 50; $i++) {
    if (-not ($alvos.Keys | Where-Object { Get-Process -Id $_ -ErrorAction SilentlyContinue })) { break }
    Start-Sleep -Milliseconds 100
}
exit 0
