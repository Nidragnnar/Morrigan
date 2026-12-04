"""Instalador .exe: funções do instalar.ps1, o próprio instalar.ps1, o fechar e o script do Inno.

As funções rodam de verdade num PowerShell sem janela; o resto é conferido no texto dos scripts."""

from __future__ import annotations

import subprocess
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
FERR = RAIZ / "ferramentas"


def _ps(script: str, cwd: Path | None = None) -> subprocess.CompletedProcess:
    """Roda um trecho de PowerShell com as funções do instalador carregadas (sem janela)."""
    funcoes = str(FERR / "instalar_funcoes.ps1").replace("'", "''")
    cmd = f"[Console]::OutputEncoding = [Text.Encoding]::UTF8; . '{funcoes}'; {script}"
    return subprocess.run(
        ["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-Command", cmd],
        capture_output=True, encoding="utf-8", errors="replace", cwd=cwd or RAIZ, timeout=60,
        creationflags=subprocess.CREATE_NO_WINDOW)


def _q(p: Path) -> str:
    return "'" + str(p).replace("'", "''") + "'"


# ---------------------------------------------------------------- Task 1: funções

def test_ler_pessoal(tmp_path):
    arq = tmp_path / "config.local.toml"
    arq.write_text('[voz]\nmotor = "kokoro"\n\n[cerebro]\nmodelo = "qwen3:4b"\n[clima]\ncidade = "São José"\n',
                   encoding="utf-8")
    r = _ps(f"Ler-Pessoal {_q(arq)} 'voz' 'motor'; Ler-Pessoal {_q(arq)} 'cerebro' 'modelo'; "
            f"Ler-Pessoal {_q(arq)} 'clima' 'cidade'; '[' + (Ler-Pessoal {_q(arq)} 'voz' 'velocidade') + ']'; "
            f"'[' + (Ler-Pessoal {_q(arq)} 'cerebro' 'motor') + ']'; "
            f"'[' + (Ler-Pessoal {_q(tmp_path / 'nao.toml')} 'voz' 'motor') + ']'")
    assert r.returncode == 0, r.stderr
    assert r.stdout.splitlines() == ["kokoro", "qwen3:4b", "São José", "[]", "[]", "[]"]


def test_status_acrescenta_linhas_com_bom(tmp_path):
    arq = tmp_path / "status.txt"
    r = _ps(f"Escrever-Status {_q(arq)} '5|9|Instalando a Morrigan'; "
            f"Escrever-Status {_q(arq)} '6|9|Baixando as vozes (175 MB)'; Escrever-Status '' 'nada'")
    assert r.returncode == 0, r.stderr
    dados = arq.read_bytes()
    assert dados.startswith(b"\xef\xbb\xbf")
    assert dados.decode("utf-8-sig").splitlines() == ["5|9|Instalando a Morrigan", "6|9|Baixando as vozes (175 MB)"]


def test_tem_modelo():
    lista = "@('NAME          ID     SIZE    MODIFIED', 'qwen3:1.7b    abc    1.4 GB  2 days ago')"
    r = _ps(f"$l = {lista}; Tem-Modelo $l 'qwen3:1.7b'; Tem-Modelo $l 'qwen3:1'; Tem-Modelo $l 'qwen3:8b'")
    assert r.returncode == 0, r.stderr
    assert r.stdout.split() == ["True", "False", "False"]


def _antiga(base: Path) -> Path:
    a = base / "antiga"
    (a / "morrigan").mkdir(parents=True)
    (a / "morrigan" / "__init__.py").write_text("", encoding="utf-8")
    (a / "memoria.json").write_text("velha", encoding="utf-8")
    (a / "config.local.toml").write_text('[voz]\nmotor = "piper"\n', encoding="utf-8")
    (a / "vozes").mkdir()
    (a / "vozes" / "a.onnx").write_text("voz", encoding="utf-8")
    (a / ".cache" / "whisper").mkdir(parents=True)
    (a / ".cache" / "whisper" / "m.bin").write_text("modelo", encoding="utf-8")
    return a


def test_copiar_antiga_nao_sobrescreve(tmp_path):
    antiga = _antiga(tmp_path)
    nova = tmp_path / "nova"
    nova.mkdir()
    (nova / "memoria.json").write_text("nova", encoding="utf-8")
    r = _ps(f"Copiar-Antiga {_q(antiga)} {_q(nova)}")
    assert r.returncode == 0, r.stderr
    assert (nova / "memoria.json").read_text(encoding="utf-8") == "nova"
    assert (nova / "config.local.toml").read_text(encoding="utf-8") == '[voz]\nmotor = "piper"\n'
    assert (nova / "vozes" / "a.onnx").read_text(encoding="utf-8") == "voz"
    assert (nova / ".cache" / "whisper" / "m.bin").read_text(encoding="utf-8") == "modelo"
    assert "config.local.toml" in r.stdout and "memoria.json" not in r.stdout
    # a antiga fica como estava
    assert (antiga / "memoria.json").read_text(encoding="utf-8") == "velha"
    assert (antiga / "vozes" / "a.onnx").exists()


def test_copiar_antiga_recusa_pasta_estranha(tmp_path):
    estranha = tmp_path / "estranha"
    estranha.mkdir()
    (estranha / "memoria.json").write_text("x", encoding="utf-8")
    nova = tmp_path / "nova"
    nova.mkdir()
    r = _ps(f"$ErrorActionPreference = 'Stop'; Copiar-Antiga {_q(estranha)} {_q(nova)}")
    assert r.returncode != 0
    assert "não parece ser da Morrigan" in r.stderr + r.stdout
    assert list(nova.iterdir()) == []


def test_limpar_atalhos_antigos(tmp_path):
    antiga = tmp_path / "Antiga"
    outra = tmp_path / "Outra"
    antiga.mkdir()
    outra.mkdir()
    a1, a2 = tmp_path / "um.lnk", tmp_path / "dois.lnk"
    criar = ("$sh = New-Object -ComObject WScript.Shell; "
             f"$l = $sh.CreateShortcut({_q(a1)}); $l.TargetPath = {_q(antiga / 'x.exe')}; "
             f"$l.WorkingDirectory = {_q(antiga)}; $l.Save(); "
             f"$l = $sh.CreateShortcut({_q(a2)}); $l.TargetPath = {_q(outra / 'x.exe')}; "
             f"$l.WorkingDirectory = {_q(outra)}; $l.Save(); ")
    r = _ps(criar + f"Limpar-AtalhosAntigos {_q(antiga)} @({_q(a1)}, {_q(a2)}, {_q(tmp_path / 'nao.lnk')})")
    assert r.returncode == 0, r.stderr
    assert not a1.exists() and a2.exists()
