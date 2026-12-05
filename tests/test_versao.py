"""Aviso de versão nova: consulta simulada (nunca vai à internet), uma por dia, um aviso por versão."""

from __future__ import annotations

import json

import pytest

from morrigan import versao
from morrigan.config import Config

PAGINA = "https://github.com/Nidragnnar/Morrigan/releases/tag/v9.9.9"


class Resposta:
    def __init__(self, dados, status=200):
        self.dados, self.status_code = dados, status

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")

    def json(self):
        if isinstance(self.dados, Exception):
            raise self.dados
        return self.dados


class GitHub:
    """get falso: conta as perguntas e devolve a resposta combinada."""

    def __init__(self, tag="v9.9.9", pagina=PAGINA, status=200, erro=None):
        self.n, self.tag, self.pagina, self.status, self.erro = 0, tag, pagina, status, erro
        self.pedidos = []

    def __call__(self, url, headers=None, timeout=None):
        self.n += 1
        self.pedidos.append((url, headers, timeout))
        if self.erro:
            raise self.erro
        return Resposta({"tag_name": self.tag, "html_url": self.pagina}, self.status)


def test_numeros():
    assert versao.numeros("v0.4.4") == (0, 4, 4)
    assert versao.numeros("0.10.2") == (0, 10, 2)
    for ruim in ("v0.5.0-beta", "latest", "", "v1.2", "v1.2.3.4", None, 3):
        assert versao.numeros(ruim) is None, ruim


def test_consultar_aceita_so_link_do_repositorio():
    g = GitHub()
    assert versao.consultar(g) == ("9.9.9", PAGINA)
    url, headers, timeout = g.pedidos[0]
    assert url == "https://api.github.com/repos/Nidragnnar/Morrigan/releases/latest"
    assert headers["User-Agent"] == "Morrigan" and timeout == 10
    estranho = GitHub(pagina="https://golpe.example/baixar")
    assert versao.consultar(estranho) == ("9.9.9", "https://github.com/Nidragnnar/Morrigan/releases")


def test_consultar_falha_em_silencio():
    assert versao.consultar(GitHub(erro=OSError("sem internet"))) is None
    assert versao.consultar(GitHub(status=403)) is None
    assert versao.consultar(GitHub(tag="v0.5.0-beta")) is None

    def sem_tag(url, headers=None, timeout=None):
        return Resposta({"message": "Not Found"})
    assert versao.consultar(sem_tag) is None

    def nao_json(url, headers=None, timeout=None):
        return Resposta(ValueError("não é JSON"))
    assert versao.consultar(nao_json) is None


class Relogio:
    def __init__(self, t=1_000_000.0):
        self.t = t

    def __call__(self):
        return self.t


def _aviso(tmp_path, g, relogio=None, jogo=False, cfg=None):
    avisos = []
    a = versao.AvisoVersao(cfg or Config(), tmp_path / "versao.json", avisos.append, lambda: jogo,
                           get=g, agora=relogio or Relogio())
    return a, avisos


def test_passo_uma_pergunta_por_dia(tmp_path):
    g, r = GitHub(), Relogio()
    a, _ = _aviso(tmp_path, g, r)
    a.passo()
    a.passo()
    assert g.n == 1
    r.t += 23 * 3600
    a.passo()
    assert g.n == 1
    r.t += 2 * 3600
    a.passo()
    assert g.n == 2
    # vale também entre aberturas (outra AvisoVersao lendo o mesmo versao.json)
    b, _ = _aviso(tmp_path, g, r)
    b.passo()
    assert g.n == 2 and b.nova == ("9.9.9", PAGINA)


def test_passo_relogio_voltou(tmp_path):
    g, r = GitHub(), Relogio()
    a, _ = _aviso(tmp_path, g, r)
    a.passo()
    r.t -= 3 * 24 * 3600  # o relógio do PC voltou: não pode ficar dias sem conferir
    a.passo()
    assert g.n == 2


def test_avisa_uma_vez_por_versao(tmp_path):
    g, r = GitHub(), Relogio()
    a, avisos = _aviso(tmp_path, g, r)
    a.passo()
    a.passo()
    assert avisos == ["Saiu a Morrigan 9.9.9. Para baixar, clique no ícone da Morrigan perto do relógio."]
    b, avisos_b = _aviso(tmp_path, g, r)  # abriu de novo: não repete
    b.passo()
    assert avisos_b == []
    g.tag, r.t = "v9.9.10", r.t + 25 * 3600
    b.passo()
    assert avisos_b == ["Saiu a Morrigan 9.9.10. Para baixar, clique no ícone da Morrigan perto do relógio."]


def test_modo_jogo_adia_o_aviso(tmp_path):
    g = GitHub()
    avisos, jogando = [], [True]
    a = versao.AvisoVersao(Config(), tmp_path / "versao.json", avisos.append, lambda: jogando[0],
                           get=g, agora=Relogio())
    a.passo()
    assert avisos == [] and a.nova == ("9.9.9", PAGINA)
    jogando[0] = False
    a.passo()
    assert len(avisos) == 1 and g.n == 1


def test_desligado_nao_pergunta_nem_mostra(tmp_path):
    g = GitHub()
    cfg = Config()
    cfg.procurar_versao = False
    a, avisos = _aviso(tmp_path, g, cfg=cfg)
    a.passo()
    assert g.n == 0 and avisos == [] and a.nova is None
    cfg.procurar_versao = True  # ligou pelo painel: vale na hora
    a.passo()
    assert g.n == 1 and a.nova is not None
    cfg.procurar_versao = False  # desligou de novo: o menu e o painel somem
    assert a.nova is None


@pytest.mark.parametrize("conteudo", ["{quebrado", "[]", '{"conferido_em": "ontem", "ultima": 5}', ""])
def test_versao_json_quebrado(tmp_path, conteudo):
    (tmp_path / "versao.json").write_text(conteudo, encoding="utf-8")
    g = GitHub()
    a, avisos = _aviso(tmp_path, g)
    a.passo()
    assert g.n == 1 and len(avisos) == 1
    salvo = json.loads((tmp_path / "versao.json").read_text(encoding="utf-8"))
    assert salvo["ultima"] == "9.9.9" and salvo["avisada"] == "9.9.9"
    assert not list(tmp_path.glob("*.tmp"))


def test_nova_so_se_maior(tmp_path, monkeypatch):
    monkeypatch.setattr(versao, "__version__", "0.4.3")
    for tag, esperado in (("v0.4.3", None), ("v0.4.2", None), ("v0.4.10", "0.4.10"), ("v1.0.0", "1.0.0")):
        g = GitHub(tag=tag)
        pasta = tmp_path / tag
        pasta.mkdir()
        a, avisos = _aviso(pasta, g)
        a.passo()
        assert (a.nova[0] if a.nova else None) == esperado, tag
        assert bool(avisos) == bool(esperado)


def test_config_procurar_versao(tmp_path, monkeypatch):
    from morrigan import config as config_mod
    assert Config().procurar_versao is True
    (tmp_path / "config.toml").write_text("[atualizacao]\nprocurar = false\n", encoding="utf-8")
    monkeypatch.setattr(config_mod, "RAIZ", tmp_path)
    assert config_mod.carregar(tmp_path / "config.toml").procurar_versao is False


def test_avisa_a_bandeja_quando_a_versao_nova_muda(tmp_path):
    """O menu do ícone no Windows fica montado: precisa ser remontado quando aparece versão nova."""
    g, r, mudou = GitHub(), Relogio(), []
    a = versao.AvisoVersao(Config(), tmp_path / "versao.json", lambda t: None, lambda: False,
                           get=g, agora=r, ao_mudar=lambda: mudou.append(a.nova))
    a.passo()
    assert mudou == [("9.9.9", PAGINA)]
    r.t += 25 * 3600
    a.passo()  # mesma versão: não remonta de novo
    assert len(mudou) == 1


# ---------- Sobras ----------

def test_sem_internet_tenta_de_novo_em_uma_hora(tmp_path):
    g, r = GitHub(erro=OSError("sem internet")), Relogio()
    a, _ = _aviso(tmp_path, g, r)
    a.passo()
    r.t += 59 * 60
    a.passo()
    assert g.n == 1
    r.t += 2 * 60
    g.erro = None
    a.passo()
    assert g.n == 2 and a.nova == ("9.9.9", PAGINA)
    r.t += 3600  # deu certo: agora só amanhã
    a.passo()
    assert g.n == 2


def test_404_falha_em_silencio():
    assert versao.consultar(GitHub(status=404)) is None


def test_conferido_em_nan_confere_de_novo(tmp_path):
    (tmp_path / "versao.json").write_text('{"conferido_em": NaN}', encoding="utf-8")
    g = GitHub()
    a, _ = _aviso(tmp_path, g)
    a.passo()
    assert g.n == 1


def test_pagina_parecida_com_releases_vira_a_fixa(tmp_path):
    (tmp_path / "versao.json").write_text(json.dumps(
        {"conferido_em": 1_000_000.0, "ultima": "9.9.9",
         "pagina": "https://github.com/Nidragnnar/Morrigan/releases.golpe"}), encoding="utf-8")
    a, _ = _aviso(tmp_path, GitHub())
    assert a.nova == ("9.9.9", "https://github.com/Nidragnnar/Morrigan/releases")
