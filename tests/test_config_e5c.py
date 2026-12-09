"""E5c: eixos da personalidade, instruções, habilidades desligadas e histórico no config."""

import tomllib

from morrigan.config import ATALHOS, DESLIGAVEIS, INTENSIDADES, carregar, salvar_valor


def _cfg(tmp_path, texto):
    (tmp_path / "config.toml").write_text(texto, encoding="utf-8")
    return carregar(tmp_path / "config.toml")


def test_eixos_e_instrucoes_lidos(tmp_path, monkeypatch):
    monkeypatch.delenv("MORRIGAN_PERSONALIDADE")  # o conftest força sóbria
    c = _cfg(tmp_path, '[personalidade]\nintensidade = "personalizada"\nsarcasmo = 4\nformalidade = 0\n'
             'humor = 3\nobjetividade = 1\ninstrucoes = "me chame de chefe"\n'
             '[habilidades]\ndesligadas = ["midia", "morrigan", "xyz"]\n[historico]\ngravar = false\n')
    assert c.personalidade == "personalizada"
    assert (c.sarcasmo, c.formalidade, c.humor, c.objetividade) == (4, 0, 3, 1)
    assert c.instrucoes == "me chame de chefe" and c.historico_gravar is False
    assert c.habilidades_desligadas == ["midia"]  # morrigan e desconhecidos saem


def test_padroes_sem_secoes(tmp_path):
    c = _cfg(tmp_path, "[voz]\nvolume = 1.5\n")
    assert (c.sarcasmo, c.formalidade, c.humor, c.objetividade) == ATALHOS["discreta"]
    assert c.instrucoes == "" and c.habilidades_desligadas == [] and c.historico_gravar is True
    assert c.voz_volume == 1.5


def test_eixo_fora_da_faixa_vira_padrao(tmp_path):
    c = _cfg(tmp_path, '[personalidade]\nsarcasmo = 9\nhumor = "x"\nformalidade = true\n')
    assert (c.sarcasmo, c.humor, c.formalidade) == (1, 2, 2)


def test_instrucoes_longas_cortadas_e_sem_quebra(tmp_path):
    c = _cfg(tmp_path, '[personalidade]\ninstrucoes = "' + "a\\n" * 200 + '"\n')
    assert len(c.instrucoes) == 300 and "\n" not in c.instrucoes


def test_constantes():
    assert "personalizada" in INTENSIDADES and "morrigan" not in DESLIGAVEIS and len(DESLIGAVEIS) == 10
    assert ATALHOS == {"sobria": (0, 2, 0, 4), "discreta": (1, 2, 2, 2), "afiada": (3, 2, 2, 2)}


def test_salvar_lista_de_textos(tmp_path):
    arq = tmp_path / "x.toml"
    salvar_valor("habilidades", "desligadas", ["midia", 'a"b'], arq)
    assert tomllib.loads(arq.read_text(encoding="utf-8"))["habilidades"]["desligadas"] == ["midia", 'a"b']
    salvar_valor("habilidades", "desligadas", [], arq)
    assert tomllib.loads(arq.read_text(encoding="utf-8"))["habilidades"]["desligadas"] == []


def test_salvar_instrucoes_com_aspas_barra_e_chaves(tmp_path):
    arq = tmp_path / "x.toml"
    t = 'diga "oi" \\ {acoes} d\'Oeste'
    salvar_valor("personalidade", "instrucoes", t, arq)
    assert tomllib.loads(arq.read_text(encoding="utf-8"))["personalidade"]["instrucoes"] == t
