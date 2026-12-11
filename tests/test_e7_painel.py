"""E7: painel com memórias detalhadas, histórico por ação, seção Computador e editor de rotinas."""

import tomllib

import pytest

from morrigan import config, eventos
from morrigan.config import Config, carregar, salvar_rotina
from morrigan.historico import Historico
from morrigan.painel.mensagens import validar_pedido
from morrigan.painel_atendente import Atendente

from falsos import montar_morrigan


@pytest.fixture
def m(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "RAIZ", tmp_path)
    mor = montar_morrigan(Config(), tmp_path)
    eventos.canal.assinar(mor.registro.evento)
    yield mor
    eventos.canal.cancelar(mor.registro.evento)


def _pede(m, pedido, **campos):
    return Atendente(m).atender({"pedido": pedido, "id": 1, **campos})


# ----- memórias -----

def test_memorias_trazem_origem_tipo_e_entidades(m):
    mem = m.executor.memoria
    mem.adicionar("Meu jogo Kingdom of Ashes usa Godot", origem={"via": "voz", "frase": "x"})
    mem.adicionar("Esta semana estou de férias", origem={"via": "painel", "frase": ""})
    d = _pede(m, "memorias")["dados"]
    por_texto = {i["texto"]: i for i in d["itens"]}
    assert por_texto["Meu jogo Kingdom of Ashes usa Godot"]["origem"]["via"] == "voz"
    assert por_texto["Esta semana estou de férias"]["tipo"] == "temporaria"
    assert "validade" in por_texto["Esta semana estou de férias"]
    assert {"nome": "Kingdom of Ashes", "n": 1} in d["entidades"]


# ----- histórico por ação -----

def _hist(tmp_path):
    h = Historico(tmp_path / "historico.jsonl")
    for voce, acao in [("abre o chrome", "abrir"), ("volume em 30", "volume_definir"), ("oi", ""),
                       ("abre o discord", "abrir")]:
        h.anotar(voce, "ok", acao)
    return h


def test_historico_filtra_por_acao(tmp_path):
    h = _hist(tmp_path)
    r = h.buscar(acao="abrir")
    vozes = [t.voce for d in r["dias"] for t in d["trocas"]]
    assert sorted(vozes) == ["abre o chrome", "abre o discord"]
    assert h.acoes() == [("abrir", 2), ("volume_definir", 1)]


def test_atendente_historico_com_acao(m, tmp_path):
    m.historico = _hist(tmp_path)
    d = _pede(m, "historico", busca="", tipo="todos", antes="", acao="volume_definir")["dados"]
    assert [t["voce"] for dia in d["dias"] for t in dia["trocas"]] == ["volume em 30"]
    nomes = {a["acao"]: a["nome"] for a in d["acoes"]}
    assert nomes["abrir"] == "Abri um programa" and "volume_definir" in nomes


def test_pedido_historico_aceita_acao():
    base = '{"pedido": "historico", "id": 1, "busca": "", "tipo": "todos", "antes": ""'
    assert validar_pedido(base + ', "acao": "abrir"}') is not None
    assert validar_pedido(base + ', "acao": ""}') is not None
    assert validar_pedido(base + ', "acao": "x\\" onerror"}') is None  # só nomes de ação


# ----- computador -----

def test_computador_traz_o_retrato(m):
    d = _pede(m, "computador")["dados"]
    for chave in ("processador", "ram_pct", "ram_usada", "ram_total", "discos", "placa", "cerebro", "pesando",
                  "memoria_top", "processador_top"):
        assert chave in d
    assert isinstance(d["pesando"], list)


# ----- rotinas: gravação segura -----

def test_salvar_rotina_cria_troca_e_apaga(tmp_path):
    arq = tmp_path / "config.local.toml"
    salvar_rotina("modo foco", ["abre o VS Code", "volume em 20"], arq)
    salvar_rotina("estudo", ["abre o Spotify"], arq)
    salvar_rotina("modo foco", ["volume em 10"], arq)
    d = tomllib.loads(arq.read_text(encoding="utf-8"))
    assert d["rotinas"] == {"modo foco": ["volume em 10"], "estudo": ["abre o Spotify"]}
    salvar_rotina("estudo", None, arq)
    assert tomllib.loads(arq.read_text(encoding="utf-8"))["rotinas"] == {"modo foco": ["volume em 10"], "estudo": []}


def test_salvar_rotina_acha_a_chave_sem_aspas_e_em_varias_linhas(tmp_path):
    arq = tmp_path / "config.local.toml"
    arq.write_text('[clima]\ncidade = "Toledo"\n\n[rotinas]\nfoco = [\n  "abre o VS Code",\n  "volume em 20",\n]\n'
                   "'modo jogo' = [\"ativa o modo jogo\"]\n\n[voz]\nvolume = 1.0\n", encoding="utf-8")
    salvar_rotina("foco", ["volume em 5"], arq)
    salvar_rotina("modo jogo", ["abre o Steam"], arq)
    d = tomllib.loads(arq.read_text(encoding="utf-8"))
    assert d["rotinas"] == {"foco": ["volume em 5"], "modo jogo": ["abre o Steam"]}
    assert d["clima"]["cidade"] == "Toledo" and d["voz"]["volume"] == 1.0


def test_salvar_rotina_nunca_estraga_o_arquivo(tmp_path):
    arq = tmp_path / "config.local.toml"
    arq.write_text("[rotinas]\nfoco = [\"a\"]\n", encoding="utf-8")
    antes = arq.read_text(encoding="utf-8")
    with pytest.raises(ValueError):
        salvar_rotina('mau"\n[x]', ["a"], arq)
    assert arq.read_text(encoding="utf-8") == antes


def test_rotina_vazia_nao_existe(tmp_path):
    arq = tmp_path / "config.toml"
    arq.write_text('[rotinas]\n"modo trabalho" = ["abre o Chrome"]\n', encoding="utf-8")
    (tmp_path / "config.local.toml").write_text('[rotinas]\n"modo trabalho" = []\n', encoding="utf-8")
    assert "modo trabalho" not in carregar(arq).rotinas


# ----- rotinas: o editor -----

def test_validar_passos(m):
    m.cfg.rotinas = {"modo jogo": ["ativa o modo jogo"]}
    m.cfg.comandos = {"meu backup": "robocopy a b"}
    d = _pede(m, "rotina_validar", passos=["abre o Chrome", "volume em 30", "faz um bolo pra mim", "modo jogo",
                                           "meu backup", "desliga o computador", "esquece tudo", ""])["dados"]
    estado = [(p["frase"], p["ok"]) for p in d["passos"]]
    assert estado == [("abre o Chrome", True), ("volume em 30", True), ("faz um bolo pra mim", False),
                      ("modo jogo", True), ("meu backup", True), ("desliga o computador", True),
                      ("esquece tudo", False), ("", False)]
    aviso = {p["frase"]: p["nota"] for p in d["passos"]}
    assert "confirma" in aviso["desliga o computador"]
    assert aviso["faz um bolo pra mim"]


def test_salvar_rotina_pelo_painel_vale_na_hora(m, tmp_path):
    r = _pede(m, "rotina_salvar", nome="modo foco", passos=["abre o VS Code", "volume em 20"], antigo="")
    assert r["ok"], r
    assert m.cfg.rotinas["modo foco"] == ["abre o VS Code", "volume em 20"]
    assert tomllib.loads((tmp_path / "config.local.toml").read_text(encoding="utf-8"))["rotinas"]["modo foco"]
    r = _pede(m, "rotina_salvar", nome="foco total", passos=["volume em 10"], antigo="modo foco")
    assert r["ok"] and "modo foco" not in m.cfg.rotinas and m.cfg.rotinas["foco total"] == ["volume em 10"]
    assert [x["nome"] for x in _pede(m, "rotinas")["dados"]] == ["foco total"]


def test_salvar_recusa_passo_que_nao_entende_e_nome_ruim(m):
    r = _pede(m, "rotina_salvar", nome="x", passos=["faz um bolo pra mim"], antigo="")
    assert not r["ok"] and "faz um bolo" in r["erro"]
    assert not _pede(m, "rotina_salvar", nome="", passos=["volume em 10"], antigo="")["ok"]
    assert not _pede(m, "rotina_salvar", nome="a", passos=[], antigo="")["ok"]
    assert not _pede(m, "rotina_salvar", nome="a", passos=["volume em 10"] * 16, antigo="")["ok"]
    m.cfg.rotinas = {"existe": ["volume em 10"]}
    assert not _pede(m, "rotina_salvar", nome="Existe", passos=["volume em 20"], antigo="")["ok"]  # já tem


def test_apagar_rotina(m, tmp_path):
    _pede(m, "rotina_salvar", nome="modo foco", passos=["volume em 20"], antigo="")
    assert _pede(m, "rotina_apagar", nome="modo foco")["ok"]
    assert "modo foco" not in m.cfg.rotinas
    assert not _pede(m, "rotina_apagar", nome="nao existe")["ok"]


def test_pedidos_novos_validados():
    ok = '{"pedido": "rotina_salvar", "id": 1, "nome": "foco", "passos": ["volume em 20"], "antigo": ""}'
    assert validar_pedido(ok) is not None
    assert validar_pedido(ok.replace('["volume em 20"]', '"volume em 20"')) is None
    assert validar_pedido(ok.replace('["volume em 20"]', '[' + ', '.join(['"a"'] * 40) + ']')) is None
    assert validar_pedido('{"pedido": "rotina_apagar", "id": 1, "nome": "foco"}') is not None
    assert validar_pedido('{"pedido": "rotina_validar", "id": 1, "passos": ["abre o Chrome"]}') is not None
    assert validar_pedido('{"pedido": "computador", "id": 1}') is not None


# ----- revisão do E7 -----

@pytest.mark.parametrize("nome", ["volume em 30", "que horas são", "para", "desliga o computador", "abre o chrome",
                                  "esquece tudo"])
def test_nome_que_ja_e_comando_e_recusado(m, nome):
    r = _pede(m, "rotina_salvar", nome=nome, passos=["abre o bloco de notas"], antigo="")
    assert not r["ok"] and "comando" in r["erro"], r
    assert nome not in m.cfg.rotinas


def test_nome_de_comando_seu_e_recusado(m):
    m.cfg.comandos = {"abre meu projeto": "C:\\x"}
    assert not _pede(m, "rotina_salvar", nome="abre meu projeto", passos=["volume em 10"], antigo="")["ok"]


@pytest.mark.parametrize("nome", ["meu modo trabalho", "ativa modo trabalho", "Modo Trabalho"])
def test_nome_que_a_voz_confunde_com_outra_rotina(m, nome):
    m.cfg.rotinas = {"modo trabalho": ["volume em 30"]}
    r = _pede(m, "rotina_salvar", nome=nome, passos=["volume em 10"], antigo="")
    assert not r["ok"] and "modo trabalho" in r["erro"], r


def test_editar_a_propria_rotina_sem_mudar_o_nome(m):
    assert _pede(m, "rotina_salvar", nome="modo foco", passos=["volume em 20"], antigo="")["ok"]
    assert _pede(m, "rotina_salvar", nome="modo foco", passos=["volume em 10"], antigo="modo foco")["ok"]
    assert m.cfg.rotinas["modo foco"] == ["volume em 10"]


def test_rotinas_em_circulo_recusadas(m):
    assert _pede(m, "rotina_salvar", nome="aaa", passos=["volume em 10"], antigo="")["ok"]
    assert _pede(m, "rotina_salvar", nome="bbb", passos=["aaa"], antigo="")["ok"]
    r = _pede(m, "rotina_salvar", nome="aaa", passos=["bbb"], antigo="aaa")
    assert not r["ok"] and "não faria nada" in r["erro"], r
    assert m.cfg.rotinas["aaa"] == ["volume em 10"]


def test_validar_ao_vivo_igual_ao_salvar(m):
    m.cfg.rotinas = {"aaa": ["volume em 10"]}
    d = _pede(m, "rotina_validar", passos=["aaa"], nome="aaa")["dados"]  # editando a própria "aaa"
    assert d["passos"][0]["ok"] is False


def test_limites_dos_pedidos_de_rotina():
    longo = "a" * 80
    assert validar_pedido('{"pedido": "rotina_apagar", "id": 1, "nome": "%s"}' % longo) is not None
    passos = '["' + '", "'.join(["→" * 120] * 15) + '"]'
    pedido = '{"pedido": "rotina_salvar", "id": 1, "nome": "x", "passos": %s, "antigo": ""}' % passos
    assert len(pedido.encode("utf-8")) <= 8192 and validar_pedido(pedido) is not None
    assert validar_pedido(pedido.replace("→" * 120, "→" * 121, 1)) is None


def test_rotina_antiga_com_nome_de_comando_continua_editavel(m):
    m.cfg.rotinas = {"bom dia": ["volume em 10"]}  # escrita à mão antes do E7
    assert _pede(m, "rotina_salvar", nome="bom dia", passos=["volume em 20"], antigo="bom dia")["ok"]
    assert not _pede(m, "rotina_salvar", nome="bom dia", passos=["volume em 20"], antigo="")["ok"]
