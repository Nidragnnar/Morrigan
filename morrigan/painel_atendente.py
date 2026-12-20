"""Atendente do painel (E5b): o lado da Morrigan que lê e muda o que o painel pede.

O painel nunca toca nos arquivos: tudo passa por aqui, pelas mesmas funções que a voz usa
(Memoria, Agenda, salvar_valor, executor). Nenhum pedido levanta exceção nem segura a escuta.
"""

from __future__ import annotations

import logging
import threading
from dataclasses import replace
from datetime import datetime
from pathlib import Path
from typing import Any, Callable

from . import consumo
from .config import RAIZ, Config, salvar_valor
from .memoria import ASSUNTOS, LIMITE
from .painel.opcoes import OPCOES

log = logging.getLogger(__name__)

FRASE_TESTE = "Assim eu falo. Se preferir outra voz, é só trocar aqui."
ERRO_GERAL = "Não consegui fazer isso agora."

# Ação -> como aparece em "feito há pouco" (nunca o que você falou).
AMIGAVEL = {
    "abrir": "Abri um programa", "fechar": "Fechei um programa", "site": "Abri um site",
    "pesquisar": "Pesquisei na internet", "youtube": "Pesquisei no YouTube", "volume": "Mudei o volume",
    "mudo": "Tirei o som", "midia": "Controlei a música", "musica": "Toquei música", "hora": "Disse a hora",
    "data": "Disse a data", "clima": "Previsão do tempo", "lembrete": "Marquei um lembrete",
    "agendar": "Marquei um lembrete", "timer": "Comecei um timer", "lembrar": "Guardei uma memória",
    "memoria_lembrar": "Guardei uma memória", "memoria_esquecer": "Esqueci uma memória",
    "calcular": "Fiz uma conta", "converter": "Converti um valor", "personalizado": "Rodei um comando seu",
    "modo_jogo": "Mudei o modo jogo", "nao_perturbe": "Mudei o não perturbe", "corvo": "Mudei o corvo",
    "painel": "Abri o painel",
}
# Tipo de erro -> texto fixo (nunca a mensagem, que pode ter conteúdo seu).
ERROS = {
    "ConnectError": "O Ollama não respondeu", "ReadTimeout": "O Ollama demorou para responder",
    "TimeoutException": "O Ollama demorou para responder", "OSError": "Falha do Windows ao fazer um pedido",
    "FileNotFoundError": "Não achei um programa ou arquivo", "PermissionError": "O Windows negou permissão",
}
HABILIDADES = [
    {"modulo": "navegacao", "nome": "Programas e sites", "faz": "Abre e fecha programas, sites, pastas e pesquisas",
     "exemplo": "Abre o Chrome"},
    {"modulo": "janelas", "nome": "Janelas", "faz": "Traz uma janela para a frente e alterna entre elas",
     "exemplo": "Vai para o Discord"},
    {"modulo": "midia", "nome": "Mídia", "faz": "Música e volume do Windows", "exemplo": "Pausa a música"},
    {"modulo": "tempo", "nome": "Tempo", "faz": "Hora, data, lembretes, alarmes e timers",
     "exemplo": "Me lembra às 9 de pagar a luz"},
    {"modulo": "informacoes", "nome": "Informações", "faz": "Clima, cotações, notícias e o resumo do dia",
     "exemplo": "Como está o tempo?"},
    {"modulo": "memoria", "nome": "Memória", "faz": "Lembrar e esquecer coisas suas", "exemplo": "Lembra que eu treino terça"},
    {"modulo": "contas", "nome": "Contas", "faz": "Calcular e converter", "exemplo": "Quanto é 15% de 80?"},
    {"modulo": "escrita", "nome": "Escrita", "faz": "Ditar, ler, traduzir e resumir texto", "exemplo": "Escreve bom dia"},
    {"modulo": "sistema", "nome": "Sistema", "faz": "Print, bloquear, desligar e reiniciar o PC", "exemplo": "Bloqueia o PC"},
    {"modulo": "computador", "nome": "Computador", "faz": "Como está o PC, o que pesa e se está pronto para jogar",
     "exemplo": "Por que o PC está lento?"},
    {"modulo": "tela", "nome": "Olhar a tela", "faz": "Explica o que está na tela com um modelo de visão do seu PC",
     "exemplo": "O que diz esse erro?"},
    {"modulo": "morrigan", "nome": "Morrigan", "faz": "Ela mesma: silêncio, voz, corvo, painel e modo jogo",
     "exemplo": "Esconde o corvo"},
]
TITULO_DIA = {0: "Hoje", 1: "Ontem"}
VOZES_KOKORO = ["pf_dora", "pm_alex", "pm_santa"]


class Recusa(Exception):
    """Pedido recusado com uma frase para a tela."""


def _falar_com(cfg: Config, frase: str) -> None:
    """Voz temporária só para a amostra: carrega, fala e é descartada."""
    import comtypes
    from .voz import Voz
    comtypes.CoInitialize()  # a voz do Windows (COM) precisa disso nesta thread
    try:
        Voz(cfg).falar(frase)
    finally:
        comtypes.CoUninitialize()


def _relativo(p: Path) -> str:
    try:
        return Path(p).resolve().relative_to(RAIZ.resolve()).as_posix()
    except ValueError:
        return Path(p).as_posix()


class Atendente:
    def __init__(self, nucleo, voz_teste: Callable[[Config, str], None] | None = None) -> None:
        self.n = nucleo
        self.voz_teste = voz_teste or _falar_com
        self.cpu = consumo.Processador()
        self._carregando = threading.Lock()  # uma voz temporária por vez
        self.relogio: Callable[[], datetime] = datetime.now  # "Hoje" e "Ontem" no histórico

    # ----- entrada única -----

    def atender(self, pedido: dict) -> dict:
        nome = pedido.get("pedido", "")
        campos = {k: v for k, v in pedido.items() if k not in ("pedido", "id")}
        fazer = getattr(self, "_" + nome, None)
        if fazer is None:
            return {"ok": False, "erro": ERRO_GERAL}
        try:
            return {"ok": True, "dados": fazer(**campos)}
        except Recusa as e:
            return {"ok": False, "erro": str(e)}
        except Exception:
            log.exception("painel: %s", nome)
            return {"ok": False, "erro": ERRO_GERAL}

    # ----- auxiliares -----

    @property
    def cfg(self) -> Config:
        return self.n.cfg

    def _voz_atual(self) -> tuple[str, str, float]:
        c = self.cfg
        if c.motor_voz == "kokoro":
            return "kokoro", c.kokoro_voz, c.kokoro_velocidade
        if c.motor_voz == "windows":
            return "windows", c.windows_voz, 1.0
        return "piper", _relativo(c.piper_modelo), c.piper_lentidao

    def _nome_voz(self) -> str:
        motor, voz, _ = self._voz_atual()
        if motor == "piper":
            partes = Path(voz).stem.split("-")
            voz = partes[1] if len(partes) > 1 else partes[0]
        return f"{motor.capitalize()}, {voz}"

    def _em_fundo(self, fn: Callable, *args) -> None:
        threading.Thread(target=fn, args=args, daemon=True).start()

    def _livre_para_falar(self) -> None:
        if self.n.voz.falando.is_set():
            raise Recusa("Espere ela terminar de falar.")

    def _descrever(self, item) -> str:
        return self.n.executor._descrever(item)

    def _feito(self, n: int) -> list[dict]:
        acoes = self.n.registro.acoes()[-n:]
        return [{"texto": AMIGAVEL.get(a, a.replace("_", " ").capitalize()), "hora": h.strftime("%H:%M"), "ok": ok}
                for h, a, ok in reversed(acoes)]

    def _tags(self) -> list[str] | None:
        """Modelos do Ollama, com prazo curto: um Ollama travado não prende o painel (None = não responde)."""
        http = getattr(self.n.cerebro, "http", None)
        if http is None:
            return None
        try:
            r = http.get("/api/tags", timeout=2.0)
            return [m["name"] for m in r.json().get("models", [])] if r.status_code == 200 else None
        except Exception:
            return None

    def _cerebro_em_uso(self) -> str:
        jogo = getattr(self.n, "jogo", None)
        return jogo.explicar() if jogo else self.cfg.ollama_modelo

    def _ollama(self) -> bool:
        return self._tags() is not None

    def _corvo(self) -> tuple[str, int | None]:
        if not self.cfg.corvo_mostrar:
            return "escondido", None
        p = getattr(getattr(self.n, "corvo", None), "_proc", None)
        if p is None or p.poll() is not None:
            return "fechado", None
        return "aberto", getattr(p, "pid", None)

    @staticmethod
    def _dispositivos() -> dict:
        try:
            import sounddevice as sd
            todos = sd.query_devices()
            padrao = sd.query_hostapis(0)["devices"]  # só a API padrão: sem nomes repetidos
            mic = [todos[i]["name"] for i in padrao if todos[i]["max_input_channels"] > 0]
            sai = [todos[i]["name"] for i in padrao if todos[i]["max_output_channels"] > 0]
            saida = sd.query_devices(kind="output")["name"]
        except Exception:
            mic, sai, saida = [], [], ""
        return {"microfones": mic, "saidas": sai, "saida_atual": saida}

    # ----- leituras -----

    def _resumo(self) -> dict:
        n = self.n
        agenda = n.executor.agenda.listar()[:3]
        return {
            "estado": getattr(n, "_estado_atual", None) or "esperando",
            "modelo": getattr(n.cerebro, "modelo", self.cfg.ollama_modelo),
            "ollama": self._ollama(),
            "voz": self._nome_voz(),
            "jogo": bool(getattr(n, "jogo", None) and n.jogo.ativo),
            "microfone": getattr(n.mic, "dispositivo", "") or "padrão do Windows",
            "saida": self._dispositivos()["saida_atual"],
            "corvo": self._corvo()[0],
            "acordou": n.registro.acordou.strftime("%H:%M"),
            "lembretes": [{"texto": i.texto or "alarme", "quando": self._descrever(i).split(", ", 1)[-1]}
                          for i in agenda],
            "feito": self._feito(4),
            "processador": round(self.cpu.amostra(), 1),
            "memoria_mb": round(consumo.memoria_mb()),
            "ultima_resposta": n.registro.ultima_resposta,
            "versao_nova": self._versao_nova(),
        }

    def _versao_nova(self) -> dict | None:
        aviso = getattr(self.n, "versao", None)
        nova = aviso.nova if aviso is not None else None
        return {"versao": nova[0], "pagina": nova[1]} if nova else None

    def _memorias(self) -> dict:
        mem = self.n.executor.memoria
        itens = mem.listar()
        conta: dict[str, int] = {}
        for f in itens:
            for e in f.get("entidades") or []:
                conta[e] = conta.get(e, 0) + 1
        entidades = [{"nome": k, "n": v} for k, v in sorted(conta.items(), key=lambda x: (-x[1], x[0].lower()))]
        return {"itens": itens, "contagem": mem.contagem(), "limite": LIMITE, "assuntos": list(ASSUNTOS),
                "entidades": entidades}

    def _conversas(self) -> list[dict]:
        return [{"hora": t.hora.strftime("%H:%M"), "voce": t.voce, "ela": t.ela, "acao": t.acao}
                for t in self.n.registro.trocas()]

    def _lembretes(self) -> list[dict]:
        return [{"item": i.id, "texto": i.texto or "", "quando": self._descrever(i).split(", ", 1)[-1],
                 "tipo": i.tipo or ("lembrete" if i.texto else "alarme"), "repetir": i.repetir}
                for i in self.n.executor.agenda.listar()]

    def _rotinas(self) -> list[dict]:
        return [{"nome": k, "passos": list(v)} for k, v in self.cfg.rotinas.items()]

    def _config(self) -> dict:
        d: dict[str, Any] = {}
        for chave, o in OPCOES.items():
            v = getattr(self.cfg, o.atributo)
            d[chave] = _relativo(v) if isinstance(v, Path) else v
        try:
            from .bandeja import inicia_com_windows
            d["inicio_windows"] = inicia_com_windows()
        except Exception:
            d["inicio_windows"] = False
        d["modelos"] = self._tags() or [self.cfg.ollama_modelo]
        return d

    def _vozes(self) -> dict:
        piper = sorted(f"vozes/{p.name}" for p in (RAIZ / "vozes").glob("*.onnx") if "kokoro" not in p.name)
        return {"piper": piper, "kokoro": VOZES_KOKORO, "windows": [self.cfg.windows_voz]}

    def _habilidades(self) -> list[dict]:
        desligadas = self.cfg.habilidades_desligadas
        lista = [{**h, "ligada": h["modulo"] not in desligadas, "desligavel": h["modulo"] != "morrigan"}
                 for h in HABILIDADES]
        for h in lista:
            if h["modulo"] == "memoria":
                h["pausada"] = self.n.executor.memoria.pausada()
        return lista

    def _historico(self, busca: str, tipo: str, antes: str, acao: str = "") -> dict:
        from datetime import date
        r = self.n.historico.buscar(busca, tipo, date.fromisoformat(antes) if antes else None, acao=acao)
        hoje = self.relogio().date()

        def titulo(dia: date) -> str:
            return TITULO_DIA.get((hoje - dia).days, dia.strftime("%d/%m"))
        return {"dias": [{"dia": d["dia"], "titulo": titulo(date.fromisoformat(d["dia"])), "cortado": d["cortado"],
                          "trocas": [{"hora": t.hora.strftime("%H:%M"), "voce": t.voce, "ela": t.ela, "acao": t.acao}
                                     for t in d["trocas"]]} for d in r["dias"]],
                "mais": r["mais"], "gravando": self.cfg.historico_gravar,
                "acoes": [{"acao": a, "nome": AMIGAVEL.get(a, a.replace("_", " ").capitalize()), "n": n}
                          for a, n in self.n.historico.acoes()]}

    def _historico_apagar(self) -> dict:
        self.n.historico.apagar()
        self.n.registro.limpar_trocas()  # as recentes da Visão geral também
        return {}

    def _memoria_pausar(self, ligar: bool) -> dict:
        self.n.executor.memoria.pausar(1 if ligar else 0)  # 1 = até amanhã
        return {}

    def _diagnostico(self) -> dict:
        corvo, pid = self._corvo()
        disp = self._dispositivos()
        ollama = self._ollama()
        servicos = {
            "ollama": {"ok": ollama, "texto": f"rodando, cérebro {self._cerebro_em_uso()}" if ollama else "não responde"},
            "microfone": {"ok": bool(getattr(self.n.mic, "funcionando", True)),
                          "texto": getattr(self.n.mic, "dispositivo", "") or "padrão do Windows"},
            "saida": {"ok": bool(disp["saida_atual"]), "texto": disp["saida_atual"] or "nenhuma"},
            "corvo": {"ok": corvo == "aberto",
                      "texto": f"aberto, {round(consumo.memoria_mb(pid))} MB" if pid else corvo},
            "morrigan": {"ok": True, "texto": f"{round(self.cpu.amostra(), 1)}% do processador, "
                                              f"{round(consumo.memoria_mb())} MB"},
            "reconhecimento": {"ok": True, "texto": f"modelo {self.cfg.modelo_ouvido}"},
        }
        erros = [{"texto": ERROS.get(t, f"Erro interno ({t})"), "hora": h.strftime("%d/%m %H:%M")}
                 for h, t in reversed(self.n.registro.erros())]
        comandos = [{"acao": a, "ok": ok, "hora": h.strftime("%H:%M")}
                    for h, a, ok in reversed(self.n.registro.acoes()[-10:])]
        return {"servicos": servicos, "erros": erros, "nao_entendi": self.n.registro.nao_entendi_hoje(),
                "comandos": comandos}

    # ----- mudanças -----

    def _memoria_editar(self, antigo: str, novo: str) -> dict:
        mem = self.n.executor.memoria
        if not novo.strip():
            raise Recusa("A memória não pode ficar vazia.")
        if antigo not in mem.textos():
            raise Recusa("Essa memória não existe mais.")
        mem.substituir(antigo, novo, via="painel")
        return {}

    def _memoria_esquecer(self, texto: str) -> dict:
        if not self.n.executor.memoria.esquecer_exato(texto):
            raise Recusa("Essa memória não existe mais.")
        return {}

    def _memoria_esquecer_tudo(self) -> dict:
        self.n.executor.memoria.esquecer("tudo")
        return {}

    def _lembrete_criar(self, texto: str, quando: str) -> dict:
        from .roteador import interpretar
        texto = texto.strip()
        if not texto:
            raise Recusa("Escreva o que lembrar.")
        cmd = interpretar(f"me lembra {quando.strip()} de {texto}")
        if cmd is None or cmd.acao not in ("agendar", "lembrete"):
            raise Recusa("Não entendi quando.")
        self.n.executor.executar(replace(cmd, alvo=texto), falar=False, voz=False)  # mesmo caminho da voz
        return {}

    def _lembrete_cancelar(self, item: int) -> dict:
        if self.n.executor.agenda.cancelar_id(item) is None:
            raise Recusa("Esse lembrete já não existe.")
        return {}

    # ----- computador (E7) -----

    def _computador(self) -> dict:
        """Retrato do E5 para a seção Computador (o painel pede a cada 2 s só com ela aberta)."""
        from .habilidades import computador
        r = computador.retrato(self._contexto())
        c = r.cerebro
        return {
            "processador": r.processador, "processador_top": [[n, round(v, 1)] for n, v in r.processador_top[:5]],
            "ram_pct": r.ram_pct, "ram_usada": r.ram_usada, "ram_total": r.ram_total,
            "memoria_top": [[n, int(b)] for n, b in r.memoria_top[:5]],
            "placa": {"usada": r.placa_usada, "total": r.placa_total, "uso": r.placa_uso,
                      "top": [[n, int(b)] for n, b in r.placa_top[:3]]},
            "discos": [{"letra": d.letra, "livre": d.livre, "total": d.total, "sistema": d.sistema} for d in r.discos],
            "cerebro": ({"modelo": c.modelo, "tamanho": c.tamanho, "na_placa": r.cerebro_na_placa
                         if r.cerebro_na_placa is not None else c.na_placa} if c else None),
            "ollama": r.ollama, "mudo": r.mudo, "pesando": computador.causas(r),
        }

    def _contexto(self):
        from types import SimpleNamespace
        return SimpleNamespace(cfg=self.cfg, nucleo=self.n)  # retrato() só usa estes dois

    # ----- rotinas (E7: editor) -----

    def _avaliar_passos(self, passos: list[str], editando: str = "") -> list[dict]:
        """Cada passo: entendido pelas regras, comando seu ou outra rotina; nada de comando livre."""
        from . import habilidades, rotinas, seguranca
        from .texto import normalizar
        conhecidas = set(habilidades.acoes())
        outras = {k: v for k, v in self.cfg.rotinas.items() if k != editando}
        seus = {normalizar(k) for k in self.cfg.comandos}
        saida = []
        for frase in passos:
            f = frase.strip()
            if not f:
                saida.append({"frase": frase, "ok": False, "nota": "Passo vazio."})
                continue
            sub = rotinas.achar(f, outras)
            if sub is not None:
                saida.append({"frase": frase, "ok": True, "nota": f"Roda a rotina {sub}."})
                continue
            if normalizar(f) in seus:
                saida.append({"frase": frase, "ok": True, "nota": "Comando seu."})
                continue
            cmd = rotinas.interpretar_passo(f)
            if cmd is None:
                saida.append({"frase": frase, "ok": False,
                              "nota": "Não entendo esse passo. Use uma frase que eu já entendo, "
                                      "como \"abre o Chrome\" ou \"volume em 30\"."})
                continue
            risco = seguranca.avaliar(cmd, conhecidas)
            if risco is seguranca.Risco.BLOQUEADO:
                saida.append({"frase": frase, "ok": False, "nota": "Isso não pode entrar numa rotina."})
            elif risco is seguranca.Risco.CONFIRMAR:
                saida.append({"frase": frase, "ok": True,
                              "nota": "Pede confirmação por voz antes de começar a rotina."})
            else:
                saida.append({"frase": frase, "ok": True, "nota": ""})
        return saida

    def _rotina_validar(self, passos: list[str], nome: str = "") -> dict:
        """nome: a rotina que está sendo editada (ela não conta como passo de si mesma)."""
        return {"passos": self._avaliar_passos(passos, editando=nome)}

    def _rotina_salvar(self, nome: str, passos: list[str], antigo: str) -> dict:
        from .config import salvar_rotina
        from .texto import normalizar
        nome = " ".join(nome.split())
        if not nome:
            raise Recusa("Dê um nome à rotina.")
        if not passos:
            raise Recusa("A rotina precisa de pelo menos um passo.")
        if len(passos) > 15:
            raise Recusa("No máximo 15 passos.")
        if len(nome) > 60:
            raise Recusa("O nome pode ter no máximo 60 letras.")
        if antigo and antigo not in self.cfg.rotinas:
            raise Recusa("Essa rotina não existe mais.")
        from . import rotinas
        from .roteador import interpretar
        outras = {k: v for k, v in self.cfg.rotinas.items() if k != antigo}
        mesma = next((k for k in outras if normalizar(k) == normalizar(nome)), None) or rotinas.achar(nome, outras)
        if mesma is not None:  # a voz chega por _chave ("meu modo trabalho" = "modo trabalho")
            raise Recusa(f"Já existe a rotina \"{mesma}\", e pela voz eu confundiria as duas. Escolha outro nome.")
        if nome != antigo and (normalizar(nome) in {normalizar(k) for k in self.cfg.comandos}
                               or interpretar(nome) is not None):
            # a rotina roda antes das regras: com esse nome, o comando deixaria de funcionar
            raise Recusa(f"\"{nome}\" já é um comando que eu entendo. Escolha outro nome, como \"modo {nome.split()[-1]}\".")
        ruins = [p for p in self._avaliar_passos(passos, editando=antigo or nome) if not p["ok"]]
        if ruins:
            raise Recusa(f"O passo \"{ruins[0]['frase'].strip() or '(vazio)'}\" não serve: {ruins[0]['nota']}")
        limpos = [p.strip() for p in passos]
        novas = {(nome if k == antigo else k): v for k, v in self.cfg.rotinas.items()}
        novas[nome] = limpos
        for k in novas:  # rotina que chama outra que volta para ela não faria nada
            if not rotinas.planejar(k, novas, comandos=self.cfg.comandos).passos \
                    and (k == nome or rotinas.planejar(k, self.cfg.rotinas, comandos=self.cfg.comandos).passos):
                raise Recusa(f"A rotina \"{k}\" não faria nada assim: uma rotina chama a outra e volta para ela.")
        try:
            salvar_rotina(nome, limpos)
            if antigo and antigo != nome:
                salvar_rotina(antigo, None)
        except (ValueError, OSError) as e:
            log.warning("rotina não gravou: %s", e)
            raise Recusa("Não consegui gravar a rotina.") from e
        self.cfg.rotinas = novas
        return {}

    # ----- voz do dono -----

    def _voz_dono(self) -> dict:
        dono = getattr(self.n, "dono", None)
        if dono is None:
            return {"ativo": False, "ligado": self.cfg.voz_dono_ligado, "limite": self.cfg.voz_dono_limite,
                    "modelo": False, "vozes": [], "ultimas": []}
        return {"ativo": dono.ativo, "ligado": self.cfg.voz_dono_ligado, "limite": self.cfg.voz_dono_limite,
                "modelo": bool(getattr(getattr(dono, "impressor", None), "disponivel", False)),
                "vozes": dono.vozes(), "ultimas": dono.ultimas()}

    def _voz_dono_esquecer(self, nome: str) -> dict:
        dono = getattr(self.n, "dono", None)
        if dono is None or not dono.esquecer(nome):
            raise Recusa("Não conheço essa voz.")
        return {}

    def _voz_dono_aprender(self) -> dict:
        if getattr(self.n, "dono", None) is None:
            raise Recusa("A Morrigan ainda está abrindo.")
        self.n.pedir_aprender_voz("outra")  # o botão serve para qualquer pessoa: ela pergunta o nome
        return {}

    def _rotina_apagar(self, nome: str) -> dict:
        from .config import salvar_rotina
        if nome not in self.cfg.rotinas:
            raise Recusa("Essa rotina não existe.")
        try:
            salvar_rotina(nome, None)
        except (ValueError, OSError) as e:
            log.warning("rotina não apagou: %s", e)
            raise Recusa("Não consegui apagar a rotina.") from e
        self.cfg.rotinas = {k: v for k, v in self.cfg.rotinas.items() if k != nome}
        return {}

    def _rotina_rodar(self, nome: str) -> dict:
        if nome not in self.cfg.rotinas:
            raise Recusa("Essa rotina não existe.")
        from . import habilidades, rotinas
        plano = rotinas.planejar(nome, self.cfg.rotinas, comandos=self.cfg.comandos)
        if plano.sensiveis(set(habilidades.acoes())):
            raise Recusa("Essa rotina pede confirmação; peça por voz.")  # o painel não pergunta nada
        if getattr(self.n, "rotina", None) is not None:
            raise Recusa(f"Já estou rodando a rotina {self.n.rotina.plano.nome}.")
        recusa = self.n.iniciar_rotina(self.n.executor.nova_execucao(plano))  # em fundo; o resumo ela fala
        if recusa:
            raise Recusa(recusa)
        return {}

    def _config_mudar(self, chave: str, valor: Any) -> dict:
        o = OPCOES.get(chave)
        if o is None or not o.valida(valor):
            raise Recusa("Esse valor não é aceito.")
        if chave == "voz.piper_modelo" and not (RAIZ / valor).is_file():
            raise Recusa("Essa voz não está instalada.")
        if chave == "cerebro.modelo":
            instalados = self._tags() or []
            if instalados and valor not in instalados:
                raise Recusa("Esse modelo não está instalado no Ollama.")
        atual = getattr(self.cfg, o.atributo)
        if isinstance(atual, float) and isinstance(valor, int):
            valor = float(valor)  # 1 vira 1.0 no arquivo
        if chave == "corvo.mostrar":
            self.n._mostrar_corvo(valor)  # grava e abre/fecha
            return {"reiniciar": False}
        salvar_valor(o.secao, o.chave, valor)
        if o.na_hora:
            setattr(self.cfg, o.atributo, valor)
            if o.secao == "corvo" and getattr(self.n, "corvo", None) is not None:
                self.n.corvo.reabrir()  # o corvo lê as opções ao abrir
            if o.secao == "atualizacao" and getattr(self.n, "bandeja", None) is not None:
                self.n.bandeja.atualizar_menu()  # o item "Baixar a Morrigan" aparece ou some
        if chave == "voz.volume" and getattr(self.n.voz, "_sapi", None):
            return {"reiniciar": True}  # a voz do Windows (COM) só pega o volume ao recarregar
        return {"reiniciar": not o.na_hora}

    def _voz_testar(self, motor: str, voz: str, velocidade: float) -> dict:
        self._livre_para_falar()
        if (motor, voz, float(velocidade)) == self._voz_atual():
            self.n.falar_depois(FRASE_TESTE)  # pela fila do laço, como os avisos
            return {}
        c = self.cfg
        if motor == "kokoro":
            if voz not in VOZES_KOKORO:
                raise Recusa("Essa voz não existe.")
            novo = replace(c, motor_voz="kokoro", kokoro_voz=voz, kokoro_velocidade=float(velocidade))
        elif motor == "piper":
            if not OPCOES["voz.piper_modelo"].valida(voz) or not (RAIZ / voz).is_file():
                raise Recusa("Essa voz não está instalada.")
            novo = replace(c, motor_voz="piper", piper_modelo=RAIZ / voz, piper_lentidao=float(velocidade))
        else:
            novo = replace(c, motor_voz="windows")
        if not self._carregando.acquire(blocking=False):
            raise Recusa("Já estou preparando uma voz.")

        def testar():
            try:
                self.voz_teste(novo, FRASE_TESTE)
            finally:
                self._carregando.release()
        self._em_fundo(testar)
        return {"carregando": True}

    def _personalidade_exemplo(self, jeito: str) -> dict:
        self._livre_para_falar()
        from .habilidades.base import Evento
        from .persona import Persona
        frase = Persona(replace(self.cfg, personalidade=jeito)).falar(
            Evento("abrir.app", "Abrindo o Chrome.", {"nome": "o Chrome"}), registrar=False)
        self.n.falar_depois(frase)
        return {"frase": frase}

    def _reiniciar(self) -> dict:
        def depois():
            try:
                self.n.reiniciar(abrir_painel=True)  # um erro aqui não pode reiniciar de novo
            except Exception:
                log.exception("reiniciar pelo painel")  # sem isso o erro some (pythonw não tem console)
        threading.Timer(0.3, depois).start()  # dá tempo da resposta chegar ao painel
        return {}

    def _primeiros_passos(self) -> dict:
        self.n.pedir_primeiros_passos()  # quem conduz é o laço principal (nunca esta thread)
        return {}

    def _baixar_versao(self) -> dict:
        # Só abre a página que a própria Morrigan achou no GitHub (o painel não manda link)
        nova = self._versao_nova()
        if not nova:
            raise Recusa("Não há versão nova.")
        import webbrowser
        webbrowser.open(nova["pagina"])
        return {"versao": nova["versao"]}

    def _inicio_windows(self, ligar: bool) -> dict:
        from .bandeja import definir_inicio_com_windows
        definir_inicio_com_windows(ligar)
        return {}
