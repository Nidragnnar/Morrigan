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
        '[clima]\ncidade = "Rondon"\n[apelidos]\n"jogo" = "Steam"\n'
        '[rotinas]\n"modo trabalho" = ["abre o Chrome", "volume em 30"]\n', encoding="utf-8")
    c = carregar(tmp_path / "config.toml")
    assert c.cidade == "Rondon" and c.motor_voz == "piper"
    assert c.apelidos == {"chrome": "Google Chrome", "jogo": "Steam"}  # apelidos somam
    assert c.rotinas == {"modo trabalho": ["abre o Chrome", "volume em 30"]}
