"""Primeiros passos ligados na abertura, na voz e no painel (sem microfone, voz nem janela de verdade)."""

from __future__ import annotations

from pathlib import Path

import pytest

from morrigan import config
from morrigan.comandos import Comando
from morrigan.config import Config
from morrigan.painel_atendente import Atendente
from morrigan.roteador import interpretar
from morrigan.seguranca import Risco, avaliar

from falsos import montar_morrigan

RAIZ = Path(__file__).resolve().parent.parent


@pytest.fixture
def m(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "RAIZ", tmp_path)
    return montar_morrigan(Config(), tmp_path, respostas_usuario=["Morrigan, que horas são"])


def test_saudar_primeira_vez_roda_o_guia(m):
    m._saudar()
    assert "diga: Morrigan, que horas são?" in " ".join(m.voz.falas)
    assert "Morrigan pronta" not in " ".join(m.voz.falas)


def test_saudar_com_dados_diz_pronta(m, tmp_path):
    (tmp_path / "lembretes.json").write_text("[]", encoding="utf-8")
    m._saudar()
    assert m.voz.falas == ["Morrigan pronta."]


def test_saudar_reiniciado_diz_pronta(m):
    m.reiniciado = True
    m._saudar()
    assert m.voz.falas == ["Morrigan pronta."]
    assert not (m.primeiros.arquivo).exists()  # nem conta como feito


@pytest.mark.parametrize("frase", ["me ensina a te usar", "me ensine a usar", "como eu te uso",
                                   "primeiros passos", "o que você sabe fazer"])
def test_frases_pedem_o_guia(frase):
    cmd = interpretar(frase)
    assert cmd is not None and cmd.acao == "primeiros_passos"


def test_outras_frases_nao_mudam():
    assert interpretar("abre o painel").acao == "painel"
    assert interpretar("faz um diagnóstico").acao == "diagnostico"


def test_cerebro_nao_alcanca_o_guia():
    conhecidas = {"primeiros_passos"}
    assert avaliar(Comando("primeiros_passos", origem="regra"), conhecidas) is Risco.LIVRE
    assert avaliar(Comando("primeiros_passos", origem="cerebro"), conhecidas) is Risco.BLOQUEADO
    assert avaliar(Comando("primeiros_passos", origem="rotina"), conhecidas) is Risco.BLOQUEADO


def test_pedido_por_voz_roda_o_guia(m):
    m.processar("me ensina a te usar")
    assert "diga: Morrigan, que horas são?" in " ".join(m.voz.falas)


def test_painel_so_agenda_o_guia(m):
    r = Atendente(m).atender({"pedido": "primeiros_passos", "id": 1})
    assert r["ok"]
    assert m.guia_pendente is True and m.acordar.is_set()
    assert m.voz.falas == []  # quem fala é o laço principal, não a thread do painel


def test_pedido_primeiros_passos_valido():
    from morrigan.painel.mensagens import validar_pedido
    assert validar_pedido('{"pedido": "primeiros_passos", "id": 3}') is not None
    assert validar_pedido('{"pedido": "primeiros_passos", "id": 3, "x": 1}') is None


def test_botao_no_painel():
    web = RAIZ / "morrigan" / "painel" / "web"
    assert 'id="d-guia"' in (web / "index.html").read_text(encoding="utf-8")
    assert "pedir('primeiros_passos')" in (web / "painel.js").read_text(encoding="utf-8")


def test_abertura_ligada_no_app():
    s = (RAIZ / "morrigan" / "app.py").read_text(encoding="utf-8")
    assert 'PrimeirosPassos(self, RAIZ)' in s
    assert "self._saudar()" in s and 'm.reiniciado = "--reiniciado" in sys.argv' in s


def test_marca_e_arquivo_pessoal():
    assert "primeiros_passos.json" in (RAIZ / ".gitignore").read_text(encoding="utf-8").splitlines()
    iss = (RAIZ / "ferramentas" / "morrigan.iss").read_text(encoding="utf-8")
    assert 'Type: files; Name: "{app}' + chr(92) + 'primeiros_passos.json"' in iss


def test_documentos_falam_do_guia():
    guia = (RAIZ / "GUIA.md").read_text(encoding="utf-8")
    assert "## Primeiros passos" in guia and "me ensina a te usar" in guia and "primeiros_passos.json" in guia
    assert "primeira vez" in (RAIZ / "LEIA-ME.txt").read_text(encoding="utf-8").lower()
    assert "primeiros_passos.py" in (RAIZ / "README.md").read_text(encoding="utf-8")


def test_painel_nao_agenda_durante_o_guia(m):
    m.primeiros.rodando = True
    Atendente(m).atender({"pedido": "primeiros_passos", "id": 1})
    assert m.guia_pendente is False
