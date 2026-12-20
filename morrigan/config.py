"""Leitura do config.toml com valores padrão."""

from __future__ import annotations

import json
import logging
import os
import re
import threading
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent


@dataclass
class Config:
    modo: str = "ambos"
    atalho: str = "ctrl+alt+m"
    palavras_ativacao: list[str] = field(default_factory=lambda: ["morrigan"])
    limiar_fala: int = 0
    silencio_fim: float = 0.6
    antecipar_fala: bool = True  # começa a reconhecer numa pausa de 0,3 s
    fim_pela_voz: bool = True  # o Silero ajuda o volume a achar o fim da fala (ventilador, música)
    continuar_comando: bool = True  # depois de um comando, escuta 5 s sem precisar do nome (E1)
    abaixar_ao_ouvir: bool = True
    modelo_ouvido: str = "small"
    microfone: str = ""
    interromper_com_voz: bool = True  # falar por cima dela faz ela parar e ouvir
    motor_voz: str = "piper"
    piper_modelo: Path = RAIZ / "vozes" / "pt_BR-faber-medium.onnx"
    piper_lentidao: float = 0.95
    windows_voz: str = "Maria"
    kokoro_modelo: Path = RAIZ / "vozes" / "kokoro-v1.0.int8.onnx"
    kokoro_vozes: Path = RAIZ / "vozes" / "voices-v1.0.bin"
    kokoro_voz: str = "pf_dora"
    kokoro_velocidade: float = 1.0
    # Ajustes falados ("fala mais devagar"): valem para todas as vozes.
    voz_velocidade: float = 1.0
    voz_volume: float = 1.0
    ollama_url: str = "http://127.0.0.1:11434"
    ollama_modelo: str = "qwen3:8b"
    ollama_modelo_medio: str = "qwen3:4b"  # reserva quando o grande não cabe na placa
    apelidos: dict[str, str] = field(default_factory=dict)
    cidade: str = ""
    # Modo jogo: libera a placa de vídeo quando você joga.
    jogo_automatico: bool = True
    jogo_modelo_leve: str = "qwen3:1.7b"
    # Corvo no desktop (E5a)
    corvo_mostrar: bool = True
    corvo_tamanho: int = 2           # 1 pequeno, 2 médio, 3 grande
    corvo_velocidade: str = "normal"  # devagar | normal | rapido
    corvo_frequencia: str = "calmo"   # calmo | normal | agitado (quanto troca de poleiro)
    corvo_no_jogo: str = "canto"      # canto (quieto no canto) | esconder
    corvo_tela: str = "todas"         # todas | principal | ativa (monitor da janela em que você está)
    corvo_olhar_cursor: bool = True   # pousado, vira para o lado do mouse quando ele chega perto
    jogo_processos: list[str] = field(default_factory=list)
    # "modo trabalho" = ["abre o VS Code", "volume em 30"]: frases executadas em ordem.
    rotinas: dict[str, list[str]] = field(default_factory=dict)
    # "abre meu projeto" = "Z:\\Projeto" (pasta, arquivo, programa ou site).
    comandos: dict[str, str] = field(default_factory=dict)
    # Jeito de falar: "sobria" (frases fixas), "discreta", "afiada" ou "personalizada" (os eixos).
    personalidade: str = "discreta"
    # Eixos de 0 a 4 (E5c): só valem na "personalizada"; os atalhos têm os seus em ATALHOS.
    sarcasmo: int = 1
    formalidade: int = 2
    humor: int = 2
    objetividade: int = 2
    instrucoes: str = ""  # pedidos seus sobre o jeito dela (vão para o cérebro)
    habilidades_desligadas: list[str] = field(default_factory=list)
    historico_gravar: bool = True
    memoria_embeddings: str = ""  # modelo de busca por significado no Ollama ("" = só palavras)
    procurar_versao: bool = True  # avisa (só na tela) quando sai Release nova
    # Voz do dono: só atende as vozes aprendidas ("Morrigan, aprende a minha voz"). Sem voz aprendida, todo mundo.
    voz_dono_ligado: bool = True
    voz_dono_limite: float = 0.30  # nota mínima (0 a 1) para ser uma voz conhecida
    visao_ligado: bool = True  # "o que tem na minha tela?" (modelo de visão no Ollama)
    visao_modelo: str = "qwen3-vl:4b"


_TRAVA_SALVAR = threading.Lock()  # painel, voz e bandeja podem gravar ao mesmo tempo


def salvar_valor(secao: str, chave: str, valor: float | str | list[str], caminho: Path | None = None) -> None:
    """Muda (ou cria) 'chave = valor' na [secao], sem mexer no resto nem nos comentários.

    Padrão: config.local.toml (dados pessoais, fora do git)."""
    with _TRAVA_SALVAR:
        _salvar_valor(secao, chave, valor, caminho or RAIZ / "config.local.toml")


def _salvar_valor(secao: str, chave: str, valor: float | str | list[str], caminho: Path) -> None:
    texto = caminho.read_text(encoding="utf-8") if caminho.exists() else ""
    if not texto.strip() and caminho.name == "config.local.toml":
        texto = ("# Suas configurações pessoais. Valem por cima do config.toml e ficam só no seu PC\n"
                 "# (não vão para o GitHub nem para o pacote dos amigos).\n")
    if isinstance(valor, bool):  # antes do resto: bool vira true/false do TOML, não texto
        linha = f"{chave} = {'true' if valor else 'false'}"
    elif isinstance(valor, (int, float)):  # número fica número (tamanho = 2, não "2")
        linha = f'{chave} = {valor!r}'
    elif isinstance(valor, list):  # lista de textos: o array do JSON também é TOML
        linha = f"{chave} = {json.dumps([str(v) for v in valor], ensure_ascii=False)}"
    else:  # texto com as escapadas do JSON, que valem no TOML (aspas, barra, apóstrofo)
        linha = f"{chave} = {json.dumps(str(valor), ensure_ascii=False)}"
    m = re.search(rf"(?m)^\[{re.escape(secao)}\]\s*$", texto)
    if not m:
        texto = texto.rstrip("\n") + f"\n\n[{secao}]\n{linha}\n"
    else:
        prox = re.search(r"(?m)^\[", texto[m.end():])
        fim = m.end() + prox.start() if prox else len(texto)
        bloco = texto[m.end():fim]
        if re.search(rf"(?m)^{re.escape(chave)}\s*=", bloco):
            # lista escrita em várias linhas ("processos = [" ... "]") sai inteira
            bloco = re.sub(rf"(?m)^{re.escape(chave)}\s*=(?:\s*\[[^\]]*\][^\n]*|[^\n]*)$", lambda _: linha, bloco, count=1)
        else:
            bloco = bloco.rstrip("\n") + f"\n{linha}\n\n"
        texto = texto[:m.end()] + bloco + texto[fim:]
    tmp = caminho.with_suffix(".tmp")
    tmp.write_text(texto, encoding="utf-8")
    tmp.replace(caminho)


_CHAVE_TOML = re.compile(r'^\s*("(?:[^"\\]|\\.)*"|\'[^\']*\'|[A-Za-z0-9_-]+)\s*=')


def _nome_da_chave(bruta: str) -> str:
    if bruta.startswith('"'):
        return json.loads(bruta)
    if bruta.startswith("'"):
        return bruta[1:-1]
    return bruta


def salvar_rotina(nome: str, passos: list[str] | None, caminho: Path | None = None) -> None:
    """Grava (ou apaga, com None) uma rotina em [rotinas] do config.local.toml.

    Acha a chave com ou sem aspas (e a lista em várias linhas), troca só ela, e só grava se o arquivo
    continuar válido. Apagar grava [] (vazia = não existe), para valer também sobre o config.toml."""
    if not isinstance(nome, str) or not nome.strip() or len(nome) > 80 or any(ord(ch) < 32 for ch in nome):
        raise ValueError("nome de rotina inválido")
    valor = [str(p) for p in (passos or [])]
    linha = f"{json.dumps(nome, ensure_ascii=False)} = {json.dumps(valor, ensure_ascii=False)}"
    with _TRAVA_SALVAR:
        caminho = caminho or RAIZ / "config.local.toml"
        texto = caminho.read_text(encoding="utf-8") if caminho.exists() else ""
        linhas = texto.splitlines()
        ini = next((i for i, x in enumerate(linhas) if re.fullmatch(r"\s*\[rotinas\]\s*", x)), None)
        if ini is None:
            novo = texto.rstrip("\n") + ("\n\n" if texto.strip() else "") + f"[rotinas]\n{linha}\n"
        else:
            fim = next((i for i in range(ini + 1, len(linhas)) if re.match(r"\s*\[", linhas[i])), len(linhas))
            achou = None
            i = ini + 1
            while i < fim:
                m = _CHAVE_TOML.match(linhas[i])
                if m:
                    j = i
                    if linhas[i].split("=", 1)[1].count("[") > linhas[i].split("=", 1)[1].count("]"):
                        while j + 1 < fim and "]" not in linhas[j]:
                            j += 1  # lista escrita em várias linhas
                    try:
                        mesma = _nome_da_chave(m.group(1)) == nome
                    except ValueError:
                        mesma = False
                    if mesma:
                        achou = (i, j)
                        break
                    i = j
                i += 1
            if achou:
                linhas[achou[0]:achou[1] + 1] = [linha]
            else:
                ultimo = fim
                while ultimo > ini + 1 and not linhas[ultimo - 1].strip():
                    ultimo -= 1
                linhas.insert(ultimo, linha)
            novo = "\n".join(linhas) + "\n"
        try:
            d = tomllib.loads(novo)
        except tomllib.TOMLDecodeError as e:
            raise ValueError(f"a rotina deixaria o config.local.toml inválido: {e}") from e
        if d.get("rotinas", {}).get(nome) != valor:
            raise ValueError("a rotina não ficou gravada como devia")
        tmp = caminho.with_suffix(".tmp")
        tmp.write_text(novo, encoding="utf-8")
        tmp.replace(caminho)


def _ler(caminho: Path) -> dict:
    return tomllib.loads(caminho.read_text(encoding="utf-8")) if caminho.exists() else {}


def mesclar(base: dict, pessoal: dict) -> dict:
    """config.local.toml por cima do config.toml, seção por seção."""
    d = {k: (dict(v) if isinstance(v, dict) else v) for k, v in base.items()}
    for secao, valores in pessoal.items():
        if isinstance(valores, dict) and isinstance(d.get(secao), dict):
            d[secao].update(valores)
        else:
            d[secao] = valores
    return d


INTENSIDADES = ("sobria", "discreta", "afiada", "personalizada")
# (sarcasmo, formalidade, humor, objetividade) de cada atalho
ATALHOS = {"sobria": (0, 2, 0, 4), "discreta": (1, 2, 2, 2), "afiada": (3, 2, 2, 2)}
EIXOS = ("sarcasmo", "formalidade", "humor", "objetividade")
# O módulo "morrigan" fica de fora: é ele que tira do não me perturbe e abre o painel.
DESLIGAVEIS = ("janelas", "midia", "navegacao", "tempo", "informacoes", "memoria", "contas", "escrita", "sistema",
               "computador", "tela")
MAX_INSTRUCOES = 300


def _eixo(nome: str, valor, padrao: int) -> int:
    if isinstance(valor, int) and not isinstance(valor, bool) and 0 <= valor <= 4:
        return valor
    logging.getLogger("morrigan.config").warning("[personalidade] %s = %r não vale: usando %r", nome, valor, padrao)
    return padrao


def _intensidade(valor: str) -> str:
    """'Sóbria' -> 'sobria'; valor desconhecido vira 'discreta' (com aviso no log)."""
    from .texto import normalizar
    v = normalizar(valor)
    if v not in INTENSIDADES:
        logging.getLogger("morrigan.config").warning("personalidade desconhecida %r: usando discreta", valor)
        return "discreta"
    return v


def _sim(valor) -> bool:
    """true/false do TOML, ou o texto "False" que versões antigas gravavam."""
    if isinstance(valor, str):
        return valor.strip().lower() in ("true", "sim", "1")
    return bool(valor)


def _opcao(secao: str, chave: str, valor, validos, padrao):
    """Valor fora da lista vira o padrão (com aviso no log)."""
    if valor in validos:
        return valor
    logging.getLogger("morrigan.config").warning("[%s] %s = %r não vale: usando %r", secao, chave, valor, padrao)
    return padrao


def carregar(caminho: Path | None = None) -> Config:
    """Lê config.toml (padrão, vai para o git) e por cima config.local.toml (seu, fica só no PC)."""
    caminho = caminho or RAIZ / "config.toml"
    c = Config()
    d = mesclar(_ler(caminho), _ler(caminho.with_name("config.local.toml")))
    if not d:
        return c
    e, o, v, b = d.get("escuta", {}), d.get("ouvido", {}), d.get("voz", {}), d.get("cerebro", {})
    c.modo = e.get("modo", c.modo)
    c.atalho = e.get("atalho", c.atalho)
    c.palavras_ativacao = e.get("palavras_ativacao", c.palavras_ativacao)
    c.limiar_fala = int(e.get("limiar_fala", c.limiar_fala))
    c.silencio_fim = float(e.get("silencio_fim", c.silencio_fim))
    c.antecipar_fala = bool(e.get("antecipar", c.antecipar_fala))
    c.fim_pela_voz = bool(e.get("fim_pela_voz", c.fim_pela_voz))
    c.continuar_comando = bool(e.get("continuar_depois_de_comando", c.continuar_comando))
    c.abaixar_ao_ouvir = bool(e.get("abaixar_ao_ouvir", c.abaixar_ao_ouvir))
    c.modelo_ouvido = o.get("modelo", c.modelo_ouvido)
    c.microfone = o.get("microfone", c.microfone)
    c.interromper_com_voz = bool(o.get("interromper_com_voz", c.interromper_com_voz))
    c.motor_voz = v.get("motor", c.motor_voz)
    if "piper_modelo" in v:
        p = Path(v["piper_modelo"])
        c.piper_modelo = p if p.is_absolute() else RAIZ / p
    c.piper_lentidao = float(v.get("piper_lentidao", c.piper_lentidao))
    c.windows_voz = v.get("windows_voz", c.windows_voz)
    for chave in ("kokoro_modelo", "kokoro_vozes"):
        if chave in v:
            p = Path(v[chave])
            setattr(c, chave, p if p.is_absolute() else RAIZ / p)
    c.kokoro_voz = v.get("kokoro_voz", c.kokoro_voz)
    c.kokoro_velocidade = float(v.get("kokoro_velocidade", c.kokoro_velocidade))
    c.voz_velocidade = float(v.get("velocidade", c.voz_velocidade))
    c.voz_volume = float(v.get("volume", c.voz_volume))
    c.ollama_url = b.get("url", c.ollama_url)
    c.ollama_modelo = b.get("modelo", c.ollama_modelo)
    c.ollama_modelo_medio = str(b.get("modelo_medio", c.ollama_modelo_medio))
    c.apelidos = dict(d.get("apelidos", {}))
    c.cidade = d.get("clima", {}).get("cidade", c.cidade)
    j = d.get("jogo", {})
    c.jogo_automatico = bool(j.get("automatico", c.jogo_automatico))
    c.jogo_modelo_leve = str(j.get("modelo_leve", c.jogo_modelo_leve))
    c.jogo_processos = [str(p) for p in j.get("processos", c.jogo_processos)]
    k = d.get("corvo", {})
    k = k if isinstance(k, dict) else {}
    c.corvo_mostrar = _sim(k.get("mostrar", c.corvo_mostrar))
    c.corvo_tamanho = _opcao("corvo", "tamanho", k.get("tamanho", c.corvo_tamanho), (1, 2, 3), 2)
    c.corvo_velocidade = _opcao("corvo", "velocidade", k.get("velocidade", c.corvo_velocidade),
                                ("devagar", "normal", "rapido"), "normal")
    c.corvo_frequencia = _opcao("corvo", "frequencia", k.get("frequencia", c.corvo_frequencia),
                                ("calmo", "normal", "agitado"), "calmo")
    c.corvo_no_jogo = _opcao("corvo", "no_jogo", k.get("no_jogo", c.corvo_no_jogo), ("canto", "esconder"), "canto")
    c.corvo_tela = _opcao("corvo", "tela", k.get("tela", c.corvo_tela), ("todas", "principal", "ativa"), "todas")
    c.corvo_olhar_cursor = _sim(k.get("olhar_cursor", c.corvo_olhar_cursor))
    # rotina vazia ([]) não existe: é assim que o painel apaga uma rotina do config.toml
    c.rotinas = {k: list(v) if isinstance(v, list) else [str(v)] for k, v in d.get("rotinas", {}).items() if v}
    c.comandos = {k: str(v) for k, v in d.get("comandos", {}).items()}
    pers = d.get("personalidade", {})
    pers = pers if isinstance(pers, dict) else {}  # "personalidade = ..." fora da seção: ignora
    c.personalidade = str(pers.get("intensidade", c.personalidade))
    # MORRIGAN_PERSONALIDADE força a intensidade sem editar o config (usado nos testes).
    c.personalidade = os.environ.get("MORRIGAN_PERSONALIDADE") or c.personalidade
    c.personalidade = _intensidade(c.personalidade)
    for nome, padrao in zip(EIXOS, ATALHOS["discreta"]):
        setattr(c, nome, _eixo(nome, pers.get(nome, padrao), padrao))
    c.instrucoes = " ".join(str(pers.get("instrucoes", "")).split())[:MAX_INSTRUCOES]
    h = d.get("habilidades", {})
    desligadas = h.get("desligadas", []) if isinstance(h, dict) else []
    c.habilidades_desligadas = [m for m in dict.fromkeys(map(str, desligadas if isinstance(desligadas, list) else []))
                                if m in DESLIGAVEIS]
    mem = d.get("memoria", {})
    if isinstance(mem, dict):
        c.memoria_embeddings = str(mem.get("embeddings", "") or "").strip()
    hist = d.get("historico", {})
    c.historico_gravar = _sim(hist.get("gravar", True)) if isinstance(hist, dict) else True
    atu = d.get("atualizacao", {})
    c.procurar_versao = _sim(atu.get("procurar", True)) if isinstance(atu, dict) else True
    vis = d.get("visao", {})
    if isinstance(vis, dict):
        c.visao_ligado = _sim(vis.get("ligado", True))
        modelo = vis.get("modelo", c.visao_modelo)
        if isinstance(modelo, str) and modelo.strip():
            c.visao_modelo = modelo.strip()
    dono = d.get("voz_dono", {})
    if isinstance(dono, dict):
        c.voz_dono_ligado = _sim(dono.get("ligado", True))
        try:
            c.voz_dono_limite = min(0.8, max(0.1, float(dono.get("limite", c.voz_dono_limite))))
        except (TypeError, ValueError):
            logging.getLogger("morrigan.config").warning("[voz_dono] limite não é número: usando 0.30")
    return c
