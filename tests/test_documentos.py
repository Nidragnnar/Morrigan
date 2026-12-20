"""E6: os documentos que vão para os amigos conferidos por teste."""

from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent


def test_versao_051():
    from morrigan import DATA_VERSAO, __version__
    assert __version__ == "0.5.1" and DATA_VERSAO == "2026-12-20"
    leia = (RAIZ / "README.md").read_text(encoding="utf-8")
    assert "Versão atual: **0.5.1**" in leia and "## Novidades da 0.5.1" in leia
    for v in ("0.5.0", "0.4.8", "0.4.7", "0.4.6", "0.4.5", "0.4.4", "0.4.3", "0.4.2", "0.4.1", "0.4.0"):  # as anteriores continuam
        assert f"## Novidades da {v}" in leia, v
    texto = (RAIZ / "LEIA-ME.txt").read_text(encoding="utf-8")
    assert "MORRIGAN 0.5.1" in texto and "NOVO NA 0.5.1" in texto and "NOVO NA 0.5.0" in texto
    import tomllib
    assert tomllib.loads((RAIZ / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"] == "0.5.1"


# Frases do GUIA que só viram comando com contexto (e por quê).
CONTEXTO = {
    "modo trabalho",  # rotina de exemplo: só existe se você criar no config.local.toml
}
# Continuações do E1: só valem depois de outro pedido (frase do guia -> o pedido de antes).
CONTINUACAO = {
    "fecha ele": "abre o Spotify", "abre ele de novo": "fecha o Chrome", "faz de novo": "aumenta o volume",
    "agora faz o contrário": "aumenta o volume", "mais um pouco": "aumenta o volume",
    "e amanhã": "vai chover hoje?", "e o euro": "quanto está o dólar?", "quanto custa isso": "pesquisa iPhone 15",
    "coloca Legião Urbana": "abre o Spotify",
}


def _frases_do_guia() -> list[str]:
    import re
    guia = (RAIZ / "GUIA.md").read_text(encoding="utf-8")
    tabela = guia.split("## O que ela entende", 1)[1].split("\n\n", 2)[1]
    frases = []
    for linha in tabela.splitlines():
        if not linha.startswith("|") or linha.startswith("|---"):
            continue
        for f in re.findall(r'"([^"]+)"', linha.split("|")[2]):
            f = f.replace("...", "").strip().rstrip("?.!,").strip()
            if f:
                frases.append(f)
    return frases


def test_frases_do_guia():
    from morrigan.roteador import interpretar
    frases = _frases_do_guia()
    assert len(frases) > 80
    falhas = [f for f in frases if f not in CONTEXTO and f not in CONTINUACAO and interpretar(f) is None]
    assert falhas == []
    assert CONTEXTO <= set(frases)  # exceção velha não fica esquecida aqui
    assert set(CONTINUACAO) <= set(frases)


def test_continuacoes_do_guia_funcionam_depois_do_pedido_de_antes():
    from morrigan.comandos import Comando
    from morrigan.contexto import Recente, resolver
    from morrigan.roteador import interpretar
    for frase, antes in CONTINUACAO.items():
        r = Recente()
        r.anotar(interpretar(antes))
        assert isinstance(resolver(frase, r, lambda p: "não"), Comando), frase


def test_instalador_cuida_do_webview2():
    import re
    s = (RAIZ / "ferramentas" / "instalar.ps1").read_text(encoding="utf-8-sig")
    for trecho in ("F3017226-FE2A-4295-8BDF-00C3A9A7E4C5", "LinkId=2124703", "/silent /install", "SemWebView2"):
        assert trecho in s, trecho
    assert [int(n) for n in re.findall(r"^Passo (\d+) ", s, re.M)] == list(range(1, 10))
    assert "[$n/9]" in s
    # o passo do WebView2 nunca derruba a instalação
    bloco = s.split("Conferindo o WebView2", 1)[1].split("\nPasso ", 1)[0]
    assert "Falha " not in bloco and "Aviso " in bloco


def _cidade_local() -> str:
    """A sua cidade de verdade fica só no config.local.toml (fora do git): ela nunca vai para os documentos."""
    import tomllib
    try:
        return tomllib.loads((RAIZ / "config.local.toml").read_text(encoding="utf-8"))["clima"]["cidade"].strip()
    except (OSError, KeyError, ValueError, AttributeError):
        return ""


def test_textos_proibidos():
    proibidos = ["próxima versão", "proxima versao"] + ([_cidade_local().lower()] if _cidade_local() else [])
    for nome in ("README.md", "GUIA.md", "LEIA-ME.txt", "config.toml"):
        texto = (RAIZ / nome).read_text(encoding="utf-8")
        assert "TODO" not in texto, nome  # maiúsculo: "todo dia" é português
        for proibido in proibidos:
            assert proibido not in texto.lower(), (nome, "texto proibido")  # sem repetir a cidade no erro


def test_licenca_gpl3():
    import tomllib
    texto = (RAIZ / "LICENSE").read_text(encoding="utf-8")
    assert "GNU GENERAL PUBLIC LICENSE" in texto and "Version 3, 29 June 2007" in texto
    proj = tomllib.loads((RAIZ / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    assert proj["license"] == "GPL-3.0-or-later"
    leia = (RAIZ / "README.md").read_text(encoding="utf-8")
    assert "Ainda não definida" not in leia and "GPL-3.0" in leia.split("## Licença", 1)[1]


def test_versao_do_pyproject_igual_a_do_programa():
    import tomllib
    from morrigan import __version__
    proj = tomllib.loads((RAIZ / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    assert proj["version"] == __version__


def test_documentos_falam_do_exe():
    leia = (RAIZ / "LEIA-ME.txt").read_text(encoding="utf-8")
    readme = (RAIZ / "README.md").read_text(encoding="utf-8")
    guia = (RAIZ / "GUIA.md").read_text(encoding="utf-8")
    for texto, nome in ((readme, "README"), (leia, "LEIA-ME")):
        for t in ("Morrigan-Setup", "Mais informações", "Executar assim mesmo"):
            assert t in texto, (nome, t)
    assert "Aplicativos > Morrigan" in leia and "Aplicativos > Morrigan" in guia
    assert "Ollama" in leia.split("PARA DESINSTALAR", 1)[1]
    assert "gerar_exe.ps1" in readme and "`-Exe`" in readme
    assert "gerar_exe.ps1" in guia


def test_privacidade_lista_o_teste_de_internet_do_diagnostico():
    # "faz um diagnóstico" testa a conexão no google.com: a tabela de Privacidade tem de dizer.
    texto = (RAIZ / "README.md").read_text(encoding="utf-8")
    privacidade = texto.split("## Privacidade", 1)[1].split("\n## ", 1)[0]
    assert "Diagnóstico" in privacidade and "google.com/generate_204" in privacidade
