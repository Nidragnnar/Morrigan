"""Memória: guardar, corrigir, consultar (por assunto) e esquecer o que você conta para a Morrigan."""

from __future__ import annotations

import re

from ..comandos import Comando, _trecho_original
from ..memoria import resposta_troca
from ..texto import normalizar, segunda_pessoa
from .base import Contexto, Evento, Habilidade, Regra

# "o que você sabe sobre meu projeto" -> assunto da memória.
_ASSUNTO_FALADO = {
    "projeto": "projetos", "projetos": "projetos", "trabalho": "projetos",
    "preferencia": "preferencias", "preferencias": "preferencias", "gosto": "preferencias", "gostos": "preferencias",
    "rotina": "rotina", "dia a dia": "rotina",
    "pessoas": "pessoas", "familia": "pessoas", "amigos": "pessoas",
}
_NOME_ASSUNTO = {"voce": "sobre você", "preferencias": "preferências", "projetos": "de projetos",
                 "pessoas": "sobre pessoas", "rotina": "de rotina"}
_TITULO_ASSUNTO = {"voce": "Sobre você", "preferencias": "Sobre suas preferências", "projetos": "Sobre seus projetos",
                   "pessoas": "Sobre as pessoas", "rotina": "Sobre sua rotina"}


_DE_ONDE = r"(?:de onde (?:voce|vc) tirou|como (?:voce|vc) sabe|quem (?:te|lhe) (?:disse|falou|contou))"


def _memoria(t: str, original: str) -> Comando | None:
    # "de onde você tirou isso?" / "como você sabe que eu moro em Toledo?" ("como você sabe que horas são" não)
    if re.fullmatch(_DE_ONDE + r"(?: (?:isso|disso|essa|esse|aquilo|daquilo))?", t):
        return Comando("memoria_origem")
    m = re.fullmatch(_DE_ONDE + r" que ((?:eu|meu|minha|meus|minhas|o meu|a minha)\b.+)", t)
    if m:
        return Comando("memoria_origem", _trecho_original(original, m.group(1)))
    # Corrigir: "corrige: eu prefiro chá", "atualiza que ..." ("atualiza a página" é tecla).
    # Só fato pessoal ("eu/meu/minha..."): "corrige o texto" e "atualiza que horas são" não são memória.
    m = re.match(r"^(?:corri[gj]\w*|atualiz\w*)(?: que)?\s+((?:eu|meu|minha|meus|minhas|o meu|a minha)\b.+)$", t)
    if m:
        return Comando("memoria_corrigir", _trecho_original(original, m.group(1)))
    # "esquece isso" / "esquece o que eu acabei de falar": a última lembrança + a conversa recente.
    if re.fullmatch(r"esquec\w* (?:isso|o que eu (?:acabei de|te) (?:falar|dizer|disse|contar|contei|falei))", t):
        return Comando("memoria_esquecer", "ultima")
    if re.fullmatch(r"(?:nao guard\w* nada(?: por hoje| hoje)?|para de sugerir|pare de sugerir)", t):
        return Comando("memoria_pausar", valor=1)
    if re.fullmatch(r"(?:pode )?volt\w* a sugerir", t):
        return Comando("memoria_pausar", valor=0)
    # "lembra que eu ...", "meu nome é ...", "o que você sabe sobre mim", "esquece que ...".
    # "lembra que" às vezes sai "lembrei que" no reconhecimento.
    m = re.match(r"^(?:lembr(?:a|e|ei)|guard[ae]|anot[ae]|grav[ae]|memoriz[ae])(?: (?:se|ai|isso))?\s+(?:que|isso|disso)\s+(.+)$", t)
    if m:
        return Comando("memorizar", _trecho_original(original, m.group(1)))
    m = re.match(r"^(?:o )?meu nome (?:e|eh)\s+(.+)$", t)
    if m:
        return Comando("memorizar", "Meu nome é " + _trecho_original(original, m.group(1)))
    if re.search(r"\bo que (?:voce|vc) (?:sabe|lembra|guardou) (?:sobre|de) mim\b|\bo que (?:voce|vc) sabe de mim\b", t):
        return Comando("memoria_listar")
    # Só com possessivo ("meu gato"): "o que você sabe sobre buracos negros" é pergunta para o cérebro.
    m = re.search(r"\bo que (?:voce|vc) (?:sabe|lembra) (?:sobre|de|do|da) (?:o |a |os |as )?(?:meu|minha|meus|minhas) (.+)$", t)
    if m:
        termo = m.group(1).strip()
        assunto = _ASSUNTO_FALADO.get(termo)
        return Comando("memoria_listar", assunto or "busca:" + _trecho_original(original, termo))
    m = re.match(r"^esquec\w*\s+(?:(tudo)(?: (?:sobre|de) mim)?|(?:que|o que|isso de|sobre)\s+(.+))$", t)
    if m:
        return Comando("memoria_esquecer", "tudo" if m.group(1) else _trecho_original(original, m.group(2)))
    return None


def _listar(c: Comando, ctx: Contexto) -> Evento:
    mem = ctx.memoria
    if c.alvo.startswith("busca:") or c.alvo in _TITULO_ASSUNTO:
        if c.alvo.startswith("busca:"):
            fatos, titulo = mem.buscar(c.alvo[6:]), "Sobre isso"
        else:
            fatos, titulo = mem.por_assunto(c.alvo), _TITULO_ASSUNTO[c.alvo]
        if not fatos:
            return Evento("memoria.nao_achou", "Não sei nada sobre isso ainda.", direto=True)
        return Evento("memoria.assunto", f"{titulo}: " + "; ".join(fatos[:8]) + "."
                      + (f" E mais {len(fatos) - 8}." if len(fatos) > 8 else ""), conteudo=True)
    fatos = mem.textos()
    if not fatos:
        return Evento("memoria.vazia", "Ainda não sei nada sobre você. Diga, por exemplo: lembra que eu gosto de café.")
    if len(fatos) <= 8:
        return Evento("memoria.lista", "Eu sei que: " + "; ".join(fatos) + ".", conteudo=True)
    partes = [f"{n} {_NOME_ASSUNTO[a]}" for a, n in mem.contagem().items() if n]
    return Evento("memoria.resumo", f"Sei {len(fatos)} coisas: " + ", ".join(partes) + ". Quer ouvir algum assunto?",
                  conteudo=True)


def _data(iso: str) -> str:
    return f"{iso[8:10]}/{iso[5:7]}" if len(iso) >= 10 else "algum dia"


def _de_onde(f: dict) -> str:
    """Frase da origem de uma lembrança."""
    o = f.get("origem") or {}
    data, frase = _data(o.get("quando") or f.get("quando", "")), o.get("frase", "")
    via = o.get("via", "antes")
    if via == "voz":
        return f"você me disse por voz em {data}: '{frase}'" if frase else f"você me pediu para guardar em {data}"
    if via == "sugestao":
        return (f"você me contou numa conversa em {data} ('{frase}') e aceitou guardar" if frase
                else f"você me contou numa conversa em {data} e aceitou guardar")
    if via == "painel":
        return f"você escreveu no painel em {data}"
    if via == "correcao":
        return f"você corrigiu em {data}" + (f": '{frase}'" if frase else "")
    return f"está guardado desde {data}; é de antes de eu anotar de onde vem cada coisa"


def _origem(c: Comando, ctx: Contexto) -> Evento:
    if c.alvo:
        f = ctx.memoria.achar(c.alvo)
        if f is None:
            return Evento("memoria.origem_nada", "Isso não está na minha memória. Se eu disse, foi conhecimento geral "
                          "ou a nossa conversa de agora.", direto=True)
        usadas = [f]
    else:
        usadas = ctx.memoria.usadas_na_resposta()[:2]
        if not usadas:
            return Evento("memoria.origem_nada", "Isso não veio da minha memória: é conhecimento geral e pode estar "
                          "errado.", direto=True)
    partes = [f"{f['texto']}: {_de_onde(f)}" for f in usadas]
    return Evento("memoria.origem", ". ".join(p[:1].upper() + p[1:] for p in partes) + ".", conteudo=True)


def _guardar(c: Comando, ctx: Contexto) -> Evento:
    """Pela voz: com contradição, pergunta se troca ou guarda as duas (nunca as duas sem perguntar)."""
    origem = {"via": "voz", "frase": getattr(ctx.nucleo, "frase_atual", "") or ""}
    if ctx.memoria.tem_igual(c.alvo):
        return Evento("memoria.ja_sabia", "Isso eu já sabia.")
    antigo = ctx.memoria.conflito(c.alvo)
    if antigo is not None:
        novo = c.alvo.strip().rstrip(".")
        escolha = resposta_troca(ctx.perguntar(f"Antes você disse que {segunda_pessoa(antigo)}. Troco por: "
                                               f"{segunda_pessoa(novo)}, ou guardo as duas?"))
        if escolha == "trocar":
            ctx.memoria.substituir(antigo, novo, via="voz", frase=origem["frase"])
            return Evento("memoria.trocou", "Pronto, troquei.")
        if escolha != "duas":
            return Evento("memoria.mantida", "Tudo bem, deixei como estava.", direto=True)
    if not ctx.memoria.adicionar(c.alvo, origem=origem):
        return Evento("memoria.ja_sabia", "Isso eu já sabia.")
    ultima = ctx.memoria.listar()[-1:]
    if ultima and ultima[0]["tipo"] == "temporaria":
        d = ultima[0]["validade"]
        return Evento("memoria.temporaria", f"Pode deixar, vou lembrar até {d[8:10]}/{d[5:7]}.")
    if ctx.memoria.removido_por_limite:
        return Evento("memoria.cheia", "Pode deixar, vou lembrar. Minha memória encheu; esqueci a mais antiga: "
                      f"{ctx.memoria.removido_por_limite}.", conteudo=True)
    nome = ctx.memoria.nome()
    if normalizar(c.alvo).startswith("meu nome e") and nome:
        return Evento("memoria.nome", f"Prazer, {nome}. Vou lembrar.")
    return Evento("memoria.guardou", "Pode deixar, vou lembrar.")


def _corrigir(c: Comando, ctx: Contexto) -> Evento:
    novo = c.alvo.strip().rstrip(".")
    novo = novo[:1].upper() + novo[1:]
    antigo = ctx.memoria.candidata(novo)
    if antigo is None:  # nada parecido: guardar como novo também precisa de um "sim"
        if not ctx.confirmar(f"Não achei nada parecido. Guardo que {segunda_pessoa(novo)}?"):
            return Evento("memoria.mantida", "Tudo bem, deixei como estava.", direto=True)
        ctx.memoria.adicionar(novo, origem={"via": "correcao", "frase": getattr(ctx.nucleo, "frase_atual", "")})
        return Evento("memoria.novo", "Guardei como novo.")
    if not ctx.confirmar(f"Troco '{antigo}' por '{novo}'?"):
        return Evento("memoria.mantida", "Tudo bem, deixei como estava.", direto=True)
    ctx.memoria.substituir(antigo, novo, via="correcao", frase=getattr(ctx.nucleo, "frase_atual", "") or "")
    return Evento("memoria.corrigiu", "Corrigido.")


def _esquecer_ultima(ctx: Contexto) -> Evento:
    ultima = ctx.memoria.esquecer_ultima()
    cerebro = getattr(ctx.nucleo, "cerebro", None)
    if cerebro is not None:
        cerebro.limpar_conversa()  # o que você disse também sai do disco
    registro = getattr(ctx.nucleo, "registro", None)
    if registro is not None:
        registro.limpar_trocas()  # e das conversas do painel
    historico = getattr(ctx.nucleo, "historico", None)
    if historico is not None and getattr(ctx.cfg, "historico_gravar", True):  # sem gravar, a última linha é outra troca
        historico.esquecer_ultima()  # e a última troca do histórico (se tiver menos de 30 min)
    if ultima:
        return Evento("memoria.esqueceu_ultima", f"Esqueci: {ultima}.", conteudo=True)
    if cerebro is not None:
        return Evento("memoria.nada_recente", "Não guardei nada agora há pouco, mas apaguei a nossa conversa recente.",
                      direto=True)
    return Evento("memoria.nada_recente", "Não guardei nada agora há pouco.", direto=True)


def executar(c: Comando, ctx: Contexto) -> Evento | str:
    if c.acao == "memorizar":
        return _guardar(c, ctx)
    if c.acao == "memoria_origem":
        return _origem(c, ctx)
    if c.acao == "memoria_listar":
        return _listar(c, ctx)
    if c.acao == "memoria_corrigir":
        return _corrigir(c, ctx)
    if c.acao == "memoria_pausar":
        ctx.memoria.pausar(1 if c.valor else 0)
        if c.valor:
            return Evento("memoria.pausada", "Certo, sem sugestões até amanhã.")
        return Evento("memoria.retomada", "Certo, volto a sugerir.")
    if c.alvo == "ultima":
        return _esquecer_ultima(ctx)
    # memoria_esquecer ("tudo" já foi confirmado pela segurança)
    fora = ctx.memoria.esquecer(c.alvo)
    if not fora:
        return Evento("memoria.nao_achou", "Não achei isso na minha memória.", direto=True)
    if len(fora) == 1:
        return Evento("memoria.esqueceu", "Esqueci.")
    return Evento("memoria.esqueceu", f"Esqueci {len(fora)} coisas.", conteudo=True)  # a contagem fica


ACOES = ("memorizar", "memoria_listar", "memoria_esquecer", "memoria_corrigir", "memoria_pausar", "memoria_origem")
REGRAS = (Regra(70, _memoria),)
HABILIDADE = Habilidade("memoria", ACOES, REGRAS, executar)
