"""Primeiros passos: na primeira abertura ela testa o microfone e ensina 4 pedidos.

Roda se não há a marca (primeiros_passos.json) nem dado de uso (quem só atualizou não vê).
Textos fixos: são instruções e precisam sair sempre iguais (não passam pela persona)."""

from __future__ import annotations

import json
import logging
import re
import time
from pathlib import Path

from .comandos import remover_ativacao
from .texto import normalizar

log = logging.getLogger(__name__)

ARQUIVO = "primeiros_passos.json"
DADOS = ("memoria.json", "historico.jsonl", "lembretes.json", "conversa.json")
TENTATIVAS = 3          # aberturas sem ouvir nada até desistir
ESCUTA = 15             # segundos para responder ao teste
ESPERA_ATALHO = 30      # segundos para apertar o atalho

_PULAR = re.compile(r"(?:pula\w*|agora nao|depois|mais tarde|nao quero|nao precisa|deixa pra (?:la|depois))(?: .*)?")
_EXEMPLOS = ("põe um timer de 5 minutos", "me lembra de beber água daqui a uma hora", "abre o Chrome")


class PrimeirosPassos:
    def __init__(self, nucleo, pasta: Path) -> None:
        self.n = nucleo
        self.pasta = Path(pasta)
        self.arquivo = self.pasta / ARQUIVO
        self.rodando = False  # o guia está acontecendo agora
        self.esperando_atalho = False  # falando a instrução no modo atalho

    # ----- a marca -----

    def _ler(self) -> dict:
        try:
            d = json.loads(self.arquivo.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {"feito": False, "tentativas": 0}
        if (not isinstance(d, dict) or not isinstance(d.get("feito"), bool)
                or type(d.get("tentativas", 0)) is not int):
            return {"feito": False, "tentativas": 0}  # quebrada: conta como nova
        return {"feito": d["feito"], "tentativas": max(0, d.get("tentativas", 0))}

    def _gravar(self, feito: bool, tentativas: int) -> None:
        tmp = self.arquivo.with_name(ARQUIVO + ".tmp")
        try:
            tmp.write_text(json.dumps({"feito": feito, "tentativas": tentativas}), encoding="utf-8")
            tmp.replace(self.arquivo)
        except OSError as e:
            log.warning("primeiros passos: não gravei a marca (%s)", e)

    def precisa(self) -> bool:
        if self._ler()["feito"]:
            return False
        if any((self.pasta / nome).exists() for nome in DADOS):
            self._gravar(True, 0)  # já usava (atualizou): nunca mostra
            return False
        return True

    # ----- a conversa -----

    def _escutar(self) -> str | None:
        """O que ouviu no teste. None: nada (silêncio, atalho não apertado ou ela vai fechar)."""
        n = self.n
        from .ouvido import alucinacao

        def inventado(texto: str) -> bool:
            # O áudio do último reconhecimento decide: "obrigado" com voz é você, sem voz é invenção.
            return alucinacao(texto, getattr(n.ouvido, "sem_fala", None))
        dito = n._pegar_interrupcao()  # respondeu por cima da instrução (o eco dela não conta)
        if dito and not inventado(dito):  # ruído que virou "Obrigado.": escuta de verdade
            return dito
        if n.cfg.modo == "atalho":
            fim = time.monotonic() + ESPERA_ATALHO
            self.esperando_atalho = False
            while not n.pedido_atalho:  # timer ou painel acordando o laço não contam como silêncio
                resta = fim - time.monotonic()
                if n.sair or resta <= 0:
                    return None
                n.acordar.clear()
                if not n.acordar.wait(resta):
                    return None
            n.pedido_atalho = False
        if n.sair:
            return None
        n.mic.limpar()
        n.bipe()
        dito = n._ouvir(ESCUTA)
        n.pedido_atalho = False  # atalho apertado durante esta escuta já foi atendido por ela
        if not dito.strip() or inventado(dito):  # "Obrigado." inventado no ruído não é você
            return None
        chamou, resto = remover_ativacao(dito, n.cfg.palavras_ativacao)
        return resto if resto else ("" if chamou else dito)

    def rodar(self) -> None:
        if self.rodando:  # "o que você sabe fazer" como resposta ao teste: não começa outro guia
            return
        self.rodando = True
        try:
            self._conversa()
        finally:
            self.rodando = self.esperando_atalho = False

    def _conversa(self) -> None:
        n = self.n
        marca = self._ler()
        atalho = n.cfg.modo == "atalho"
        if atalho:
            pedido = f"Aperte {n.cfg.atalho.upper()}, espere o bipe e diga: que horas são?"
        else:
            pedido = "Quando ouvir o bipe, diga: Morrigan, que horas são?"
        self.esperando_atalho = atalho  # apertar o atalho enquanto ela explica já vale (app._atalho)
        n._falar("Oi! Eu sou a Morrigan. Vamos ver se eu te ouço. " + pedido)
        dito = None
        if getattr(n.mic, "funcionando", True):
            dito = self._escutar()
            if dito is None and not n.sair:
                self.esperando_atalho = atalho
                n._falar("Não ouvi nada. Tenta de novo, um pouco mais alto. " + pedido)
                dito = self._escutar()
        if n.sair:  # Sair ou Reiniciar no meio: fecha já, sem gravar nada
            return
        if dito is None:
            n._falar("Não estou te ouvindo. Confira se o microfone está ligado e escolhido no painel, "
                     "em Configurações. Na próxima vez que eu abrir, a gente tenta de novo.")
            tentativas = marca["tentativas"] + 1
            self._gravar(marca["feito"] or tentativas >= TENTATIVAS, tentativas)
            return
        if _PULAR.fullmatch(normalizar(dito)):
            n._falar("Tudo bem. Quando quiser, diga: Morrigan, me ensina a te usar.")
            self._gravar(True, marca["tentativas"])
            return
        from .ouvido import alucinacao
        # "Tchau."/"Obrigado." com voz contam como ouvido, mas não viram pedido: se fosse ruído que o
        # áudio não pegou, "tchau" fecharia a Morrigan logo na primeira vez.
        if dito and not alucinacao(dito):
            n.processar(dito)  # atende de verdade (diz as horas)
            if n.sair:  # "Morrigan, reinicia": o processo novo não espera ela acabar o guia
                return
        n._falar("Te ouvi direitinho.")
        nome = "" if atalho else "Morrigan, "
        exemplos = [nome + e for e in _EXEMPLOS]
        n._falar("Agora você pode pedir, por exemplo: " + ". ".join(exemplos)
                 + f". E {nome}abre o painel, para ver tudo o que eu sei fazer.")
        if n.bandeja:
            n.bandeja.notificar("Experimente: " + "; ".join(f"\"{e}\"" for e in exemplos)
                                + f"; \"{nome}abre o painel\".")
        if n.sair:
            return
        quando = "É só apertar o atalho" if atalho else "É só me chamar pelo nome"
        n._falar(f"Pronto! {quando} quando precisar.")
        self._gravar(True, marca["tentativas"])
