"""O arquivo de falas (morrigan/falas.toml) bate com os eventos que as habilidades produzem."""

import re
from pathlib import Path

from morrigan.persona import ARQUIVO, _campos, carregar_falas

# Chave do evento -> dados que ele traz (nome_usuario vale para todas, vem da memória).
DADOS_POR_CHAVE = {
    "abrir.app": {"nome"}, "abrir.site": {"nome"}, "abrir.pesquisando": {"nome"}, "abrir.nao_achou": {"nome"},
    "fechar.ok": {"nome"}, "fechar.nao_aberto": {"nome"}, "pasta.abrindo": set(),
    "pesquisa.google": {"termo"}, "pesquisa.youtube": {"termo"},
    "focar.abrindo": {"nome"}, "focar.nao_achou": {"nome"},
    "volume.definido": {"valor"}, "som.voltou": set(), "spotify.busca": {"termo"}, "musica.tocando": set(),
    "tempo.hora": set(), "tempo.data": set(), "timer.iniciado": {"duracao"},
    "timer.nomeado": {"duracao", "nome"}, "resultado.falha": set(),
    "lembrete.relativo": {"duracao"}, "lembrete.agendado": {"quando"}, "alarme.agendado": {"quando"},
    "soneca.ok": {"duracao"}, "soneca.sem_aviso": set(), "lembretes.lista": set(), "lembretes.vazio": set(),
    "cancelar.ok": set(), "cancelar.nada": set(), "timer.restante": set(), "timer.nenhum": set(),
    "pomodoro.inicio": set(), "datas.resposta": set(), "datas.invalida": set(),
    "memoria.guardou": set(), "memoria.ja_sabia": set(), "memoria.nome": set(), "memoria.lista": set(),
    "memoria.vazia": set(), "memoria.esqueceu": set(), "memoria.nao_achou": set(),
    "memoria.cheia": set(), "memoria.assunto": set(), "memoria.resumo": set(), "memoria.novo": set(),
    "memoria.mantida": set(), "memoria.corrigiu": set(), "memoria.esqueceu_ultima": set(),
    "memoria.nada_recente": set(), "memoria.pausada": set(), "memoria.retomada": set(),
    "memoria.trocou": set(), "memoria.origem": set(), "memoria.origem_nada": set(), "memoria.temporaria": set(),  # E2
    "info.resumo": set(), "info.clima": set(), "info.cotacao": set(), "info.noticias": set(),
    "info.sem_internet": set(), "contas.resultado": set(), "contas.sem_internet": set(),
    "selecao.vazia": set(), "selecao.sem_cerebro": set(), "selecao.lida": set(), "selecao.traduzida": set(),
    "selecao.resumida": set(), "print.ok": set(), "energia.agendado": {"verbo"}, "energia.cancelado": set(),
    "energia.nada": set(), "morrigan.versao": set(), "voz.ajustada": set(), "jogo.ligado": set(),
    "jogo.desligado": set(), "silencio.ligado": set(), "silencio.desligado": set(), "morrigan.erro": set(),
    "morrigan.pronta": set(), "cerebro.ausente": set(), "aviso": set(),
    "corvo.escondido": set(), "corvo.mostrado": set(), "painel.aberto": set(),
    "voz_dono.nada": set(), "voz_dono.esqueceu": set(), "voz_dono.quem": set(), "voz_dono.curta": set(),
    "voz_dono.desligada": set(), "tela.vista": set(),
    "computador.resumo": set(), "computador.lento": set(), "computador.memoria": set(),  # E5
    "computador.processador": set(), "computador.jogar": set(), "computador.modelo": set(),
    "computador.temperatura": set(), "computador.disco": set(),
}
LISTAS = ("base", "comentario", "afiada", "repetida", "madrugada")


def test_arquivo_carrega():
    assert carregar_falas(ARQUIVO) or ARQUIVO.read_text(encoding="utf-8").strip()


def test_falas_validas():
    for chave, regras in carregar_falas(ARQUIVO).items():
        assert regras.get("dose", "normal") in ("nunca", "rara", "normal"), chave
        for lista in LISTAS:
            for fala in regras.get(lista, []):
                assert isinstance(fala, str) and 0 < len(fala) <= 120, (chave, fala)
        assert set(regras) <= {"dose", *LISTAS}, (chave, set(regras))


def test_moldes_so_usam_dados_conhecidos():
    for chave, regras in carregar_falas(ARQUIVO).items():
        for lista in LISTAS:
            for fala in regras.get(lista, []):
                assert _campos(fala) <= DADOS_POR_CHAVE[chave] | {"nome_usuario"}, (chave, fala)


def test_toda_fala_tem_dono():
    assert set(carregar_falas(ARQUIVO)) <= set(DADOS_POR_CHAVE)


def test_chaves_das_habilidades_conhecidas():
    pasta = Path(__file__).resolve().parent.parent / "morrigan"
    usadas = set()
    for arq in [*pasta.glob("habilidades/*.py"), pasta / "app.py"]:
        usadas |= set(re.findall(r'Evento\(\s*"([\w.]+)"', arq.read_text(encoding="utf-8")))
    assert usadas <= set(DADOS_POR_CHAVE), usadas - set(DADOS_POR_CHAVE)
