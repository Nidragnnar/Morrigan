"""Teste do painel com a janela de verdade (E5b).

Confere: a janela abre (WebView2), as 9 seções aparecem com dados (capturas), a página não teve
erro de script, cinco pedidos seguidos dão uma janela só, um segundo painel recusa abrir, memória e
processador com a janela parada, e que ao fechar a entrada não sobra nenhum processo (nem o WebView2).
E5c: histórico com busca, barra da personalidade gravando no config e habilidade desligada recusando.
E7: seção Computador (processador da Morrigan com ela aberta e depois fechada), tempo de cada pedido
de leitura, editor de rotinas gravando no config de teste e filtro do histórico por ação.

Uso: uv run python ferramentas/teste_painel.py
Capturas e relatório em amostras/painel_teste/. A Morrigan do teste usa dados inventados numa pasta
temporária; mesmo assim os seus arquivos (memória, lembretes, conversa, config.local.toml, painel.json,
painel.log e historico.jsonl) são copiados para .cache/backup/ antes e devolvidos no fim.
"""

import ctypes
import shutil
import subprocess
import sys
import tempfile
import time
from ctypes import wintypes
from datetime import datetime, timedelta
from pathlib import Path

import psutil
from PIL import ImageGrab

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "tests"))
from falsos import montar_morrigan  # noqa: E402

from morrigan import config, eventos  # noqa: E402
from morrigan import pc as pc_mod  # noqa: E402
from morrigan.comandos import Comando  # noqa: E402
from morrigan.executor import FRASE_DESLIGADA  # noqa: E402
from morrigan.historico import Historico  # noqa: E402
from morrigan.config import Config  # noqa: E402
from morrigan.corvo import win  # noqa: E402
from morrigan.painel.mensagens import SECOES  # noqa: E402
from morrigan.painel_atendente import Atendente  # noqa: E402
from morrigan.painel_ponte import PontePainel, _python  # noqa: E402

SAIDA = RAIZ / "amostras" / "painel_teste"
SEUS = ("memoria.json", "lembretes.json", "conversa.json", "config.local.toml", "painel.json", "painel.log",
        "historico.jsonl")
ORDEM = ("geral", "memorias", "conversas", "personalidade", "voz", "habilidades", "lembretes", "computador",
         "config", "diag")
u = ctypes.windll.user32
resultado: list[str] = []


def anotar(ok, texto):
    linha = f"[{'OK' if ok else 'FALHOU' if ok is False else 'INFO'}] {texto}"
    print(linha, flush=True)
    resultado.append(linha)


def guardar() -> Path:
    pasta = RAIZ / ".cache" / "backup" / f"painel-{datetime.now():%Y%m%d-%H%M%S}"
    pasta.mkdir(parents=True)
    for nome in SEUS:
        if (RAIZ / nome).exists():
            shutil.copy2(RAIZ / nome, pasta / nome)
    return pasta


def devolver(pasta: Path) -> None:
    for nome in SEUS:
        if (pasta / nome).exists():
            shutil.copy2(pasta / nome, RAIZ / nome)
        elif nome in ("painel.json", "painel.log", "historico.jsonl"):
            (RAIZ / nome).unlink(missing_ok=True)  # não existiam antes do teste


def familia(pid):
    """O pythonw do venv lança o Python de verdade, que lança o WebView2: todos são da família."""
    try:
        pr = psutil.Process(pid)
        return {pid} | {c.pid for c in pr.children(recursive=True)}
    except psutil.NoSuchProcess:
        return set()


def janelas(pid):
    achadas = []
    pids = familia(pid)
    Proc = ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)

    def cada(h, _):
        dono = wintypes.DWORD()
        u.GetWindowThreadProcessId(h, ctypes.byref(dono))
        titulo = ctypes.create_unicode_buffer(64)
        u.GetWindowTextW(h, titulo, 64)
        if dono.value in pids and u.IsWindowVisible(h) and titulo.value == "Morrigan":
            achadas.append(h)
        return True
    u.EnumWindows(Proc(cada), 0)
    return achadas


def esperar_janela(pid, timeout=20):
    fim = time.time() + timeout
    while time.time() < fim:
        js = janelas(pid)
        if js:
            return js[0]
        time.sleep(0.2)
    return None


def retangulo(h):
    r = wintypes.RECT()
    u.GetWindowRect(h, ctypes.byref(r))
    return r.left, r.top, r.right, r.bottom


def memoria_mb(pids):
    total = 0
    for p in pids:
        try:
            total += psutil.Process(p).memory_full_info().uss
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            pass
    return total / 2**20


def cpu(pids, segundos):
    procs = [psutil.Process(p) for p in pids if psutil.pid_exists(p)]
    antes = sum(sum(p.cpu_times()[:2]) for p in procs)
    time.sleep(segundos)
    depois = sum(sum(p.cpu_times()[:2]) for p in procs if p.is_running())
    usado = depois - antes
    return 100 * usado / segundos, 100 * usado / segundos / psutil.cpu_count()


def morrigan_de_teste(pasta: Path):
    """Morrigan sem modelos, com dados inventados (nada seu aparece nas capturas)."""
    cfg = Config()
    cfg.cidade = "Toledo"
    cfg.rotinas = {"modo trabalho": ["abre o bloco de notas", "volume 30"]}
    m = montar_morrigan(cfg, pasta)
    eventos.canal.assinar(m.registro.evento)
    mem = m.executor.memoria
    for t in ("Você prefere café sem açúcar", "Seu projeto é um jogo de plataforma", "Sua irmã se chama Ana",
              "Você treina às terças e quintas", "Meu jogo Kingdom of Ashes usa Godot"):
        mem.adicionar(t)
    a = Atendente(m, voz_teste=lambda c, f: None)
    for texto, quando in (("tirar a roupa da máquina", "hoje às 23:50"), ("pagar a luz", "amanhã às 9"),
                          ("beber água", "todo dia às 15")):
        a.atender({"pedido": "lembrete_criar", "id": 1, "texto": texto, "quando": quando})
    m.registro.anotar_troca("que horas são", "São 21 horas e 58 minutos.", "hora")
    m.registro.anotar_troca("quem foi Napoleão", "Um general francês, baixo só na lenda.")
    for acao, ok in (("abrir", True), ("clima", True), ("abrir", False)):
        m.registro.evento({"evento": "assistant.command_finished", "acao": acao, "ok": ok})
    m.registro.evento({"evento": "assistant.error", "tipo": "ReadTimeout"})
    # histórico inventado em 3 dias (E5c)
    agora = datetime.now()
    for dias, voce, ela, acao in ((2, "abre o bloco de notas", "Abrindo o Bloco de Notas.", "abrir"),
                                  (1, "como está o tempo", "Sol e 27 graus em Toledo.", "clima"),
                                  (1, "me conta uma curiosidade", "Corvos reconhecem rostos humanos.", ""),
                                  (0, "que horas são", "São 21 horas e 58 minutos.", "hora"),
                                  (0, "quem foi Napoleão", "Um general francês, baixo só na lenda.", "")):
        Historico(m.historico.arquivo, relogio=lambda d=dias: agora - timedelta(days=d)).anotar(voce, ela, acao)
    return m, a


def _ler_area() -> str | None:
    """Texto da área de transferência; None se tiver outra coisa (imagem, arquivos)."""
    import ctypes
    u32, k32 = ctypes.WinDLL("user32"), ctypes.WinDLL("kernel32")
    u32.GetClipboardData.restype = ctypes.c_void_p
    k32.GlobalLock.argtypes = [ctypes.c_void_p]
    k32.GlobalLock.restype = ctypes.c_wchar_p
    k32.GlobalUnlock.argtypes = [ctypes.c_void_p]
    if not u32.OpenClipboard(None):
        return None
    try:
        if u32.CountClipboardFormats() == 0:
            return ""
        if not u32.IsClipboardFormatAvailable(13) or u32.IsClipboardFormatAvailable(2)                 or u32.IsClipboardFormatAvailable(15):  # imagem ou arquivos: não mexe
            return None
        h = u32.GetClipboardData(13)
        texto = k32.GlobalLock(h) or ""
        k32.GlobalUnlock(h)
        return texto
    finally:
        u32.CloseClipboard()


def conferir_copiar() -> tuple[bool | None, str]:
    from morrigan.painel.janela import Api
    antes = _ler_area()
    if antes is None:
        return None, "copiar: pulado (sua área de transferência tem imagem ou arquivos)"
    try:
        amostra = "Relatório da Morrigan — ação ✓ " + "ã" * 3000
        foi = Api(None).copiar(amostra)
        lido = _ler_area()
        return foi and lido == amostra, f"copiar relatório: {len(amostra)} caracteres com acento chegaram iguais"
    finally:
        Api(None).copiar(antes)  # devolve o seu texto


def main():
    SAIDA.mkdir(parents=True, exist_ok=True)
    win.per_monitor_dpi()
    backup = guardar()
    anotar(None, f"cópia dos seus dados em {backup.relative_to(RAIZ)}")
    tmp = Path(tempfile.mkdtemp(prefix="painel_teste_"))
    config.RAIZ = tmp  # o que o painel gravar vai para o config.local.toml da pasta de teste
    pc_mod.volume_definir = lambda v: v  # nada de mexer no volume do seu PC
    ponte = None
    try:
        m, atendente = morrigan_de_teste(tmp)
        ponte = PontePainel(m.cfg, atendente)
        eventos.canal.assinar(ponte.receber)
        t0 = time.time()
        ponte.abrir()
        p = ponte._proc
        h = esperar_janela(p.pid)
        anotar(h is not None, f"janela do painel apareceu ({time.time() - t0:.1f} s)")
        if not h:
            return
        time.sleep(4)  # página, fontes e primeiro resumo

        # cinco pedidos seguidos: continua uma janela só, mesmo processo
        for _ in range(5):
            ponte.abrir()
        time.sleep(1.5)
        anotar(len(janelas(p.pid)) == 1 and ponte._proc is p, "5 pedidos seguidos: uma janela só")

        # um segundo painel aberto à mão desiste (uma instância só)
        outro = subprocess.Popen([_python(), "-m", "morrigan.painel", "--espera", "0"], cwd=RAIZ,
                                 stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        try:
            codigo = outro.wait(timeout=15)
        except subprocess.TimeoutExpired:
            outro.kill()
            codigo = None
        anotar(codigo == 0 and len(janelas(p.pid)) == 1, f"segundo painel recusou abrir (saiu com {codigo})")

        # estados ao vivo no vitral
        for est in ("ouvindo", "pensando", "falando", "jogo", "esperando"):
            eventos.canal.publicar("assistant.state_changed", estado=est)
            time.sleep(1.2)
            if est in ("pensando", "falando"):
                r = retangulo(h)
                ImageGrab.grab(bbox=r, all_screens=True).save(SAIDA / f"estado-{est}.png")

        for secao in ORDEM:
            assert secao in SECOES
            ponte.abrir(secao)
            time.sleep(2.0 if secao == "diag" else 1.4)
            r = retangulo(h)
            ImageGrab.grab(bbox=r, all_screens=True).save(SAIDA / f"secao-{secao}.png")
        anotar(None, f"capturas das {len(ORDEM)} seções; janela {r[2] - r[0]}x{r[3] - r[1]} em ({r[0]},{r[1]})")

        # E7: quanto cada pedido de leitura leva (a troca de seção espera por ele)
        tempos = {}
        for nome, campos in (("resumo", {}), ("memorias", {}), ("lembretes", {}), ("rotinas", {}),
                             ("historico", {"busca": "", "tipo": "todos", "antes": "", "acao": ""}),
                             ("computador", {}), ("diagnostico", {})):
            t0 = time.perf_counter()
            ok = atendente.atender({"pedido": nome, "id": 9, **campos})["ok"]
            tempos[nome] = (time.perf_counter() - t0) * 1000 if ok else None
        anotar(all(v is not None for v in tempos.values()),
               "pedidos de leitura: " + ", ".join(f"{k} {v:.0f} ms" if v is not None else f"{k} FALHOU"
                                                   for k, v in tempos.items()))
        # E7: histórico por ação e editor de rotinas
        r = atendente.atender({"pedido": "historico", "id": 1, "busca": "", "tipo": "todos", "antes": "", "acao": "clima"})
        achadas = [t["voce"] for d in r["dados"]["dias"] for t in d["trocas"]] if r["ok"] else []
        anotar(achadas == ["como está o tempo"], f"histórico só com a ação \"clima\" achou {achadas}")
        r = atendente.atender({"pedido": "rotina_salvar", "id": 1, "nome": "modo foco",
                               "passos": ["volume em 20", "quais são meus lembretes"], "antigo": ""})
        local = (tmp / "config.local.toml").read_text(encoding="utf-8") if (tmp / "config.local.toml").exists() else ""
        anotar(r["ok"] and '"modo foco"' in local and "modo foco" in m.cfg.rotinas,
               "editor de rotinas gravou \"modo foco\" no config de teste")
        r = atendente.atender({"pedido": "rotina_salvar", "id": 1, "nome": "x", "passos": ["faz um bolo"], "antigo": ""})
        anotar(not r["ok"], f"passo que ela não entende recusado: {r.get('erro', '')[:80]}")
        # E7: seção Computador aberta (atualiza a cada 2 s) e depois fechada (para de pedir)
        eu = psutil.Process()
        ponte.abrir("computador")
        time.sleep(3)
        antes = eu.cpu_times()
        total, _ = cpu(familia(p.pid), 10)
        meu = (sum(eu.cpu_times()[:2]) - sum(antes[:2])) * 10
        anotar(None, f"Computador aberta (10 s): Morrigan {meu:.1f}% de um núcleo, janela {total:.1f}%")
        ponte.abrir("geral")
        time.sleep(3)
        antes = eu.cpu_times()
        total, _ = cpu(familia(p.pid), 10)
        meu2 = (sum(eu.cpu_times()[:2]) - sum(antes[:2])) * 10
        anotar(meu2 < meu, f"depois de sair dela (10 s): Morrigan {meu2:.1f}% de um núcleo, janela {total:.1f}%")

        # E5c: busca no histórico, barra da personalidade e habilidade desligada
        r = atendente.atender({"pedido": "historico", "id": 1, "busca": "napoleao", "tipo": "todos", "antes": ""})
        achadas = [t["voce"] for d in r["dados"]["dias"] for t in d["trocas"]] if r["ok"] else []
        anotar(achadas == ["quem foi Napoleão"], f"busca \"napoleao\" no histórico achou {achadas}")
        r = atendente.atender({"pedido": "config_mudar", "id": 2, "chave": "personalidade.sarcasmo", "valor": 4})
        local = (tmp / "config.local.toml").read_text(encoding="utf-8") if (tmp / "config.local.toml").exists() else ""
        anotar(r["ok"] and "sarcasmo = 4" in local and m.cfg.sarcasmo == 4, "barra do sarcasmo gravou no config de teste")
        atendente.atender({"pedido": "config_mudar", "id": 3, "chave": "habilidades.desligadas", "valor": ["midia"]})
        resposta = m.executor.executar(Comando("volume_definir", valor=30))
        anotar(resposta == FRASE_DESLIGADA, f"Mídia desligada: \"volume 30\" respondeu \"{resposta}\"")
        ponte.abrir("habilidades")
        time.sleep(1.4)
        ImageGrab.grab(bbox=retangulo(h), all_screens=True).save(SAIDA / "secao-habilidades-midia-desligada.png")

        # E6: "Copiar relatório" copia pela área de transferência do Windows (a sua é guardada e devolvida)
        anotar(*conferir_copiar())

        ponte.abrir("geral")
        time.sleep(3)
        pids = familia(p.pid)
        nomes = sorted({psutil.Process(x).name() for x in pids if psutil.pid_exists(x)})
        total, pc = cpu(pids, 10)
        anotar(None, f"aberto e parado na Visão geral (10 s): {memoria_mb(pids):.0f} MB só dele (USS), "
                     f"{total:.1f}% de um núcleo ({pc:.2f}% do PC); processos: {len(pids)} ({', '.join(nomes)})")

        # fechar: fim da entrada, nada pode sobrar
        vivos = [psutil.Process(x) for x in pids if psutil.pid_exists(x)]
        t1 = time.time()
        ponte.parar()
        _, sobra = psutil.wait_procs(vivos, timeout=5)
        anotar(not sobra, f"fim da entrada fechou o painel e o WebView2 ({time.time() - t1:.1f} s, sobrou {len(sobra)})")
        for s in sobra:
            s.kill()

        # registro do painel: sem erro de script nem exceção
        texto = (RAIZ / "painel.log").read_text(encoding="utf-8", errors="replace")
        (SAIDA / "painel.log").write_text(texto, encoding="utf-8")
        erros = [x for x in texto.splitlines() if "erro na página" in x or "Traceback" in x or " ERROR " in x]
        anotar(not erros, f"página sem erro de script nem exceção no painel.log ({len(erros)})")
        for x in erros[:5]:
            anotar(None, x[:200])
    finally:
        if ponte is not None:
            ponte.parar()
        devolver(backup)
        shutil.rmtree(tmp, ignore_errors=True)
        anotar(None, "seus dados devolvidos")
        (SAIDA / "relatorio.txt").write_text("\n".join(resultado) + "\n", encoding="utf-8")
        print("capturas e relatório em", SAIDA)


if __name__ == "__main__":
    main()
