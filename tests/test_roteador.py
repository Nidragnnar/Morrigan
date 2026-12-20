"""Roteador: junta as regras de todas as habilidades e as executa pela prioridade."""

from morrigan.comandos import Comando
from morrigan.habilidades.base import Etapa, Habilidade, Regra

ACOES_DE_HOJE = (
    "abrir", "fechar", "pasta", "volume_subir", "volume_descer", "volume_definir",
    "mudo", "som", "midia_pausar", "midia_proxima", "midia_anterior", "hora", "data",
    "pesquisar", "youtube", "bloquear", "desligar", "reiniciar", "cancelar_desligar",
    "area_de_trabalho", "encerrar", "lembrete", "timer_restante", "timer_cancelar",
    "digitar", "print", "clima", "agendar", "lembretes_listar",
    "memorizar", "memoria_listar", "memoria_esquecer", "tocando", "spotify", "resumo",
    "focar", "janela", "alternar_janela", "calcular", "cotacao", "noticias",
    "repetir", "voz_ajuste", "diagnostico", "reiniciar_morrigan", "tecla",
    "timer", "soneca", "datas", "nao_perturbe", "versao",
    "ler_selecao", "traduzir", "resumir", "converter", "pomodoro", "modo_jogo",
    "memoria_corrigir", "memoria_pausar", "memoria_origem",  # E3 (memoria_origem: E2)
    "corvo",  # E5a
    "painel",  # E5b
    "primeiros_passos",  # primeiros passos
    "voz_aprender", "voz_esquecer", "voz_quem",  # voz do dono (0.5.1): na habilidade morrigan
    "computador",  # E5 (0.5.0)
    "rotina", "rotina_parar",  # E4 (0.5.0)
    "ver_tela",  # olhar a tela (0.5.2)
)


def _passos(*habs):
    from morrigan import habilidades
    return habilidades.passos_em_ordem(list(habs))


def test_ordem_por_prioridade():
    from morrigan.roteador import rotear
    tarde = Habilidade("b", ("b",), (Regra(20, lambda t, o: Comando("b")),))
    cedo = Habilidade("a", ("a",), (Regra(10, lambda t, o: Comando("a")),))
    assert rotear("qualquer coisa", _passos(tarde, cedo)) == Comando("a")


def test_etapa_transforma_para_as_seguintes():
    from morrigan.roteador import rotear
    vistos = []

    def olha(t, original):
        vistos.append(t)
        return None
    h = Habilidade("x", (), (Regra(60, olha), Etapa(65, lambda t: t.removeprefix("bom dia ")), Regra(70, olha)))
    assert rotear("Bom dia, abre o Chrome", _passos(h)) is None
    assert vistos == ["bom dia abre o chrome", "abre o chrome"]


def test_preparo_corta_cortesias_e_frase_vazia():
    from morrigan.roteador import rotear
    vistos = []
    h = Habilidade("x", (), (Regra(10, lambda t, o: vistos.append(t)),))
    assert rotear("Por favor presquisa bolo por favor", _passos(h)) is None
    assert vistos == ["pesquisa bolo"]
    assert rotear("?!", _passos(h)) is None and len(vistos) == 1


def test_regra_recebe_o_texto_original():
    from morrigan.roteador import rotear
    h = Habilidade("x", ("digitar",), (Regra(10, lambda t, o: Comando("digitar", o)),))
    assert rotear("Olá, Mundo!", _passos(h)) == Comando("digitar", "Olá, Mundo!")


def test_acoes_mesma_ordem():
    from morrigan import habilidades
    assert habilidades.acoes() == ACOES_DE_HOJE


def test_toda_acao_tem_uma_habilidade():
    from morrigan import habilidades
    donos = habilidades.por_acao()
    assert set(donos) == set(ACOES_DE_HOJE)


def test_comando_vem_da_regra_por_padrao():
    assert Comando("hora").origem == "regra"
