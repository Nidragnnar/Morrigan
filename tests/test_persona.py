"""Persona: escolhe a fala de cada evento conforme intensidade, hora, repetição e histórico."""

import random
import time
from datetime import datetime, timedelta

from morrigan.config import Config
from morrigan.habilidades.base import Evento
from morrigan.persona import Persona

FALAS = '''
[abrir.app]
dose = "normal"
base = ["Abrindo {nome}.", "{nome} aberto."]
comentario = ["{nome}. Tente não se perder em quarenta abas.", "{nome}, como pediu."]
afiada = ["{nome} de novo? Suas abas já pedem socorro."]
repetida = ["{nome} outra vez. Já está ficando íntimo."]
madrugada = ["{nome}. Ainda acordado?"]

[rara]
dose = "rara"
base = ["Feito.", "Pronto."]
comentario = ["Feito, como sempre."]

[nunca]
dose = "nunca"
base = ["Volume em {valor}.", "{valor} por cento."]
comentario = ["Isso não devia aparecer."]

[faltando]
base = ["{nome} aberto.", "Feito."]

[vazia]
base = []

[noticias]
dose = "normal"
comentario = ["Lá vai."]

[nome]
dose = "nunca"
base = ["Feito, {nome_usuario}.", "Feito."]
'''

COMENTARIOS = {"Chrome. Tente não se perder em quarenta abas.", "Chrome, como pediu.",
               "Chrome de novo? Suas abas já pedem socorro."}


class Relogio:
    def __init__(self, hora=15):
        self.agora = datetime(2026, 12, 1, hora, 0)

    def __call__(self):
        return self.agora

    def passar(self, minutos):
        self.agora += timedelta(minutes=minutos)


def _persona(tmp_path, intensidade="discreta", relogio=None, semente=1, texto=FALAS, aleatorio=None):
    arq = tmp_path / "falas.toml"
    arq.write_text(texto, encoding="utf-8")
    cfg = Config()
    cfg.personalidade = intensidade
    return Persona(cfg, relogio or Relogio(), aleatorio or random.Random(semente), arquivo=arq)


def _abrir():
    return Evento("abrir.app", "Abrindo Chrome.", {"nome": "Chrome"})


def _contar_comentarios(p, n=1000, relogio=None):
    total = 0
    for _ in range(n):
        if p.falar(_abrir()) in COMENTARIOS:
            total += 1
        p._comentarios_hoje.clear()  # só a chance interessa aqui
        if relogio:
            relogio.passar(30)  # sem repetição
    return total


def test_sobria_fala_o_padrao(tmp_path):
    p = _persona(tmp_path, "sobria")
    assert all(p.falar(_abrir()) == "Abrindo Chrome." for _ in range(50))


def test_texto_passa_direto(tmp_path):
    assert _persona(tmp_path).falar("Olá.") == "Olá."


def test_chave_ausente_fala_o_padrao(tmp_path):
    assert _persona(tmp_path).falar(Evento("nao.existe", "Igual a hoje.")) == "Igual a hoje."


def test_arquivo_quebrado_fala_o_padrao(tmp_path):
    p = _persona(tmp_path, texto="[abrir.app\nbase = [")
    assert p.falar(_abrir()) == "Abrindo Chrome."


def test_lista_vazia_fala_o_padrao(tmp_path):
    assert _persona(tmp_path).falar(Evento("vazia", "Padrão.")) == "Padrão."


def test_molde_sem_dado_e_descartado(tmp_path):
    p = _persona(tmp_path)
    assert {p.falar(Evento("faltando", "Padrão.")) for _ in range(30)} == {"Feito."}


def test_dose_normal_perto_de_um_quarto(tmp_path):
    r = Relogio()
    assert 180 <= _contar_comentarios(_persona(tmp_path, relogio=r), relogio=r) <= 320


def test_dose_rara(tmp_path):
    r = Relogio()
    p = _persona(tmp_path, relogio=r)
    n = 0
    for _ in range(1000):
        n += p.falar(Evento("rara", "Padrão.")) == "Feito, como sempre."
        p._comentarios_hoje.clear()  # só a chance interessa aqui
        r.passar(30)
    assert 40 <= n <= 160


def test_dose_nunca(tmp_path):
    p = _persona(tmp_path)
    falas = {p.falar(Evento("nunca", "Volume em 30 por cento.", {"valor": 30})) for _ in range(300)}
    assert "Isso não devia aparecer." not in falas


def test_afiada_dobra(tmp_path):
    r = Relogio()
    p = _persona(tmp_path, "afiada", relogio=r)
    n = 0
    for _ in range(1000):
        n += p.falar(_abrir()) in COMENTARIOS
        p._comentarios_hoje.clear()
        r.passar(30)
    assert 400 <= n <= 600


def test_direto_nunca_comenta(tmp_path):
    p = _persona(tmp_path)
    falas = {p.falar(Evento("abrir.app", "Abrindo Chrome.", {"nome": "Chrome"}, direto=True)) for _ in range(300)}
    assert not falas & COMENTARIOS


def test_madrugada_sem_comentario_e_variante_uma_vez(tmp_path):
    r = Relogio(hora=3)
    p = _persona(tmp_path, relogio=r)
    falas = []
    for _ in range(200):
        falas.append(p.falar(_abrir()))
        r.passar(0.1)
        p._vezes.clear()  # sem repetição
    assert falas.count("Chrome. Ainda acordado?") == 1
    assert not set(falas) & COMENTARIOS


def test_repeticao_comenta_uma_vez(tmp_path):
    r = Relogio()
    p = _persona(tmp_path, "sobria", relogio=r)
    p.cfg.personalidade = "discreta"
    falas = []
    for _ in range(5):
        falas.append(p.falar(_abrir()))
        r.passar(2)
    assert falas[2] == "Chrome outra vez. Já está ficando íntimo."
    assert "Chrome outra vez. Já está ficando íntimo." not in falas[3:]
    r.passar(11)
    for _ in range(3):
        ultima = p.falar(_abrir())
        r.passar(2)
    assert ultima == "Chrome outra vez. Já está ficando íntimo."


def test_nao_repete_frase_seguida(tmp_path):
    r = Relogio()
    p = _persona(tmp_path, relogio=r)
    falas = []
    for _ in range(200):
        falas.append(p.falar(Evento("nunca", "Volume em 30 por cento.", {"valor": 30})))
        r.passar(30)
    assert all(a != b for a, b in zip(falas, falas[1:]))


class SempreComenta(random.Random):
    def random(self):
        return 0.0


def test_comentario_nao_volta_no_dia(tmp_path):
    r = Relogio(hora=10)
    p = _persona(tmp_path, relogio=r, aleatorio=SempreComenta(1))
    falas = []
    for _ in range(6):
        falas.append(p.falar(_abrir()))
        r.passar(30)
    comentarios = [f for f in falas if f in COMENTARIOS]
    assert len(comentarios) == len(set(comentarios)) == 2  # discreta: 2 comentários, cada um uma vez
    r.passar(24 * 60)
    assert p.falar(_abrir()) in COMENTARIOS  # outro dia: pode de novo


def test_nome_no_maximo_um_em_cinco(tmp_path):
    r = Relogio()
    p = _persona(tmp_path, relogio=r)
    p.nome_usuario = lambda: "Nidra"
    falas = []
    for _ in range(100):
        falas.append(p.falar(Evento("nome", "Feito.")))
        r.passar(30)
    com_nome = [i for i, f in enumerate(falas) if "Nidra" in f]
    assert com_nome and all(b - a >= 5 for a, b in zip(com_nome, com_nome[1:]))


def test_nome_sem_memoria_nao_aparece(tmp_path):
    p = _persona(tmp_path)
    assert {p.falar(Evento("nome", "Feito.")) for _ in range(30)} == {"Feito."}


def test_conteudo_nunca_alterado(tmp_path):
    r = Relogio()
    p = _persona(tmp_path, relogio=r, aleatorio=SempreComenta(1))
    fala = p.falar(Evento("noticias", "Manchete A. Manchete B.", conteudo=True))
    assert fala == "Lá vai. Manchete A. Manchete B."
    r.passar(30)
    assert p.falar(Evento("noticias", "Manchete C.", conteudo=True)) == "Manchete C."  # comentário já usado hoje


def test_registrar_false_nao_conta_repeticao(tmp_path):
    r = Relogio()
    p = _persona(tmp_path, relogio=r)
    for _ in range(4):
        p.falar(_abrir(), registrar=False)
    assert p.falar(_abrir()) != "Chrome outra vez. Já está ficando íntimo."


def test_falar_rapido(tmp_path):
    p = _persona(tmp_path)
    t0 = time.perf_counter()
    for _ in range(10_000):
        p.falar(_abrir())
    assert time.perf_counter() - t0 < 1.0


def test_config_padrao_e_discreta(tmp_path, monkeypatch):
    monkeypatch.undo()  # sem o conftest: o padrão de verdade
    from morrigan.config import carregar
    assert Config().personalidade == "discreta"
    (tmp_path / "config.toml").write_text('[personalidade]\nintensidade = "afiada"\n', encoding="utf-8")
    assert carregar(tmp_path / "config.toml").personalidade == "afiada"


def test_fala_de_molde_comeca_com_maiuscula(tmp_path):
    p = _persona(tmp_path, texto='[x]\nbase = ["{termo} no YouTube."]\n')
    assert p.falar(Evento("x", "Procurando lofi no YouTube.", {"termo": "lofi"})) == "Lofi no YouTube."


# ----- correções da revisão -----

def test_arquivo_em_ansi_nao_derruba(tmp_path):
    arq = tmp_path / "falas.toml"
    arq.write_bytes('[abrir.app]\nbase = ["Já abri {nome}."]\n'.encode("cp1252"))
    cfg = Config()
    cfg.personalidade = "discreta"
    p = Persona(cfg, Relogio(), random.Random(1), arquivo=arq)
    assert p.falar(_abrir()) == "Abrindo Chrome."


def test_arquivo_com_bom_funciona(tmp_path):
    arq = tmp_path / "falas.toml"
    arq.write_bytes('[abrir.app]\nbase = ["Já abri {nome}."]\n'.encode("utf-8-sig"))
    cfg = Config()
    cfg.personalidade = "discreta"
    assert Persona(cfg, Relogio(), random.Random(1), arquivo=arq).falar(_abrir()) == "Já abri Chrome."


def test_dose_estranha_nao_derruba(tmp_path):
    p = _persona(tmp_path, texto='[abrir.app]\ndose = ["rara"]\nbase = ["{nome}."]\ncomentario = ["X."]\n')
    assert p.falar(_abrir()) in ("Abrindo Chrome.", "Chrome.")


def test_repeticao_e_do_mesmo_alvo(tmp_path):
    r = Relogio()
    p = _persona(tmp_path, relogio=r)
    falas = []
    for nome in ("Chrome", "Discord", "Calculadora"):
        falas.append(p.falar(Evento("abrir.app", f"Abrindo {nome}.", {"nome": nome})))
        r.passar(0.5)
    assert not any("outra vez" in f for f in falas)
