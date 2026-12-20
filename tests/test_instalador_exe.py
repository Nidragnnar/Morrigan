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


def _q(p: Path | str) -> str:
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


# ---------------------------------------------------------------- Task 2: instalar.ps1

def _instalar() -> str:
    return (FERR / "instalar.ps1").read_text(encoding="utf-8-sig")


def test_parametros_novos():
    s = _instalar()
    param = s.split("param(", 1)[1].split(")\n", 1)[0]
    for p in ("$Voz", "$Cidade", "$SemPerguntas", "$Status", "$Antiga"):
        assert p in param, p
    assert 'instalar_funcoes.ps1"' in s and s.count(". \"$PSScriptRoot\\instalar_funcoes.ps1\"") == 1


def test_read_host_so_em_perguntar():
    s = _instalar()
    assert s.count("Read-Host") == 1
    corpo = s.split("function Perguntar", 1)[1].split("\n}\n", 1)[0]
    assert "Read-Host" in corpo
    primeira = [ln for ln in corpo.splitlines()[1:] if ln.strip()][0]
    assert "$SemPerguntas -or $Automatico" in primeira and "throw" in primeira


def test_respostas_gravadas_antes_dos_downloads():
    s = _instalar()
    sync = s.index("& uv sync")
    passo6 = s.index("\nPasso 6 ")
    for trecho in ("Salvar-Pessoal 'voz' 'motor'", "Salvar-Pessoal 'cerebro' 'modelo'"):
        assert sync < s.index(trecho) < passo6, trecho
        assert s.count(trecho) == 1, trecho


def test_pula_perguntas_ja_respondidas():
    s = _instalar()
    assert "Ler-Pessoal $local 'voz' 'motor'" in s and "Ler-Pessoal $local 'cerebro' 'modelo'" in s
    passo9 = s.split("\nPasso 9 ", 1)[1]
    assert "$primeira" in passo9.split("Perguntar", 1)[0]


def test_pull_so_sem_modelo():
    s = _instalar()
    antes = s.split("& $ollama pull", 1)[0].rsplit("\n", 2)[-2:]
    assert any("if (-not (Tem-Modelo" in ln for ln in antes), antes


def test_status_em_passo_aviso_falha():
    s = _instalar()
    for f in ("function Passo", "function Aviso", "function Falha"):
        linha = s.split(f, 1)[1].split("\n", 1)[0]
        assert "Escrever-Status $Status" in linha, f
    assert "Escrever-Status $Status 'fim|ok'" in s


def test_antiga_antes_do_passo_1():
    s = _instalar()
    passo1 = s.index("\nPasso 1 ")
    for f in ("Copiar-Antiga $Antiga $Raiz", "Limpar-AtalhosAntigos $Antiga"):
        assert 0 < s.index(f) < passo1, f
    assert "if ($Antiga)" in s[:passo1]


# ---------------------------------------------------------------- Task 3: fechar a Morrigan

def _venv(pasta: Path) -> Path:
    """Uma .venv de verdade (sem rede: usa o Python deste teste)."""
    import sys
    subprocess.run(["uv", "venv", "-q", "--python", sys.executable, str(pasta / ".venv")], check=True,
                   capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW)
    return pasta / ".venv" / "Scripts" / "python.exe"


def _morrigan_falsa(py: Path, marca: str) -> subprocess.Popen:
    """Imita a Morrigan: "-m morrigan" que abre um filho "-m morrigan.corvo" (marca para achar os dois)."""
    filho = f"import time; time.sleep(60)  # {marca}"
    pai = (f"import subprocess, sys, time; subprocess.Popen([sys.executable, '-c', {filho!r}, '-m', 'morrigan.corvo']);"
           f" time.sleep(60)  # {marca}")
    return subprocess.Popen([str(py), "-c", pai, "-m", "morrigan"], creationflags=subprocess.CREATE_NO_WINDOW)


def _vivos(marca: str) -> int:
    r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command",
                        "(Get-CimInstance Win32_Process -Filter \"Name='python.exe' or Name='pythonw.exe'\" | "
                        f"Where-Object {{ $_.CommandLine -like '*{marca}*' }} | Measure-Object).Count"],
                       capture_output=True, encoding="utf-8", timeout=60, creationflags=subprocess.CREATE_NO_WINDOW)
    return int(r.stdout.strip() or 0)


def _fechar(*pastas: Path) -> subprocess.CompletedProcess:
    args = ["-Pastas", "|".join(str(p) for p in pastas)] if pastas else []
    return subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File",
                           str(FERR / "fechar_morrigan.ps1"), *args],
                          capture_output=True, encoding="utf-8", errors="replace", timeout=60,
                          creationflags=subprocess.CREATE_NO_WINDOW)


def _esperar(cond, segundos: float = 8) -> bool:
    import time
    fim = time.monotonic() + segundos
    while time.monotonic() < fim:
        if cond():
            return True
        time.sleep(0.2)
    return cond()


def test_fechar_so_a_da_pasta(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    pa, pb = _morrigan_falsa(_venv(a), "marcaFecharA"), _morrigan_falsa(_venv(b), "marcaFecharB")
    try:
        # pai e filho, cada um com o "lançador" da .venv e o Python de base: 4 processos por pasta
        assert _esperar(lambda: _vivos("marcaFecharA") >= 4 and _vivos("marcaFecharB") >= 4)
        r = _fechar(a)
        assert r.returncode == 0, r.stderr
        assert _esperar(lambda: _vivos("marcaFecharA") == 0)
        assert _vivos("marcaFecharB") >= 4 and pb.poll() is None
    finally:
        for p in (pa, pb):
            if p.poll() is None:
                p.kill()
        _fechar(a, b)


def test_fechar_sem_pastas_nao_fecha_nada(tmp_path):
    a = tmp_path / "a"
    pa = _morrigan_falsa(_venv(a), "marcaSemPastas")
    try:
        assert _esperar(lambda: _vivos("marcaSemPastas") >= 4)
        r = _fechar()
        assert r.returncode == 0, r.stderr
        import time
        time.sleep(1)
        assert _vivos("marcaSemPastas") >= 4
    finally:
        _fechar(a)
        if pa.poll() is None:
            pa.kill()


def _programa_vivo(marca: str) -> list[int]:
    r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command",
                        "Get-CimInstance Win32_Process -Filter \"Name='cmd.exe'\" | "
                        f"Where-Object {{ $_.CommandLine -like '*{marca}*' }} | ForEach-Object {{ $_.ProcessId }}"],
                       capture_output=True, encoding="utf-8", timeout=60, creationflags=subprocess.CREATE_NO_WINDOW)
    return [int(x) for x in r.stdout.split()]


def test_fechar_deixa_programas_abertos_pela_morrigan(tmp_path):
    """O navegador ou o Word que a Morrigan abriu por voz é filho dela: atualizar não pode fechá-lo."""
    a = tmp_path / "a"
    marca = "marcaProgramaAberto"
    prog = f"subprocess.Popen('cmd /c ping -n 60 127.0.0.1 > nul & rem {marca}', creationflags=0x08000000)"
    pai = f"import subprocess, time; {prog}; time.sleep(60)  # {marca}"
    pa = subprocess.Popen([str(_venv(a)), "-c", pai, "-m", "morrigan"], creationflags=subprocess.CREATE_NO_WINDOW)
    try:
        assert _esperar(lambda: _vivos(marca) >= 2 and len(_programa_vivo(marca)) == 1)
        r = _fechar(a)
        assert r.returncode == 0, r.stderr
        assert _esperar(lambda: _vivos(marca) == 0)
        assert len(_programa_vivo(marca)) == 1
    finally:
        if pa.poll() is None:
            pa.kill()
        _fechar(a)
        for pid in _programa_vivo(marca):
            subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True,
                           creationflags=subprocess.CREATE_NO_WINDOW)


def test_iss_fecha_so_as_pastas_certas():
    s = _iss()
    prep = s.split("function PrepareToInstall", 1)[1].split("\nend;", 1)[0]
    unins = s.split("procedure FecharETirarAtalhos", 1)[1].split("\nend;", 1)[0]
    assert "{app}" in prep and "PastaAntiga" in prep and "-Pastas" in s
    assert "{app}" in unins


# ---------------------------------------------------------------- Task 4: script do Inno e gerar_exe

DADOS = ("memoria.json", "lembretes.json", "historico.jsonl", "conversa.json", "corvo.json", "painel.json",
         "config.local.toml", ".log", "voz_dono.json")


def _iss() -> str:
    return (FERR / "morrigan.iss").read_text(encoding="utf-8-sig")


def _secao(s: str, nome: str) -> str:
    return s.split(f"\n[{nome}]\n", 1)[1].split("\n[", 1)[0]


def _iscc() -> Path | None:
    import os
    for p in (Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Inno Setup 6" / "ISCC.exe",
              Path(os.environ.get("ProgramFiles(x86)", "")) / "Inno Setup 6" / "ISCC.exe"):
        if p.exists():
            return p
    return None


def test_iss_basico():
    s = _iss()
    for t in ("AppId={{290D0699-93AF-4233-98D4-2A7004E32FC7}", "PrivilegesRequired=lowest",
              r"DefaultDirName={localappdata}\Morrigan", "BrazilianPortuguese.isl",
              "OutputBaseFilename=Morrigan-Setup-{#Versao}", "MinVersion=10.0.17763"):
        assert t in s, t


def test_iss_sem_dados():
    arquivos = _secao(_iss(), "Files")
    linhas = [ln for ln in arquivos.splitlines() if ln.strip() and not ln.startswith(";")]
    assert linhas and all(ln.startswith('Source: "{#Pacote}\\') for ln in linhas), linhas
    for d in DADOS:
        assert d not in arquivos, d


def test_iss_desinstala_sem_dados_por_padrao():
    s = _iss()
    assert "MB_DEFBUTTON2" in s and "APAGARDADOS" in s
    apagar = _secao(s, "UninstallDelete")
    for t in (r"{app}\.venv", r"{app}\vozes", r"{app}\.cache", r"{app}\morrigan.ico", r"{app}\morrigan""\"",
              r"{app}\ferramentas", r"{userprograms}\Morrigan.lnk"):
        assert t in apagar, t
    for d in DADOS:
        assert d not in apagar, d


def test_desinstalar_so_tira_atalhos_desta_pasta():
    s = _iss()
    apagar = _secao(s, "UninstallDelete")
    # área de trabalho e Inicializar podem ser de uma Morrigan do zip: só saem se apontam para {app}
    assert "{userdesktop}" not in apagar and "{userstartup}" not in apagar
    unins = s.split("procedure FecharETirarAtalhos", 1)[1].split("\nend;", 1)[0]
    assert "Limpar-AtalhosAntigos" in unins and "instalar_funcoes.ps1" in unins
    assert r"{userdesktop}\Morrigan.lnk" in unins and r"{userstartup}\Morrigan.lnk" in unins and "{app}" in unins


def test_desinstalar_tira_a_copia_do_espeak():
    # a cópia dos dados de voz (pasta com acento) fica em ProgramData\Morrigan\espeak
    assert r'Type: filesandordirs; Name: "{commonappdata}\Morrigan\espeak"' in _secao(_iss(), "UninstallDelete")


def test_atualizacao_apaga_so_as_pastas_do_programa():
    linhas = [ln for ln in _secao(_iss(), "InstallDelete").splitlines() if ln.strip() and not ln.startswith(";")]
    assert linhas == [r'Type: filesandordirs; Name: "{app}\morrigan"',
                      r'Type: filesandordirs; Name: "{app}\ferramentas"']


def test_iss_texto_dos_downloads():
    s = _iss()
    assert "isto pode levar até 40 minutos" in s
    assert "'há '" in s and "' min" in s


def test_empacotar_manter():
    s = (FERR / "empacotar.ps1").read_text(encoding="utf-8-sig")
    assert "[switch] $Manter" in s
    assert "if (-not $Manter) { Remove-Item $tmp -Recurse -Force }" in s


def test_gera_exe():
    import pytest
    if _iscc() is None:
        pytest.skip("Inno Setup 6 não instalado")
    import re
    versao = re.search(r'__version__ = "([^"]+)"', (RAIZ / "morrigan" / "__init__.py").read_text(encoding="utf-8"))[1]
    r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File",
                        str(FERR / "gerar_exe.ps1")], capture_output=True, encoding="utf-8", errors="replace",
                       cwd=RAIZ, timeout=600, creationflags=subprocess.CREATE_NO_WINDOW)
    assert r.returncode == 0, r.stdout[-2000:] + r.stderr[-2000:]
    exe = RAIZ / "dist" / f"Morrigan-Setup-{versao}.exe"
    assert exe.exists() and exe.stat().st_size > 1_000_000
    assert (RAIZ / "dist" / "Morrigan.zip").exists()
    assert not (RAIZ / "dist" / "Morrigan").exists()


# ---------------------------------------------------------------- Task 5: Sandbox testa o .exe

def test_sandbox_modo_exe():
    sb = FERR / "sandbox"
    fora = (sb / "testar_na_sandbox.ps1").read_text(encoding="utf-8-sig")
    assert "[switch] $Exe" in fora and "gerar_exe.ps1" in fora and "Morrigan-Setup.exe" in fora
    dentro = (sb / "rodar_teste.ps1").read_text(encoding="utf-8-sig")
    for marca in ("exe primeira", "exe por cima", "desinstalar sem dados", "desinstalar com dados"):
        assert f'"{marca}"' in dentro, marca
    assert "/APAGARDADOS=1" in dentro and "/DIR=" in dentro
    # o desinstalador se relança de uma cópia: espera o unins000.exe sumir, não o processo
    assert "Test-Path \"$morrigan\\unins000.exe\"" in dentro


# ---------------------------------------------------------------- correções da revisão final

def _travar(caminho: Path, segundos: float):
    """Abre o arquivo só para leitura, sem deixar escrever (como o Inno lendo o status), por um tempo."""
    import ctypes
    import threading
    k = ctypes.windll.kernel32
    k.CreateFileW.restype = ctypes.c_void_p
    # GENERIC_READ, FILE_SHARE_READ, OPEN_EXISTING
    h = k.CreateFileW(str(caminho), 0x80000000, 0x1, None, 3, 0, None)
    assert h not in (None, ctypes.c_void_p(-1).value)
    t = threading.Timer(segundos, lambda: k.CloseHandle(ctypes.c_void_p(h)))
    t.start()
    return t


def test_status_espera_o_leitor_soltar(tmp_path):
    import time
    arq = tmp_path / "status.txt"
    arq.write_bytes(b"\xef\xbb\xbf1|9|Conferindo o Windows\r\n")
    pronto, vai = tmp_path / "pronto", tmp_path / "vai"
    # O PowerShell carrega as funções, avisa e espera: a escrita cai com o arquivo travado pelo "leitor".
    funcoes = str(FERR / "instalar_funcoes.ps1").replace("'", "''")
    cmd = (f"$ErrorActionPreference = 'Stop'; . '{funcoes}'; Set-Content {_q(pronto)} 'x'; "
           f"while (-not (Test-Path {_q(vai)})) {{ Start-Sleep -Milliseconds 10 }}; "
           f"Escrever-Status {_q(arq)} '2|9|Conferindo o WebView2'")
    p = subprocess.Popen(["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-Command", cmd],
                         stdout=subprocess.PIPE, stderr=subprocess.PIPE, creationflags=subprocess.CREATE_NO_WINDOW)
    for _ in range(300):
        if pronto.exists():
            break
        time.sleep(0.05)
    t = _travar(arq, 0.25)
    vai.write_text("x", encoding="utf-8")
    _, erro = p.communicate(timeout=60)
    t.join()
    assert p.returncode == 0, erro.decode("utf-8", "replace")
    assert arq.read_text(encoding="utf-8-sig").splitlines() == ["1|9|Conferindo o Windows", "2|9|Conferindo o WebView2"]


def test_status_nunca_derruba_a_instalacao(tmp_path):
    arq = tmp_path / "status.txt"
    arq.write_bytes(b"\xef\xbb\xbf")
    t = _travar(arq, 3)
    r = _ps(f"$ErrorActionPreference = 'Stop'; Escrever-Status {_q(arq)} 'x|y'; 'seguiu'")
    t.join()
    assert r.returncode == 0, r.stderr
    assert r.stdout.strip() == "seguiu"


def test_visual_cpp_avisa_da_permissao_e_tem_limite():
    s = _instalar()
    bloco = s.split("if (-not (Tem-VCRedist)) {", 1)[1].split("\nOk \"Visual C++", 1)[0]
    antes = bloco.split("-Verb RunAs", 1)[0]
    assert 'Escrever-Status $Status "5|9|' in antes and "barra de tarefas" in antes
    assert "$p.WaitForExit()" not in bloco and "WaitForExit(" in bloco


def test_atalhos_quando_nunca_terminou_nesta_conta():
    s = _iss()
    # tarefas e atalhos por "o atalho do Menu Iniciar (criado só no sucesso) ainda não existe", não pelas respostas
    assert "function SemAtalhoNoMenu: Boolean" in s
    assert "(PageID = wpSelectTasks) then\n    Result := not SemAtalhoNoMenu" in s
    assert "CriarAtalhos(Novo)" in s and "Novo := SemAtalhoNoMenu" in s
    # quem tinha "Iniciar com o Windows" (ex.: na pasta antiga do zip) já vem com a caixa marcada
    assert "WizardSelectTasks('iniciar')" in s
    sb = (FERR / "sandbox" / "rodar_teste.ps1").read_text(encoding="utf-8-sig")
    assert sb.count("Test-Path $mesa") >= 2


# ---------------------------------------------------------------- acertos (2): erro com motivo, pasta antiga, barra final

def test_erro_inesperado_vai_para_o_status(tmp_path):
    arq = tmp_path / "status.txt"
    r = _ps(f"Erro-Inesperado {_q(arq)} 6 'Impossível conectar ao servidor remoto'")
    assert r.returncode == 0, r.stderr
    assert arq.read_text(encoding="utf-8-sig").splitlines() == [
        "erro|Passo 6: Impossível conectar ao servidor remoto. Confira a internet e rode o instalador de novo."]


def test_erro_inesperado_nao_repete_o_do_falha(tmp_path):
    arq = tmp_path / "status.txt"
    r = _ps(f"Escrever-Status {_q(arq)} 'erro|uv sync falhou.'; Erro-Inesperado {_q(arq)} 5 'uv sync falhou.'")
    assert r.returncode == 0, r.stderr
    assert arq.read_text(encoding="utf-8-sig").splitlines() == ["erro|uv sync falhou."]


def test_instalar_tem_trap_com_o_passo():
    s = _instalar()
    topo = s.split("\nPasso 1 ", 1)[0]
    assert "trap {" in topo and "Erro-Inesperado $Status $script:passo" in topo
    assert "$script:passo = $n" in s.split("function Passo", 1)[1].split("\n", 1)[0]


def test_pasta_antiga_com_barra_ou_ponto(tmp_path):
    antiga = _antiga(tmp_path)
    for i, jeito in enumerate((str(antiga) + "\\", str(antiga) + "\\.")):
        nova = tmp_path / f"nova{i}"
        nova.mkdir()
        r = _ps(f"Copiar-Antiga {_q(jeito)} {_q(nova)}")  # texto: o Path tiraria o "\." do fim
        assert r.returncode == 0, r.stderr
        assert (nova / "vozes" / "a.onnx").exists() and (nova / ".cache" / "whisper" / "m.bin").exists()
    lnk = tmp_path / "um.lnk"
    r = _ps("$sh = New-Object -ComObject WScript.Shell; "
            f"$l = $sh.CreateShortcut({_q(lnk)}); $l.TargetPath = {_q(antiga / 'x.exe')}; $l.Save(); "
            f"Limpar-AtalhosAntigos {_q(str(antiga) + chr(92) + '.')} @({_q(lnk)})")
    assert r.returncode == 0, r.stderr
    assert not lnk.exists()


def test_iss_pasta_em_branco_e_barra_final():
    s = _iss()
    nxt = s.split("function NextButtonClick", 1)[1].split("\nend;", 1)[0]
    assert "Trim(PaginaAntiga.Values[0]) = ''" in nxt
    assert "function SemBarraFinal" in s and "SemBarraFinal(SemAspas(Cidade))" in s
    assert "ParaLinha(Antiga)" in s and "function ParaLinha" in s
    assert "% no nome" in s  # o caso que fica de fora está anotado


# ---------------------------------------------------------------- acertos (7, 9): cancelar e Sandbox

def test_instalar_grava_o_pid_no_comeco():
    s = _instalar()
    assert 'Escrever-Status $Status "pid|$PID"' in s.split("\nPasso 1 ", 1)[0]


def test_iss_botao_cancelar():
    s = _iss()
    assert "TNewButton.Create" in s and "'Cancelar'" in s
    assert "Cancelar a instalação?" in s and "MB_DEFBUTTON2" in s.split("procedure Cancelar", 1)[1]
    assert "taskkill.exe" in s and "' /T /F'" in s
    assert "Campo = 'pid'" in s and "{param:CANCELARTESTE|0}" in s
    assert "A instalação foi cancelada" in s


def test_sandbox_cancela_e_usa_cidade_e_pasta_dificeis():
    sb = (FERR / "sandbox" / "rodar_teste.ps1").read_text(encoding="utf-8-sig")
    assert '"exe cancelado"' in sb and "/CANCELARTESTE=" in sb and '"cidade dificil"' in sb
    assert "Pasta Ação" in sb and "São José d''Ávila (SP) & 1^!" in sb


# ---------------------------------------------------------------- correções da revisão dos acertos

def test_baixar_usa_arquivo_part(tmp_path):
    """Download cancelado no meio fica como .part e é baixado de novo; o arquivo final só aparece inteiro."""
    origem = tmp_path / "origem.bin"
    origem.write_bytes(b"x" * 1000)
    destino = tmp_path / "vozes" / "voz.onnx"
    destino.parent.mkdir()
    (tmp_path / "vozes" / "voz.onnx.part").write_bytes(b"meio")  # sobra de um cancelamento
    r = _ps(f"$ErrorActionPreference = 'Stop'; Baixar {_q(origem.as_uri())} {_q(destino)}")
    assert r.returncode == 0, r.stderr
    assert destino.read_bytes() == b"x" * 1000
    assert not (tmp_path / "vozes" / "voz.onnx.part").exists()
    # falhou: não deixa arquivo final
    falho = tmp_path / "vozes" / "outra.onnx"
    r = _ps(f"$ErrorActionPreference = 'Stop'; Baixar {_q((tmp_path / 'nao.bin').as_uri())} {_q(falho)}")
    assert r.returncode != 0 and not falho.exists()
    # já existe: não baixa de novo
    r = _ps(f"$ErrorActionPreference = 'Stop'; Baixar {_q((tmp_path / 'nao.bin').as_uri())} {_q(destino)}")
    assert r.returncode == 0, r.stderr


def test_vozes_baixam_pelo_baixar():
    s = _instalar()
    voz = s.split("\nPasso 6 ", 1)[1].split("\nPasso 7 ", 1)[0]
    assert "Invoke-WebRequest" not in voz and voz.count("Baixar ") == 3


def test_copiar_antiga_copia_por_part(tmp_path):
    antiga = _antiga(tmp_path)
    nova = tmp_path / "nova"
    (nova / "vozes").mkdir(parents=True)
    (nova / "vozes" / "a.onnx.part").write_text("meio", encoding="utf-8")  # cópia interrompida antes
    r = _ps(f"Copiar-Antiga {_q(antiga)} {_q(nova)}")
    assert r.returncode == 0, r.stderr
    assert (nova / "vozes" / "a.onnx").read_text(encoding="utf-8") == "voz"
    assert not list(nova.rglob("*.part"))
    corpo = (FERR / "instalar_funcoes.ps1").read_text(encoding="utf-8-sig").split("function Copiar-Antiga", 1)[1]
    corpo = corpo.split("\n}\n", 1)[0]
    assert ".part" in corpo and "Move-Item" in corpo


def test_iss_cancelar_confere_se_ja_terminou():
    s = _iss()
    cancelar = s.split("procedure Cancelar", 1)[1].split("\nend;", 1)[0]
    # depois do Sim, relê o status: se já terminou (fim| ou erro|) não mata nada
    assert "if Terminou then exit;" in cancelar
    terminou = s.split("function Terminou", 1)[1].split("\nend;", 1)[0]
    assert "AtualizarStatus" in terminou and "Fim or (ErroTexto <> '')" in terminou
    assert "Campo = 'fim'" in s
    # só mata se o PID ainda é um PowerShell (o número pode ter sido reaproveitado)
    assert "IMAGENAME eq powershell.exe" in cancelar
    rodar = s.split("procedure RodarInstalador", 1)[1].split("\nend;", 1)[0]
    assert "Sucesso := Rodou and (Codigo = 0);" in rodar


def test_desinstalar_mexe_em_atalhos_so_depois_de_confirmar():
    s = _iss()
    # o InitializeUninstall roda antes do "Tem certeza?": quem responde Não não pode perder nada
    assert "function InitializeUninstall" not in s
    passo = s.split("procedure CurUninstallStepChanged", 1)[1].split("\nend;\n", 1)[0]
    antes = passo.split("usUninstall", 1)[1].split("usPostUninstall", 1)[0]
    assert "FecharETirarAtalhos;" in antes
    corpo = s.split("procedure FecharETirarAtalhos", 1)[1].split("\nend;", 1)[0]
    assert "FecharMorrigan" in corpo and "Limpar-AtalhosAntigos" in corpo


def test_sandbox_confere_que_cancelou_de_verdade():
    sb = (FERR / "sandbox" / "rodar_teste.ps1").read_text(encoding="utf-8-sig")
    trecho = sb.split("/CANCELARTESTE=", 1)[1].split('"exe cancelado"', 1)[0]
    assert "'foi cancelada'" in trecho and "Cancelado no passo" in trecho
    assert "Cancelado no passo" in _iss().split("procedure Cancelar", 1)[1].split("\nend;", 1)[0]
    # a cidade vai também na tentativa cancelada (ela pode passar do passo 5 antes de cancelar)
    linha = [ln for ln in sb.splitlines() if "/CANCELARTESTE=" in ln][0]
    assert "/CIDADE=" in linha


# ---------------------------------------------------------------- Cérebro médio (reserva)

def test_modelos_para_baixar():
    r = _ps("(Modelos-Para-Baixar 'qwen3:8b') -join ','; (Modelos-Para-Baixar 'qwen3:4b') -join ','; "
            "(Modelos-Para-Baixar 'qwen3:1.7b') -join ','")
    assert r.returncode == 0, r.stderr
    # 0.5.0: todos levam também o modelo da busca por significado na memória (~640 MB)
    assert r.stdout.split() == ["qwen3:8b,qwen3:4b,qwen3-embedding:0.6b", "qwen3:4b,qwen3-embedding:0.6b",
                                "qwen3:1.7b,qwen3-embedding:0.6b"]


def test_passo_7_baixa_a_reserva_sem_falhar():
    texto = (FERR / "instalar.ps1").read_text(encoding="utf-8-sig")
    passo = texto[texto.index("# ---------------------------------------------------------------- 7."):
                  texto.index("# ---------------------------------------------------------------- 8.")]
    assert "Modelos-Para-Baixar $Modelo" in passo
    assert passo.count("Falha ") == 1          # só o cérebro principal derruba a instalação
    assert "Aviso" in passo or "Write-Host" in passo


def test_passo_7_avisa_a_busca_por_significado():
    texto = (FERR / "instalar.ps1").read_text(encoding="utf-8-sig")
    passo = texto[texto.index("# ---------------------------------------------------------------- 7."):
                  texto.index("# ---------------------------------------------------------------- 8.")]
    assert "busca por significado" in passo      # diz o que está baixando
    # sem ele a memória busca só por palavras: avisa, não chama de "cérebro de reserva"
    assert "A Morrigan funciona sem ele" in passo and "qwen3-embedding" in passo


def test_opcao_8gb_fala_da_reserva():
    for arq in ("instalar.ps1", "morrigan.iss"):
        assert "5 GB + 2,5 GB de reserva" in (FERR / arq).read_text(encoding="utf-8-sig"), arq


# ---------------------------------------------------------------- Sobras do Cancelar

def _trecho(s: str, inicio: str) -> str:
    """Do início do procedimento até o próximo 'end;' de coluna zero."""
    i = s.index(inicio)
    return s[i:s.index("\nend;", i)]


def test_cancelar_antes_do_pid_fica_pendente():
    s = _iss()
    cancelar = _trecho(s, "procedure Cancelar(")
    assert "CancelarPendente := True" in cancelar  # sem o número do PowerShell ainda: guarda o pedido
    ler = _trecho(s, "procedure LerStatus(")
    assert "CancelarPendente and (PidPs <> 0)" in ler


def test_cancelar_do_inno_some_enquanto_roda():
    rodar = _trecho(_iss(), "procedure RodarInstalador;")
    antes, depois = rodar.split("Rodou := Exec(", 1)
    assert "WizardForm.CancelButton.Visible := False" in antes
    assert "WizardForm.CancelButton.Visible := True" in depois


def test_texto_do_cancelamento_nao_repete():
    rodar = _trecho(_iss(), "procedure RodarInstalador;")
    linha = rodar.split("if (Cancelado or CancelarPendente) and not Sucesso then", 1)[1].split(";", 1)[0]
    assert "Rode o instalador" not in linha  # a página final já diz isso


def test_cancelar_pendente_tambem_conta_como_cancelado():
    rodar = _trecho(_iss(), "procedure RodarInstalador;")
    assert "if (Cancelado or CancelarPendente) and not Sucesso then" in rodar
    assert "not WizardSilent and not (Cancelado or CancelarPendente)" in rodar


# ---------------------------------------------------------------- Voz do dono

def test_voz_do_dono_e_dado_pessoal():
    assert "ApagarPadrao('voz_dono.json*');" in _iss()  # "apagar também os dados" leva as vozes
    assert "'voz_dono.json'" in (FERR / "instalar_funcoes.ps1").read_text(encoding="utf-8-sig")  # vem da antiga
    raiz = FERR.parent
    assert "voz_dono.json*" in (raiz / ".gitignore").read_text(encoding="utf-8").splitlines()


def test_instalador_baixa_o_modelo_da_voz_sem_falhar():
    texto = (FERR / "instalar.ps1").read_text(encoding="utf-8-sig")
    passo = texto[texto.index("# ---------------------------------------------------------------- 8."):
                  texto.index("# ---------------------------------------------------------------- 9.")]
    assert "baixar_modelo" in passo and "voz do dono" in passo.lower()
    assert passo.count("Falha ") == 1  # só o reconhecimento derruba a instalação
    assert "Aviso" in passo
