"""Computador: como está o PC, por que está lento, o que consome, se está pronto para jogar, qual modelo.

Só lê (maquina.py) e fala números reais; o que não leu fica de fora. Temperatura: diz que não sabe."""

from __future__ import annotations

import re

from .. import maquina
from ..comandos import Comando
from ..texto import normalizar
from ..maquina import Retrato, pct, tamanho
from .base import Contexto, Evento, Habilidade, Regra

# Regras do "por que está lento" e do "pronto para jogar".
RAM_CHEIA = 90.0
DISCO_POUCO = 0.10           # menos que isso livre (e menos de 20 GB): avisa no resumo
DISCO_POUCO_BYTES = 20 * 2**30
DISCO_CHEIO_BYTES = 10 * 2**30  # disco do Windows com menos que isso livre: deixa lento (atualização, memória virtual)
PLACA_CHEIA = 0.95
JOGAR_RAM = 80.0
JOGAR_PROCESSADOR = 50.0
JOGAR_PLACA_LIVRE = 2 * 2**30

TEMPERATURA = ("Não sei a temperatura: o Windows não informa isso sem o programa do fabricante "
               "da placa-mãe ou da placa de vídeo.")

_PC = r"(?:o |a |meu |minha |o meu |a minha )?(?:pc|computador|notebook|note|maquina)"
_ESTA = r"(?:esta ficando|ta ficando|esta|ta|anda|fica|ficou)"
_LENTO = r"(?:muito |tao |meio )?(?:lent[oa]|travando|pesad[oa]|devagar|engasgando)"
_USANDO = r"(?:consumindo|usando|ocupando|gastando|comendo|pesando n[ao])(?: mais)?"
_QUEM = r"(?:o que|quem|qual programa|que programa)"
_OUTRO = r"(?! d[oa] (?:celular|telefone|fone|tablet|cartao|pendrive|video ?game|console))"


def _pergunta(t: str, original: str) -> Comando | None:
    if re.match(r"(?:me )?lembr|anot|pesquis|procur|busc|abr[ea]|digit|escrev", t):
        return None  # "me lembra de ver como está o PC", "pesquisa por que o PC fica lento"
    if re.search(r"\btemperatura (?:ideal )?(?:d[oa]s? )?(?:meu |minha |o |a )?"
                 r"(?:processador|cpu|pc|computador|notebook|maquina|placa|gpu)\b"
                 rf"|\b(?:processador|cpu|{_PC}|placa(?: de video)?|gpu) {_ESTA} (?:muito |tao )?quente\b"
                 r"|\bquantos graus\b.*\b(?:processador|cpu|pc|computador|placa)\b", t):
        return Comando("computador", "temperatura")
    if re.search(rf"\b{_QUEM} {_ESTA} {_USANDO} (?:a |minha |a minha |toda a )?(?:memoria|ram)\b{_OUTRO}"
                 r"|\bquant[oa] (?:de )?(?:memoria|ram) (?:esta|ta) (?:em uso|sendo usad)", t):
        return Comando("computador", "memoria")
    if re.search(rf"\b{_QUEM} {_ESTA} {_USANDO} (?:o |a |meu |minha |o meu |a minha )?(?:processador|cpu)\b", t):
        return Comando("computador", "processador")
    if re.search(rf"\bpor ?que {_PC} ?(?:{_ESTA} {_LENTO}|trava\w*|engasga\w*)\b"
                 rf"|\b{_PC} (?:{_ESTA} {_LENTO}|travou|trava|engasgou)\b"
                 rf"|\bo que {_ESTA} (?:deixando|travando|pesando) {_PC}", t):
        return Comando("computador", "lento")
    if re.search(r"\bpronto (?:pra|para) (?:jogar|um jogo|rodar (?:um )?jogo)\b"
                 r"|^(?:da|e possivel|posso) (?:pra |para )?jogar(?: agora)?$", t):
        return Comando("computador", "jogar")
    if re.search(r"\b(?:qual|que) (?:e )?(?:o )?(?:modelo|cerebro)\b(?! d[eoa] )"
                 r".*\b(?:voce|vc)\b.*\b(?:usando|usa|rodando|roda)\b", t):
        return Comando("computador", "modelo")
    if re.search(r"\bquant[oa] (?:de )?espaco\b|\bespaco (?:livre|no disco|em disco)\b"
                 r"|\b(?:o )?disco (?:esta|ta) (?:cheio|lotado)\b", t):
        return Comando("computador", "disco")
    if re.search(rf"\bcomo {_ESTA} {_PC}\b|\b(?:estado|status|situacao|desempenho) d[oa] {_PC}\b"
                 rf"|\b(?:ta|esta) tudo (?:bem|certo|ok) com {_PC}\b", t):
        return Comando("computador", "resumo")
    return None


# ---------- Frases ----------

def _quem(nome: str) -> str:
    return "eu mesma" if nome == "eu" else nome


def _livres(b: float) -> str:
    t = tamanho(b)
    return f"{t} {'livre' if t.endswith('giga') else 'livres'}"


def _ram(r: Retrato) -> str:
    return f"memória em {pct(r.ram_pct)}, {tamanho(r.ram_usada)} de {tamanho(r.ram_total)}"


def _placa_livre(r: Retrato) -> float | None:
    if not r.placa_total or r.placa_usada is None or r.placa_usada > r.placa_total:
        return None  # usado maior que o total: os dois vieram de placas diferentes, não dá para afirmar nada
    return r.placa_total - r.placa_usada


def _disco_do_windows_cheio(r: Retrato):
    for d in r.discos:
        if d.sistema and d.total and d.livre < DISCO_CHEIO_BYTES:
            return d
    return None


def _na_placa(r: Retrato) -> int:
    """Quanto do cérebro está na placa, pelo Ollama; o Windows só desmente quando não mostra quase nada
    (o Ollama às vezes lista um modelo cujo processo já saiu). O tamanho do Ollama inclui folga, então
    a medida do Windows não serve para afirmar uma divisão."""
    if r.cerebro is None:
        return 0
    if r.cerebro_na_placa is not None and r.cerebro_na_placa < 0.1 * r.cerebro.na_placa:
        return 0
    return r.cerebro.na_placa


def _modo_jogo(r: Retrato) -> str:
    if _na_placa(r) > 0:
        return (f"Meu cérebro ocupa {tamanho(_na_placa(r))} da placa; "
                "se o jogo precisar, diga \"modo jogo\" que eu libero.")
    return ""


def _frase(t: str) -> str:
    return t[:1].upper() + t[1:]


def causas(r: Retrato) -> list[str]:
    """O que pode estar deixando o PC lento, cada uma com o programa que mais pesa nela."""
    lista = []
    if r.ram_pct is not None and r.ram_pct > RAM_CHEIA:
        c = f"a memória está quase cheia ({pct(r.ram_pct)})"
        if r.memoria_top:
            c += f"; quem mais usa: {_quem(r.memoria_top[0][0])}, com {tamanho(r.memoria_top[0][1])}"
        lista.append(c)
    if r.processador_alto:
        c = f"o processador está acima de {pct(maquina.PROCESSADOR_ALTO)} há alguns segundos"
        if r.processador_top:
            c += f"; quem mais usa: {_quem(r.processador_top[0][0])}, com {pct(r.processador_top[0][1])}"
        lista.append(c)
    d = _disco_do_windows_cheio(r)
    if d:
        lista.append(f"o disco do Windows ({d.letra[0]}) tem só {_livres(d.livre)}")
    if _placa_livre(r) is not None and r.placa_usada > PLACA_CHEIA * r.placa_total:
        c = "a memória da placa de vídeo está cheia"
        if r.placa_top:
            nome, b = r.placa_top[0]
            c += f"; quem mais usa: {_quem(nome)}, com {tamanho(b)}"
            if nome == "meu cérebro":
                c += ". Se for jogar, diga \"modo jogo\" que eu libero a placa"
        lista.append(c)
    return lista


def resumo(r: Retrato, abertura: str = "Agora") -> str:
    partes = []
    if r.processador is not None:
        partes.append(f"processador em {pct(r.processador)}")
    if r.ram_pct is not None:
        partes.append(_ram(r))
    if _placa_livre(r) is not None:
        partes.append(f"placa de vídeo com {tamanho(r.placa_usada)} de {tamanho(r.placa_total)} ocupados")
    if not partes:
        return "Não consegui ler os dados do computador agora."
    frases = [f"{abertura}: " + ", ".join(partes) + "."]
    cheio = _disco_do_windows_cheio(r)  # esse já entra como causa: não repete
    for d in r.discos:
        if d.total and d.livre < DISCO_POUCO * d.total and d.livre < DISCO_POUCO_BYTES and d is not cheio:
            frases.append(f"O disco {d.letra[0]} tem só {_livres(d.livre)}.")
    c = causas(r)
    frases.append(_frase(f"está pesado: {c[0]}.") if c else "Nada pesando agora.")
    if r.mudo:
        frases.append("O som está no mudo.")
    return " ".join(frases)


def lento(r: Retrato) -> str:
    c = causas(r)
    if c:
        return f"O que está pesando: {c[0]}." + "".join(f" Também: {x}." for x in c[1:])
    numeros = []
    if r.processador is not None:
        numeros.append(f"processador em {pct(r.processador)}")
    if r.ram_pct is not None:
        numeros.append(f"memória em {pct(r.ram_pct)}")
    agora = f": {' e '.join(numeros)}" if numeros else ""
    return f"Não achei nada pesando agora{agora}. Se travar de novo, me pergunte na hora."


def consumo(r: Retrato, o_que: str) -> str:
    if o_que == "processador":
        if r.processador is None:
            return "Ainda estou medindo o processador. Pergunte de novo em alguns segundos."
        if not r.processador_top:
            return f"Nenhum programa está pesando no processador agora: {pct(r.processador)} no total."
        lista = "; ".join(f"{_quem(n)}, {pct(v)}" for n, v in r.processador_top[:3])
        return f"Quem mais usa o processador: {lista}. No total, {pct(r.processador)}."
    if not r.memoria_top:
        return "Não consegui ler a memória dos programas agora."
    lista = "; ".join(f"{_quem(n)}, {tamanho(b)}" for n, b in r.memoria_top[:3])
    total = f" No total, {pct(r.ram_pct)} em uso." if r.ram_pct is not None else ""
    return f"Quem mais usa memória: {lista}.{total}"


def jogar(r: Retrato) -> str:
    contra, livre = [], _placa_livre(r)
    if r.ram_pct is not None and r.ram_pct >= JOGAR_RAM:
        contra.append(f"a memória está em {pct(r.ram_pct)}")
    if r.processador_medio is not None and r.processador_medio >= JOGAR_PROCESSADOR:
        contra.append(f"o processador está em {pct(r.processador_medio)}")
    if livre is not None and livre < JOGAR_PLACA_LIVRE:
        contra.append(f"a placa de vídeo tem só {_livres(livre)}")
    d = _disco_do_windows_cheio(r)
    if d:
        contra.append(f"o disco do Windows ({d.letra[0]}) tem só {_livres(d.livre)}")
    nota = _modo_jogo(r)
    if contra:
        texto = "Ainda não está ideal: " + "; ".join(contra) + "."
    elif r.processador_medio is None or r.ram_pct is None:
        return "Não consegui medir tudo agora. Pergunte de novo em alguns segundos."
    else:
        numeros = []
        if r.processador_medio is not None:
            numeros.append(f"processador em {pct(r.processador_medio)}")
        if r.ram_pct is not None:
            numeros.append(f"memória em {pct(r.ram_pct)}")
        if livre is not None:
            numeros.append(f"{_livres(livre)} na placa de vídeo")
        texto = "Está pronto: " + (", ".join(numeros[:-1]) + " e " + numeros[-1] if len(numeros) > 1 else numeros[0]) + "."
    return f"{texto} {nota}".strip()


def modelo(r: Retrato, explicacao: str) -> str:
    if r.ollama is False:
        return "O Ollama não está respondendo, então estou sem cérebro agora."
    c = r.cerebro
    if c is None and r.ollama is None:
        return f"Não consegui perguntar ao Ollama qual modelo está carregado; o configurado é o {explicacao}."
    if c is None:
        return f"Estou configurada para o {explicacao}, mas ele não está carregado agora; carrega quando eu precisar."
    na = _na_placa(r)
    if c.na_placa > 0 and na < 0.1 * c.na_placa:
        return f"O Ollama diz que o {explicacao} está carregado, mas o Windows não mostra ele na placa de vídeo agora."
    base = f"Estou usando o {explicacao}, com {tamanho(c.tamanho)}"
    if na >= 0.95 * c.tamanho:
        return base + ", todo na placa de vídeo."
    if na > 0:
        return base + f": {tamanho(na)} na placa de vídeo e o resto na memória comum."
    return base + ", no processador."


def disco(r: Retrato) -> str:
    if not r.discos:
        return "Não consegui ler os discos agora."
    return " ".join(f"Disco {d.letra[0]}: {_livres(d.livre)} de {tamanho(d.total)}." for d in r.discos)


# ---------- Execução ----------

def retrato(ctx: Contexto) -> Retrato:
    n = ctx.nucleo
    cerebro = getattr(n, "cerebro", None)
    modelo_dela = getattr(cerebro, "modelo", "")
    return maquina.retratar(getattr(n, "maquina", None), getattr(cerebro, "http", None),
                            modelo_dela if isinstance(modelo_dela, str) else "")


def _explicacao(ctx: Contexto) -> str:
    """Nome do cérebro em uso, sem o motivo ("porque você está jogando"): onde ele está vem dos números."""
    n = ctx.nucleo
    if getattr(n, "jogo", None):
        return n.jogo.explicar().split(",")[0].replace(" só no processador", "")
    return getattr(getattr(n, "cerebro", None), "modelo", "") or getattr(ctx.cfg, "ollama_modelo", "") or "modelo do config"


def executar(c: Comando, ctx: Contexto) -> Evento | str:
    alvo = normalizar(c.alvo or "")  # o cérebro pode mandar "Memória"
    if alvo == "temperatura":
        return Evento("computador.temperatura", TEMPERATURA, direto=True)
    r = retrato(ctx)
    texto = {"lento": lambda: lento(r), "memoria": lambda: consumo(r, "memoria"),
             "processador": lambda: consumo(r, "processador"), "jogar": lambda: jogar(r),
             "modelo": lambda: modelo(r, _explicacao(ctx)), "disco": lambda: disco(r)}.get(alvo, lambda: resumo(r))()
    return Evento(f"computador.{alvo if alvo in ALVOS else 'resumo'}", texto, conteudo=True)


ALVOS = ("resumo", "lento", "memoria", "processador", "jogar", "modelo", "temperatura", "disco")
ACOES = ("computador",)
REGRAS = (Regra(145, _pergunta),)
HABILIDADE = Habilidade("computador", ACOES, REGRAS, executar)
