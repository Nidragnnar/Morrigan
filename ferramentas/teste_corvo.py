"""Teste do corvo com a janela de verdade (E5a).

Confere: estilos da janela (fora da barra de tarefas, não rouba foco, por cima), clique passando
pela parte transparente, clique no corvo pedindo "ouvir" sem roubar o foco, capturas de cada
estado, CPU e memória (pousado e voando), saída pelo fim da entrada e quando o "pai" morre à força.

Uso: uv run python ferramentas/teste_corvo.py
Capturas e relatório em amostras/corvo_teste/. Usa outra trava e outro corvo.json (não mexe no seu).
"""

import ctypes
import json
import subprocess
import sys
import threading
import time
from ctypes import wintypes
from pathlib import Path

import psutil
from PIL import ImageGrab

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from morrigan.corvo import sprites, win  # noqa: E402

SAIDA = RAIZ / "amostras" / "corvo_teste"
TRAVA = "Local\\MorriganCorvoRoteiro"
u = ctypes.windll.user32
u.WindowFromPoint.restype = wintypes.HWND
u.WindowFromPoint.argtypes = [wintypes.POINT]
u.GetAncestor.restype = wintypes.HWND
u.GetForegroundWindow.restype = wintypes.HWND
resultado: list[str] = []


def anotar(ok, texto):
    linha = f"[{'OK' if ok else 'FALHOU' if ok is False else 'INFO'}] {texto}"
    print(linha, flush=True)
    resultado.append(linha)


def abrir(extra=()):
    return subprocess.Popen([sys.executable, "-m", "morrigan.corvo", "--trava", TRAVA, "--espera", "0",
                             "--posicao", str(SAIDA / "corvo.json"), *extra],
                            stdin=subprocess.PIPE, stdout=subprocess.PIPE, cwd=RAIZ)


def mandar(p, **ev):
    p.stdin.write((json.dumps(ev) + "\n").encode())
    p.stdin.flush()


def familia(pid):
    """O python.exe do venv só lança o Python de verdade: a janela é do processo filho."""
    try:
        pr = psutil.Process(pid)
        return {pid} | {c.pid for c in pr.children(recursive=True)}
    except psutil.NoSuchProcess:
        return set()


def real(pid):
    filhos = familia(pid) - {pid}
    return psutil.Process(max(filhos)) if filhos else psutil.Process(pid)


def janela_de(pid, timeout=8):
    achada = []
    Proc = ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)

    def cada(h, _):
        dono = wintypes.DWORD()
        u.GetWindowThreadProcessId(h, ctypes.byref(dono))
        if dono.value in pids and u.IsWindowVisible(h):
            achada.append(h)
        return True
    fim = time.time() + timeout
    while time.time() < fim:
        pids = familia(pid)
        achada.clear()
        u.EnumWindows(Proc(cada), 0)
        if achada:
            return achada[0]
        time.sleep(0.2)
    return None


def retangulo(h):
    r = wintypes.RECT()
    u.GetWindowRect(h, ctypes.byref(r))
    return r.left, r.top, r.right, r.bottom


def de_quem(x, y):
    h = u.WindowFromPoint(wintypes.POINT(x, y))
    return u.GetAncestor(h, 2) if h else None  # GA_ROOT


def ponto_do_corpo(f):
    q = sprites.quadros("parado", f)[0]
    a = q.getchannel("A").load()
    cx, cy = q.width // 2, round(sprites.PE * f) // 2
    for r in range(0, max(q.size)):
        for dx in range(-r, r + 1):
            for dy in (-r, r):
                x, y = cx + dx, cy + dy
                if 0 <= x < q.width and 0 <= y < q.height and a[x, y]:
                    return x, y
    return cx, cy


def clicar(x, y):
    antes = wintypes.POINT()
    u.GetCursorPos(ctypes.byref(antes))
    u.SetCursorPos(x, y)
    time.sleep(0.05)
    u.mouse_event(0x0002, 0, 0, 0, 0)  # esquerdo aperta
    time.sleep(0.05)
    u.mouse_event(0x0004, 0, 0, 0, 0)  # solta
    time.sleep(0.05)
    u.SetCursorPos(antes.x, antes.y)


def cpu(proc, segundos):
    pr = real(proc.pid)
    t0 = sum(pr.cpu_times()[:2])
    time.sleep(segundos)
    usado = sum(pr.cpu_times()[:2]) - t0
    return 100 * usado / segundos, 100 * usado / segundos / psutil.cpu_count()


def main():
    SAIDA.mkdir(parents=True, exist_ok=True)
    (SAIDA / "corvo.json").unlink(missing_ok=True)
    win.per_monitor_dpi()
    frente = u.GetForegroundWindow()
    p = abrir()
    pedidos = []
    threading.Thread(target=lambda: [pedidos.append(json.loads(x)) for x in p.stdout], daemon=True).start()
    h = janela_de(p.pid)
    anotar(h is not None, "janela do corvo apareceu")
    if not h:
        p.kill()
        return
    time.sleep(1.5)
    anotar(u.GetForegroundWindow() == frente, "abrir o corvo não roubou o foco")
    ex = win.estilos_de(h)
    for nome, bit in (("fora da barra de tarefas (TOOLWINDOW)", win.WS_EX_TOOLWINDOW),
                      ("não ativa (NOACTIVATE)", win.WS_EX_NOACTIVATE), ("sempre por cima (TOPMOST)", win.WS_EX_TOPMOST),
                      ("camada transparente (LAYERED)", 0x80000)):
        anotar(bool(ex & bit), nome)
    esq, topo, dir_, base = retangulo(h)
    mon = win.monitores()
    escala = next((m.escala for m in mon if m.area[0] <= esq < m.area[2]), 1.0)
    f = sprites.fator(2, escala)
    anotar(None, f"janela {dir_ - esq}x{base - topo} em ({esq},{topo}); monitores: {mon}")
    anotar(de_quem(esq + 1, topo + 1) != h, "clique no canto transparente passa para o que está atrás")
    bx, by = ponto_do_corpo(f)
    corpo = (esq + bx, topo + by)
    if de_quem(*corpo) == h:
        clicar(*corpo)
        time.sleep(0.5)
        anotar(pedidos == [{"pedido": "painel"}], f"clique no corvo pediu o painel ({pedidos})")
        anotar(u.GetForegroundWindow() == frente, "clicar no corvo não roubou o foco")
    else:
        anotar(False, "não achei o corpo do corvo para clicar (não cliquei em nada)")

    def captura(nome):
        r = retangulo(h)
        ImageGrab.grab(bbox=(r[0] - 60, r[1] - 60, r[2] + 60, r[3] + 20), all_screens=True).save(SAIDA / f"corvo-{nome}.png")
    captura("parado")
    for est in ("ouvindo", "falando"):
        mandar(p, evento="assistant.state_changed", estado=est)
        time.sleep(1.0)
        captura(est)
    mandar(p, evento="assistant.state_changed", estado="esperando")
    time.sleep(1)
    mem = real(p.pid).memory_info().rss / 2**20
    anotar(mem < 40, f"memória {mem:.1f} MB (meta < 40)")
    bruto, normal = cpu(p, 20)
    anotar(normal < 0.5, f"CPU pousado 20 s: {bruto:.2f}% de um núcleo = {normal:.3f}% do PC (meta < 0,5%)")
    # E7: com o mouse perto ele vira e prepara os quadros espelhados uma vez (~75 ms), e o virar de
    # cabeça (a cada 8 a 20 s) também na primeira vez; mais dois trechos mostram o custo de sempre
    for i in (2, 3):
        bruto, normal = cpu(p, 20)
        anotar(normal < 0.5, f"CPU pousado, trecho {i} de 20 s: {bruto:.2f}% de um núcleo = {normal:.3f}% do PC")
    # voando: pensando faz uma volta; executando troca de poleiro
    t0 = time.time()
    pr = real(p.pid)
    c0 = sum(pr.cpu_times()[:2])
    voos = 0
    while time.time() - t0 < 10:
        mandar(p, evento="assistant.state_changed", estado="pensando")
        time.sleep(0.8)
        if voos == 0:
            captura("pensando")
        mandar(p, evento="assistant.state_changed", estado="esperando")
        time.sleep(1.6)
        voos += 1
    usado = sum(pr.cpu_times()[:2]) - c0
    seg = time.time() - t0
    anotar(None, f"CPU voando ~10 s ({voos} voltas): {100 * usado / seg:.2f}% de um núcleo = "
                 f"{100 * usado / seg / psutil.cpu_count():.3f}% do PC")
    mandar(p, evento="assistant.game_mode_changed", ligado=True)
    time.sleep(4)
    captura("jogo")
    r = retangulo(h)
    principal = next(m for m in mon if m.principal)
    anotar(r[2] > principal.area[2] - 200, f"modo jogo: foi para o canto direito ({r})")
    mandar(p, evento="assistant.game_mode_changed", ligado=False)
    t0 = time.time()
    p.stdin.close()
    try:
        cod = p.wait(timeout=8)
        anotar(cod == 0, f"fim da entrada: saiu em {time.time() - t0:.1f} s (código {cod})")
    except subprocess.TimeoutExpired:
        p.kill()
        anotar(False, "fim da entrada: não saiu em 8 s")

    # o "pai" morre à força (Morrigan travou ou foi fechada no Gerenciador de Tarefas)
    pai = subprocess.Popen([sys.executable, "-c",
                            "import subprocess,sys,time;"
                            f"p=subprocess.Popen([sys.executable,'-m','morrigan.corvo','--trava',r'{TRAVA}','--espera','0',"
                            f"'--posicao',r'{SAIDA / 'corvo.json'}'],stdin=subprocess.PIPE);"
                            "print(p.pid,flush=True);time.sleep(120)"],
                           stdout=subprocess.PIPE, cwd=RAIZ)
    filho = int(pai.stdout.readline())
    janela_de(filho)
    time.sleep(1)
    vivos = [psutil.Process(x) for x in familia(filho)]
    pai.kill()
    t0 = time.time()
    _, sobra = psutil.wait_procs(vivos, timeout=8)
    if sobra:
        for x in sobra:
            x.kill()
        anotar(False, "pai morto à força: o corvo ficou órfão (matei)")
    else:
        anotar(True, f"pai morto à força: o corvo saiu sozinho em {time.time() - t0:.1f} s")
    (SAIDA / "relatorio.txt").write_text("\n".join(resultado) + "\n", encoding="utf-8")
    print("capturas e relatório em", SAIDA)


if __name__ == "__main__":
    main()
