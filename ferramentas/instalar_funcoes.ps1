<#
Funções do instalar.ps1 que não instalam nada (testadas em tests/test_instalador_exe.py).
#>

# Valor de 'chave' na [secao] de um TOML simples (sem aspas); "" se não houver.
function Ler-Pessoal([string] $arquivo, [string] $secao, [string] $chave) {
    if (-not $arquivo -or -not (Test-Path -LiteralPath $arquivo)) { return "" }
    $atual = ""
    foreach ($linha in [IO.File]::ReadAllLines($arquivo, [Text.Encoding]::UTF8)) {
        if ($linha -match '^\s*\[(.+?)\]\s*$') { $atual = $Matches[1].Trim(); continue }
        if ($atual -eq $secao -and $linha -match ('^\s*' + [regex]::Escape($chave) + '\s*=\s*"?(.*?)"?\s*$')) {
            return $Matches[1]
        }
    }
    return ""
}

# Uma linha a mais no arquivo de status que o instalador .exe lê (UTF-8 com BOM).
# O .exe lê o arquivo a cada meio segundo: se estiver lendo, tenta de novo. Nunca derruba a instalação.
function Escrever-Status([string] $arquivo, [string] $linha) {
    if (-not $arquivo) { return }
    $utf8 = New-Object Text.UTF8Encoding $true
    for ($i = 0; $i -lt 20; $i++) {
        try {
            if (-not (Test-Path -LiteralPath $arquivo)) { [IO.File]::WriteAllText($arquivo, "", $utf8) }
            [IO.File]::AppendAllText($arquivo, "$linha`r`n", $utf8)
            return
        } catch { Start-Sleep -Milliseconds 50 }
    }
}

# O modelo já aparece no 'ollama list'? (nome exato seguido de espaço)
function Tem-Modelo([string[]] $lista, [string] $modelo) {
    foreach ($l in $lista) { if ($l.StartsWith("$modelo ")) { return $true } }
    return $false
}

# Traz os dados (e as vozes e o reconhecimento já baixados) de uma instalação antiga pelo zip.
# Nunca sobrescreve o que já existe na pasta nova e não apaga nada da antiga.
function Copiar-Antiga([string] $antiga, [string] $nova) {
    if (-not (Test-Path -LiteralPath (Join-Path $antiga 'morrigan\__init__.py'))) {
        throw "Essa pasta não parece ser da Morrigan: $antiga"
    }
    $copiados = @()
    foreach ($n in 'memoria.json', 'lembretes.json', 'historico.jsonl', 'conversa.json', 'corvo.json',
                   'painel.json', 'config.local.toml') {
        $de = Join-Path $antiga $n
        $para = Join-Path $nova $n
        if ((Test-Path -LiteralPath $de) -and -not (Test-Path -LiteralPath $para)) {
            Copy-Item -LiteralPath $de $para
            $copiados += $n
        }
    }
    foreach ($pasta in 'vozes', '.cache\whisper') {
        $de = Join-Path $antiga $pasta
        if (-not (Test-Path -LiteralPath $de)) { continue }
        foreach ($f in Get-ChildItem -LiteralPath $de -Recurse -File -Force) {
            $para = Join-Path $nova ($pasta + $f.FullName.Substring($de.Length))
            if (Test-Path -LiteralPath $para) { continue }
            New-Item -ItemType Directory -Force (Split-Path $para) | Out-Null
            Copy-Item -LiteralPath $f.FullName $para
        }
        $copiados += $pasta
    }
    return $copiados
}

# Apaga os atalhos que ainda abrem a Morrigan da pasta antiga (não abrem duas).
function Limpar-AtalhosAntigos([string] $antiga, [string[]] $atalhos) {
    $base = $antiga.TrimEnd('\')
    $sh = New-Object -ComObject WScript.Shell
    foreach ($a in $atalhos) {
        if (-not (Test-Path -LiteralPath $a)) { continue }
        $lnk = $sh.CreateShortcut($a)
        foreach ($c in $lnk.TargetPath, $lnk.WorkingDirectory) {
            if ($c -and ($c -eq $base -or $c.StartsWith("$base\", [StringComparison]::OrdinalIgnoreCase))) {
                Remove-Item -LiteralPath $a -Force
                break
            }
        }
    }
}
