def test_salvar_valor_preserva_comentarios(tmp_path):
    from morrigan.config import carregar, salvar_valor
    arq = tmp_path / "config.toml"
    arq.write_text('[voz]\n# comentário importante\nmotor = "piper"\n\n[cerebro]\nmodelo = "qwen3:8b"\n',
                   encoding="utf-8")
    salvar_valor("voz", "velocidade", 1.15, arq)   # cria
    salvar_valor("voz", "velocidade", 0.85, arq)   # troca
    salvar_valor("voz", "volume", 1.25, arq)
    texto = arq.read_text(encoding="utf-8")
    assert "# comentário importante" in texto and texto.count("velocidade =") == 1
    c = carregar(arq)
    assert (c.voz_velocidade, c.voz_volume, c.motor_voz, c.ollama_modelo) == (0.85, 1.25, "piper", "qwen3:8b")


def test_config_local_por_cima(tmp_path):
    from morrigan.config import carregar
    (tmp_path / "config.toml").write_text(
        '[clima]\ncidade = ""\n[voz]\nmotor = "piper"\n[apelidos]\n"chrome" = "Google Chrome"\n', encoding="utf-8")
    (tmp_path / "config.local.toml").write_text(
        '[clima]\ncidade = "Toledo"\n[apelidos]\n"jogo" = "Steam"\n'
        '[rotinas]\n"modo trabalho" = ["abre o Chrome", "volume em 30"]\n', encoding="utf-8")
    c = carregar(tmp_path / "config.toml")
    assert c.cidade == "Toledo" and c.motor_voz == "piper"
    assert c.apelidos == {"chrome": "Google Chrome", "jogo": "Steam"}  # apelidos somam
    assert c.rotinas == {"modo trabalho": ["abre o Chrome", "volume em 30"]}


def test_intensidade_com_acento_e_invalida(tmp_path, monkeypatch):
    from morrigan.config import carregar
    monkeypatch.delenv("MORRIGAN_PERSONALIDADE")
    arq = tmp_path / "config.toml"
    for escrito, esperado in (("sóbria", "sobria"), ("Afiada", "afiada"), ("maluca", "discreta")):
        arq.write_text(f'[personalidade]\nintensidade = "{escrito}"\n', encoding="utf-8")
        assert carregar(arq).personalidade == esperado
    arq.write_text('personalidade = "afiada"\n', encoding="utf-8")  # no topo, sem seção
    carregar(arq)  # não pode quebrar


def test_interromper_com_voz(tmp_path):
    from morrigan.config import Config, carregar
    assert Config().interromper_com_voz is True
    arq = tmp_path / "config.toml"
    arq.write_text("[ouvido]\ninterromper_com_voz = false\n", encoding="utf-8")
    assert carregar(arq).interromper_com_voz is False


def test_config_toml_tem_interromper():
    from morrigan.config import RAIZ, carregar
    assert "interromper_com_voz = true" in (RAIZ / "config.toml").read_text(encoding="utf-8")
    assert carregar(RAIZ / "config.toml").interromper_com_voz is True
