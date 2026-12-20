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

# Erro que não passou pelo Falha (ex.: internet caiu num download): vai para a tela com o passo.
# Se o Falha já deixou a causa, não repete.
function Erro-Inesperado([string] $arquivo, [int] $passo, [string] $mensagem) {
    if (-not $arquivo) { return }
    if ((Test-Path -LiteralPath $arquivo) -and
        @([IO.File]::ReadAllLines($arquivo) | Where-Object { $_.StartsWith('erro|') }).Count -gt 0) { return }
    Escrever-Status $arquivo ("erro|Passo ${passo}: " + $mensagem.Trim().TrimEnd('.') + ". Confira a internet e rode o instalador de novo.")
}

# Pasta sem barra nem "\." no fim (D:\ continua D:\).
function Pasta-Normal([string] $pasta) {
    $p = [IO.Path]::GetFullPath($pasta).TrimEnd('\')
    if ($p.EndsWith(':')) { $p += '\' }
    return $p
}

# O modelo já aparece no 'ollama list'? (nome exato seguido de espaço)
function Tem-Modelo([string[]] $lista, [string] $modelo) {
    foreach ($l in $lista) { if ($l.StartsWith("$modelo ")) { return $true } }
    return $false
}

# Modelos a baixar: quem escolhe o grande (8b) leva também o médio (4b) de reserva,
# usado quando a placa de vídeo está cheia. Todos levam o da busca por significado na memória.
$ModeloBusca = 'qwen3-embedding:0.6b'
function Modelos-Para-Baixar([string] $modelo) {
    if ($modelo -eq 'qwen3:8b') { return @('qwen3:8b', 'qwen3:4b', $ModeloBusca) }
    return @($modelo, $ModeloBusca)
}

# Traz os dados (e as vozes e o reconhecimento já baixados) de uma instalação antiga pelo zip.
# Nunca sobrescreve o que já existe na pasta nova e não apaga nada da antiga.
function Copiar-Antiga([string] $antiga, [string] $nova) {
    $antiga = Pasta-Normal $antiga
    if (-not (Test-Path -LiteralPath (Join-Path $antiga 'morrigan\__init__.py'))) {
        throw "Essa pasta não parece ser da Morrigan: $antiga"
    }
    $copiados = @()
    foreach ($n in 'memoria.json', 'lembretes.json', 'historico.jsonl', 'conversa.json', 'corvo.json',
                   'painel.json', 'config.local.toml', 'voz_dono.json') {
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
            # Por um .part: uma cópia interrompida (Cancelar) não fica parecendo pronta.
            Copy-Item -LiteralPath $f.FullName "$para.part" -Force
            Move-Item -LiteralPath "$para.part" $para -Force
        }
        $copiados += $pasta
    }
    return $copiados
}

# Baixa só se o arquivo ainda não existe, por um .part: um download cancelado no meio não fica parecendo pronto.
function Baixar([string] $url, [string] $arquivo) {
    if (Test-Path -LiteralPath $arquivo) { return }
    Invoke-WebRequest -Uri $url -OutFile "$arquivo.part" -UseBasicParsing
    Move-Item -LiteralPath "$arquivo.part" $arquivo -Force
}

# Apaga os atalhos que ainda abrem a Morrigan da pasta antiga (não abrem duas).
function Limpar-AtalhosAntigos([string] $antiga, [string[]] $atalhos) {
    $base = (Pasta-Normal $antiga).TrimEnd('\')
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
