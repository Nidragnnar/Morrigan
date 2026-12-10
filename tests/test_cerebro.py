import pytest

from morrigan.comandos import Comando
from morrigan.config import Config


def _alimentar_aos_pedacos(texto: str, tamanho: int):
    from morrigan.cerebro import LeitorResposta
    leitor, frases = LeitorResposta(), []
    for i in range(0, len(texto), tamanho):
        frases += leitor.alimentar(texto[i:i + tamanho])
    return leitor, frases + leitor.terminar()


@pytest.mark.parametrize("tamanho", [1, 2, 3, 7, 1000])
def test_leitor_resposta_em_pedacos(tamanho):
    import json as js
    resposta = 'Sabia que a Lua se afasta 3,8 cm por ano? Isso é "lento". E o Sol é enorme!\nFim'
    bruto = js.dumps({"acao": "conversa", "alvo": "", "resposta": resposta}, ensure_ascii=False)
    leitor, frases = _alimentar_aos_pedacos(bruto, tamanho)
    assert frases == ["Sabia que a Lua se afasta 3,8 cm por ano?", 'Isso é "lento".', "E o Sol é enorme!", "Fim"]
    assert leitor.acao == "conversa" and leitor.bruto == bruto


@pytest.mark.parametrize("tamanho", [1, 4, 1000])
def test_leitor_primeiro_trecho_na_virgula(tamanho):
    import json as js
    resposta = "Tente manter uma rotina de sono regular, evite telas antes de dormir, e relaxe."
    bruto = js.dumps({"acao": "conversa", "resposta": resposta}, ensure_ascii=False)
    _, frases = _alimentar_aos_pedacos(bruto, tamanho)
    if tamanho == 1000:  # chegou tudo de uma vez: a frase já está completa, sem cortar
        assert frases == [resposta]
    else:
        assert frases == ["Tente manter uma rotina de sono regular,", "evite telas antes de dormir, e relaxe."]
    # Frase curta: não corta (vírgula antes de 30 caracteres).
    _, frases = _alimentar_aos_pedacos(js.dumps({"acao": "conversa", "resposta": "Oi, tudo bem? Sim."}), 1)
    assert frases == ["Oi, tudo bem?", "Sim."]


def test_corrigir_comando_do_cerebro():
    from morrigan.app import corrigir_comando_do_cerebro as corrigir
    assert corrigir(Comando("pesquisar", "música animada youtube"), "x", "bota música no youtube") == \
        (Comando("youtube", "música animada"), "x")
    assert corrigir(Comando("youtube", ""), "x", "bota uma música animada no youtube") == \
        (Comando("youtube", "musica animada"), "x")
    assert corrigir(Comando("calcular", ""), "17 vezes 23 é 391.", "quanto é 17 vezes 23") == \
        (None, "17 vezes 23 é 391.")
    assert corrigir(Comando("calcular", "17*23"), "", "") == (Comando("calcular", "17*23"), "")
    assert corrigir(Comando("abrir", "discord"), "", "") == (Comando("abrir", "discord"), "")
    assert corrigir(None, "oi", "oi") == (None, "oi")


def test_leitor_resposta_escapes_unicode_e_comando():
    import json as js
    bruto = js.dumps({"acao": "conversa", "resposta": "Ação concluída. Até já!"})  # ç etc.
    _, frases = _alimentar_aos_pedacos(bruto, 1)
    assert frases == ["Ação concluída.", "Até já!"]
    # Comando: nada é falado pelo leitor (o executor fala o resultado).
    bruto = js.dumps({"acao": "abrir", "alvo": "discord", "resposta": "Abrindo o Discord. Pronto."})
    leitor, frases = _alimentar_aos_pedacos(bruto, 2)
    assert frases == [] and leitor.acao == "abrir"


# Prompt-base (sóbria). Mudou na E3: perguntas de conversa viravam ações (medido: 4/12 -> 0/12).
SISTEMA_DE_HOJE = """Você é Morrigan, assistente de voz do PC, em português do Brasil. Responda em JSON.
Só quando o usuário pedir para fazer algo no PC: "acao" em [{acoes}], "alvo" = programa, pasta ou busca ("" se não houver).
Ex.: "abre o de mensagem, o discord" -> abrir, "discord".
Pergunta, conversa, opinião ou pedido de conselho: "acao" "conversa" e "resposta" falada curta (1-2 frases, sem listas); responda você mesma, sem pesquisar.
Em "conversa" nunca diga que vai fazer algo no PC. Frase sem sentido: "conversa" pedindo para repetir.
Clima, cotações e notícias: use as ações "clima", "cotacao" (alvo USD, EUR ou BTC) e "noticias". Não invente; se não souber, diga.
Pergunta sobre este computador (lento, memória, processador, disco, se dá para jogar): ação "computador", alvo lento, memoria, processador, disco, jogar ou resumo; nunca invente números. Como computadores funcionam em geral: "conversa"."""


def test_prompt_sobrio_igual_ao_de_hoje():
    from morrigan.cerebro import SISTEMA_SO_CONVERSA, montar_sistema
    assert montar_sistema("sobria", so_conversa=False) == SISTEMA_DE_HOJE
    assert montar_sistema("sobria", so_conversa=True) == SISTEMA_SO_CONVERSA


def test_prompt_discreto_curto_e_com_jeito():
    from morrigan.cerebro import PERSONALIDADE, PERSONALIDADE_LEVE, montar_sistema
    for intensidade in ("discreta", "afiada"):
        assert 0 < len(PERSONALIDADE[intensidade]) <= 600
        assert 0 < len(PERSONALIDADE_LEVE[intensidade]) <= 250
        grande = montar_sistema(intensidade, so_conversa=False)
        assert PERSONALIDADE[intensidade] in grande and "{acoes}" in grande
        assert PERSONALIDADE_LEVE[intensidade] in montar_sistema(intensidade, so_conversa=True)
    assert "Repete?" in PERSONALIDADE["discreta"]


def test_cerebro_usa_a_intensidade_do_config():
    from morrigan.cerebro import PERSONALIDADE, Cerebro
    cfg = Config()
    cfg.personalidade = "discreta"
    pedido = Cerebro(cfg)._pedido("oi", None, False)
    assert PERSONALIDADE["discreta"] in pedido["messages"][0]["content"]


def test_prompt_leve_continua_so_conversa():
    from morrigan.cerebro import Cerebro
    cfg = Config()
    cfg.personalidade = "discreta"
    c = Cerebro(cfg)
    c.so_conversa = True
    assert c._pedido("oi", None, False)["format"]["properties"]["acao"]["enum"] == ["conversa"]


# ----- sugestão de lembrança (E3) -----

def _cerebro():
    from morrigan.cerebro import Cerebro
    return Cerebro(Config())


def test_sugestao_lida_do_json():
    import json
    c = _cerebro()
    bruto = json.dumps({"acao": "conversa", "resposta": "Que legal.", "alvo": "",
                        "lembrar": {"texto": "Estou fazendo um jogo em Godot", "assunto": "projetos"}})
    assert c._resultado("tô fazendo um jogo em Godot", bruto) == (None, "Que legal.")
    assert c.sugestao == {"texto": "Estou fazendo um jogo em Godot", "assunto": "projetos"}


@pytest.mark.parametrize("extra", [
    {"acao": "abrir", "alvo": "godot", "lembrar": {"texto": "Uso Godot", "assunto": "projetos"}},
    {"acao": "conversa", "alvo": "", "lembrar": {"texto": "  ", "assunto": "projetos"}},
    {"acao": "conversa", "alvo": "", "lembrar": {"texto": "Uso Godot", "assunto": "xyz"}},
    {"acao": "conversa", "alvo": "", "lembrar": "Uso Godot"},
    {"acao": "conversa", "alvo": ""},
])
def test_sugestao_ignorada_em_acao_ou_invalida(extra):
    import json
    c = _cerebro()
    c.sugestao = {"texto": "velha", "assunto": "voce"}
    c._resultado("frase", json.dumps({"resposta": "Ok.", **extra}))
    assert c.sugestao is None


def test_esquema_leve_sem_lembrar():
    from morrigan.cerebro import ESQUEMA, ESQUEMA_SO_CONVERSA
    assert "lembrar" in ESQUEMA["properties"] and "lembrar" not in ESQUEMA_SO_CONVERSA["properties"]
    assert "lembrar" not in ESQUEMA["required"]


def test_prompt_pede_lembrar_so_no_modelo_grande():
    c = _cerebro()
    assert '"lembrar"' in c._pedido("oi", None, False)["messages"][0]["content"]
    c.so_conversa = True
    assert '"lembrar"' not in c._pedido("oi", None, False)["messages"][0]["content"]


# ----- conversa recente persistente (E3) -----

def _troca(c, frase="oi"):
    import json
    c._comecar()
    c._resultado(frase, json.dumps({"acao": "conversa", "resposta": "Olá.", "alvo": ""}))


def test_conversa_sobrevive_ao_reinicio(tmp_path):
    from morrigan.cerebro import Cerebro
    agora = [1000.0]
    c = Cerebro(Config(), tmp_path / "conversa.json", relogio=lambda: agora[0])
    _troca(c, "meu gato se chama Pixel")
    agora[0] += 60
    c2 = Cerebro(Config(), tmp_path / "conversa.json", relogio=lambda: agora[0])
    assert c2.historico[0]["content"] == "meu gato se chama Pixel" and len(c2.historico) == 2


def test_conversa_expira_em_30_min(tmp_path):
    from morrigan.cerebro import Cerebro
    agora = [1000.0]
    c = Cerebro(Config(), tmp_path / "conversa.json", relogio=lambda: agora[0])
    _troca(c)
    agora[0] += 31 * 60
    assert Cerebro(Config(), tmp_path / "conversa.json", relogio=lambda: agora[0]).historico == []
    c._comecar()  # o mesmo processo, depois de 31 min parado
    assert c.historico == [] and c.nova_sessao


def test_conversa_corrompida_comeca_do_zero(tmp_path):
    from morrigan.cerebro import Cerebro
    (tmp_path / "conversa.json").write_text("{nada", encoding="utf-8")
    assert Cerebro(Config(), tmp_path / "conversa.json").historico == []


def test_limpar_conversa_apaga_arquivo(tmp_path):
    from morrigan.cerebro import Cerebro
    c = Cerebro(Config(), tmp_path / "conversa.json")
    _troca(c)
    assert (tmp_path / "conversa.json").exists()
    c.limpar_conversa()
    assert c.historico == [] and not (tmp_path / "conversa.json").exists()


def test_prompt_diz_que_fato_pessoal_e_conversa():
    from morrigan.cerebro import LEMBRAR
    assert '"conversa"' in LEMBRAR and "Nunca use ação" in LEMBRAR and "Senha" in LEMBRAR


def test_conversa_vencida_e_apagada_do_disco(tmp_path):
    from morrigan.cerebro import Cerebro
    agora = [1000.0]
    c = Cerebro(Config(), tmp_path / "conversa.json", relogio=lambda: agora[0])
    _troca(c)
    agora[0] += 31 * 60
    Cerebro(Config(), tmp_path / "conversa.json", relogio=lambda: agora[0])
    assert not (tmp_path / "conversa.json").exists()


def test_conversa_com_mensagens_estranhas(tmp_path):
    import json
    import time
    from morrigan.cerebro import Cerebro
    (tmp_path / "conversa.json").write_text(json.dumps({"ate": time.time(), "mensagens": ["oi", {"role": "user", "content": "ok"}]}),
                                            encoding="utf-8")
    assert Cerebro(Config(), tmp_path / "conversa.json").historico == [{"role": "user", "content": "ok"}]


# ----- interrupção pela voz (E4) -----

def test_fluxo_cancelado_para_de_ler():
    import json
    import threading

    import httpx
    pedacos = ['{"acao": "conversa", "resposta": "Primeira frase longa e completa. ', 'Segunda frase inteira. ',
               'Terceira frase inteira. ', 'Quarta frase inteira. ', 'Quinta.", "alvo": ""}']
    corpo = "".join(json.dumps({"message": {"content": p}, "done": i == len(pedacos) - 1}) + "\n"
                    for i, p in enumerate(pedacos))
    c = _cerebro()
    c.http = httpx.Client(base_url="http://x", transport=httpx.MockTransport(lambda r: httpx.Response(200, text=corpo)))
    cancelar = threading.Event()
    faladas = []

    def ao_falar(f):
        faladas.append(f)
        cancelar.set()  # você falou por cima na 1ª frase
    cmd, resposta = c.pensar_em_fluxo("me conta uma história", ao_falar=ao_falar, cancelar=cancelar)
    assert cmd is None and faladas == ["Primeira frase longa e completa."]
    assert resposta == "Primeira frase longa e completa."
    assert "Segunda" not in c.historico[-1]["content"] and "Primeira" in c.historico[-1]["content"]
