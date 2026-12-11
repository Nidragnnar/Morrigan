"""Teste guiado com a SUA voz: mede se a Morrigan te entende de verdade.

Mostra uma frase, toca o bipe, você fala. Mede (sem executar nada!):
- se ela reconheceu o nome "Morrigan" (e se NÃO acordou nas frases sem o nome);
- se entendeu o comando certo;
- quanto das palavras acertou e quanto tempo levou;
- (E6) a mesma gravação cortada dos dois jeitos: com o detector de voz (Silero) e só pelo volume,
  para comparar acerto e quanto antes cada um percebeu que você terminou.

Feche a Morrigan antes (ícone M > Sair): senão ela também ouve e obedece.
O relatório e as gravações ficam em .cache\\teste-voz (só no seu PC).

Uso: dois cliques em ferramentas\\testar_minha_voz.bat
     (--simular: usa a voz da Morrigan no lugar do microfone, para testar o roteiro)
"""

from __future__ import annotations

import collections
import difflib
import json
import sys
import time
import wave
from datetime import datetime
from pathlib import Path

import numpy as np

from morrigan.comandos import normalizar, remover_ativacao
from morrigan.roteador import acordou, interpretar
from morrigan.config import RAIZ, carregar
from morrigan.ouvido import QUADRO, TAXA, Cortador, FonteArquivo, Microfone, Transcritor, detector_da_config

# (frase para ler, deve acordar?, ação esperada; "conversa" = vai para o cérebro; "" = só o nome)
FRASES = [
    ("Morrigan, que horas são?", True, "hora"),
    ("Morrigan, abre o bloco de notas.", True, "abrir"),
    ("Morrigan, aumenta o volume em vinte.", True, "volume_subir"),
    ("Morrigan, pausa a música.", True, "midia_pausar"),
    ("Morrigan, me lembra amanhã às nove de pagar a conta.", True, "agendar"),
    ("Morrigan, timer do arroz de dez minutos.", True, "timer"),
    ("Morrigan, quanto é dezessete vezes vinte e três?", True, "calcular"),
    ("Morrigan, quantos dias faltam para o Natal?", True, "datas"),
    ("Morrigan, como está o tempo?", True, "clima"),
    ("Morrigan, pesquisa receita de bolo de cenoura.", True, "pesquisar"),
    ("Morrigan, toca lofi no YouTube.", True, "youtube"),
    ("Morrigan, converte dez milhas em quilômetros.", True, "converter"),
    ("Morrigan, quanto está o dólar?", True, "cotacao"),
    ("Morrigan, muda para o Chrome.", True, "focar"),
    ("Morrigan, lembra que eu prefiro café sem açúcar.", True, "memorizar"),
    ("Morrigan, qual é a capital da França?", True, "conversa"),
    ("Ei Morrigan, bom dia!", True, "resumo"),
    ("Morrigan.", True, ""),
    ("Hoje eu fui ao mercado comprar pão.", False, ""),
    ("O Morgan chegou atrasado na reunião.", False, ""),
    ("Mortadela com queijo é muito bom.", False, ""),
]

PASTA = RAIZ / ".cache" / "teste-voz"


def palavras(a: str, b: str) -> float:
    """Semelhança por palavras (números escritos ou por extenso contam diferente: é só referência)."""
    return difflib.SequenceMatcher(None, normalizar(a).split(), normalizar(b).split()).ratio()


def salvar_wav(arq: Path, audio: np.ndarray) -> None:
    with wave.open(str(arq), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(TAXA)
        w.writeframes((np.clip(audio, -1, 1) * 32767).astype(np.int16).tobytes())


class Gravador:
    """Passa os quadros adiante e guarda uma cópia (para cortar a mesma fala do outro jeito)."""

    def __init__(self, fonte) -> None:
        self.fonte, self.quadros = fonte, []

    def ler(self, timeout: float = 0.1):
        q = self.fonte.ler(timeout)
        if q is not None:
            self.quadros.append(q)
        return q

    def limpar(self) -> None:
        self.fonte.limpar()


class Lista:
    """Toca de novo os quadros gravados, contando quantos foram lidos."""

    def __init__(self, quadros) -> None:
        self._q = collections.deque(quadros)
        self.lidos = 0

    def ler(self, timeout: float = 0.1):
        if not self._q:
            return None
        self.lidos += 1
        return self._q.popleft()

    def limpar(self) -> None:
        pass


def cortar_so_volume(quadros, ruido: float, cfg) -> tuple[np.ndarray | None, int]:
    """O jeito antigo (só volume) na mesma gravação: (áudio, quadros lidos até o fim da fala)."""
    c = Cortador(cfg)
    c.ruido = ruido
    f, audio = Lista(quadros), None
    while audio is None and f._q:
        audio = c.proxima_fala(f)
    return audio, f.lidos


def avaliar(frase: str, deve_acordar: bool, acao_esperada: str, texto: str, cfg,
            confianca: float | None = None, antigo: bool = False) -> dict:
    # antigo: a regra de antes do E6 (qualquer grafia da config acorda, sem olhar a confiança)
    if antigo:
        chamou, resto = remover_ativacao(texto, cfg.palavras_ativacao)
    else:
        chamou, resto = acordou(texto, cfg.palavras_ativacao, confianca)
    cmd = interpretar(resto) if (chamou and resto) else None
    acao = cmd.acao if cmd else ("conversa" if (chamou and resto) else "")
    acordou_ok = chamou == deve_acordar
    acao_ok = (acao == acao_esperada) if deve_acordar else True
    return {"chamou": chamou, "resto": resto, "acao": acao, "acordou_ok": acordou_ok,
            "acao_ok": acao_ok, "ok": acordou_ok and acao_ok}


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    simular = "--simular" in sys.argv
    cfg = carregar()
    PASTA.mkdir(parents=True, exist_ok=True)
    carimbo = datetime.now().strftime("%Y%m%d-%H%M%S")
    pasta_audio = PASTA / carimbo
    pasta_audio.mkdir()

    print("=" * 64)
    print("  Teste guiado: a Morrigan entende a sua voz?")
    print("=" * 64)
    print("Nada é executado: nenhum programa abre, nada desliga.")
    print("Fale do jeito de sempre, na distância de sempre do microfone.\n")
    print("Carregando o reconhecimento de fala...")
    ouvido = Transcritor(cfg)
    cortador = Cortador(cfg, detector=detector_da_config(cfg))

    if simular:
        from morrigan.voz import Voz
        cfg_voz = carregar()
        cfg_voz.motor_voz = "piper"
        voz = Voz(cfg_voz)
        mic = None
    else:
        from morrigan.voz import bipe
        mic = Microfone(cfg.microfone)
        print(f"Microfone: {mic.dispositivo}")
        # Ruído do ambiente: 3 s de silêncio.
        input("\nPasso 1: fique em SILÊNCIO por 3 segundos. Aperte Enter para começar...")
        mic.limpar()
        quadros, fim = [], time.monotonic() + 3
        while time.monotonic() < fim:
            q = mic.ler()
            if q is not None:
                quadros.append(q)
        fundo = np.concatenate(quadros).astype(np.float32) if quadros else np.zeros(1, np.float32)
        ruido = float(np.sqrt(np.mean(fundo ** 2)))
        cortador.ruido = ruido
        print(f"   Ruído do ambiente: {ruido:.0f} (limiar de fala usado: {cortador.limiar():.0f})")
        print("\nPasso 2: para cada frase, aperte Enter, espere o BIPE e leia a frase em voz alta.")
        print("   (digite p + Enter para pular uma frase, s + Enter para sair)")

    resultados = []
    for i, (frase, deve_acordar, esperada) in enumerate(FRASES, 1):
        print(f"\n[{i}/{len(FRASES)}]  \"{frase}\"")
        if simular:
            a, taxa = voz.sintetizar(frase)
            n = int(len(a) * TAXA / taxa)
            a16 = np.interp(np.linspace(0, len(a) - 1, n), np.arange(len(a)), a).astype(np.int16)
            fonte = FonteArquivo(a16)
        else:
            r = input("   Enter para falar > ").strip().lower()
            if r == "s":
                break
            if r == "p":
                continue
            mic.limpar()
            bipe()
            time.sleep(0.15)
            mic.limpar()  # não grava o fim do bipe
            fonte = mic
        ruido0, grav = cortador.ruido, Gravador(fonte)
        audio, limite = None, time.monotonic() + 8
        while audio is None and time.monotonic() < limite:  # barulho sem voz é descartado: escuta de novo
            audio = cortador.proxima_fala(grav, espera_max=max(0.5, limite - time.monotonic()))
            if simular and not fonte._quadros:
                break
        lidos_novo = len(grav.quadros)
        for _ in range(60):  # mais 1,8 s: o jeito antigo pode precisar de mais áudio para terminar
            grav.ler()
        if audio is None:
            print("   -> não ouvi nada (fale mais alto ou mais perto do microfone)")
            resultados.append({"frase": frase, "ouviu": False, "ok": False})
            continue
        t0 = time.monotonic()
        texto = ouvido.transcrever(audio)
        dt = time.monotonic() - t0
        confianca = ouvido.confianca
        av = avaliar(frase, deve_acordar, esperada, texto, cfg, confianca)
        # O mesmo áudio cortado só pelo volume (como antes do E6).
        velho, lidos_velho = cortar_so_volume(grav.quadros, ruido0, cfg)
        if velho is not None and np.array_equal(velho, audio):
            texto_velho = texto
            av_velho = avaliar(frase, deve_acordar, esperada, texto, cfg, antigo=True)
        elif velho is not None:
            texto_velho = ouvido.transcrever(velho)
            av_velho = avaliar(frase, deve_acordar, esperada, texto_velho, cfg, antigo=True)
        else:
            texto_velho, av_velho = "", {"ok": False, "acao_ok": False, "chamou": False}
        antes_s = (lidos_velho - lidos_novo) * QUADRO / TAXA if velho is not None else None
        # Só pelo volume nem terminou na gravação (barulho): a vantagem real é maior que a medida.
        nao_terminou = velho is not None and lidos_velho >= len(grav.quadros)
        sim = palavras(frase, texto)
        nivel = float(np.sqrt(np.mean((audio * 32768) ** 2)))
        salvar_wav(pasta_audio / f"{i:02d}.wav", audio)
        marca = "OK " if av["ok"] else "ERRO"
        print(f"   ouvi:  \"{texto}\"")
        detalhe = (f"acordou={'sim' if av['chamou'] else 'não'}"
                   + (f", comando={av['acao'] or '(só o nome)'}" if av["chamou"] else "")
                   + f", palavras {100 * sim:.0f}%, {dt:.1f}s")
        print(f"   [{marca}] {detalhe}")
        if texto_velho != texto or antes_s:
            print(f"   só volume: [{'OK ' if av_velho['ok'] else 'ERRO'}] \"{texto_velho}\""
                  + (f"; o detector terminou {antes_s:+.2f}s antes" if antes_s is not None else "")
                  + (" (só volume nem tinha terminado: o barulho não deixava)" if nao_terminou else ""))
        resultados.append({"frase": frase, "ouviu": True, "texto": texto, "deve_acordar": deve_acordar,
                           "esperada": esperada, **av, "palavras": round(sim, 3),
                           "confianca": None if confianca is None else round(confianca, 2),
                           "so_volume": {"texto": texto_velho, "ok": av_velho["ok"], "acao_ok": av_velho["acao_ok"],
                                         "chamou": av_velho["chamou"], "nao_terminou": nao_terminou,
                                         "detector_terminou_antes_s": None if antes_s is None else round(antes_s, 2)},
                           "segundos_reconhecimento": round(dt, 2), "duracao_fala": round(len(audio) / TAXA, 2),
                           "nivel_voz": round(nivel)})
    if mic:
        mic.fechar()

    feitos = [r for r in resultados if r.get("ouviu")]
    if not resultados:
        print("\nNenhuma frase testada.")
        return 1
    com_nome = [r for r in feitos if r["deve_acordar"]]
    sem_nome = [r for r in feitos if not r["deve_acordar"]]
    resumo = {
        "quando": carimbo, "simulado": simular, "modelo_ouvido": cfg.modelo_ouvido,
        "frases": len(resultados), "nao_ouviu": len(resultados) - len(feitos),
        "acordou_quando_devia": f"{sum(r['chamou'] for r in com_nome)}/{len(com_nome)}",
        "acordou_por_engano": f"{sum(r['chamou'] for r in sem_nome)}/{len(sem_nome)}",
        "comando_certo": f"{sum(r['acao_ok'] for r in com_nome)}/{len(com_nome)}",
        "so_volume_comando_certo": f"{sum(r['so_volume']['acao_ok'] for r in com_nome)}/{len(com_nome)}",
        "so_volume_acordou_por_engano": f"{sum(r['so_volume']['chamou'] for r in sem_nome)}/{len(sem_nome)}",
        "detector_terminou_antes_media_s": round(float(np.mean(
            [r["so_volume"]["detector_terminou_antes_s"] for r in feitos
             if r["so_volume"]["detector_terminou_antes_s"] is not None] or [0.0])), 2),
        "palavras_media": f"{100 * sum(r['palavras'] for r in feitos) / max(1, len(feitos)):.0f}%",
        "tempo_medio": f"{sum(r['segundos_reconhecimento'] for r in feitos) / max(1, len(feitos)):.1f}s",
        "ruido_ambiente": None if simular else round(cortador.ruido),
    }
    (PASTA / f"relatorio-{carimbo}.json").write_text(
        json.dumps({"resumo": resumo, "resultados": resultados}, ensure_ascii=False, indent=1), encoding="utf-8")

    print("\n" + "=" * 64)
    print("  Resultado")
    print("=" * 64)
    print(f"  Acordou quando chamada:   {resumo['acordou_quando_devia']}")
    print(f"  Acordou por engano:       {resumo['acordou_por_engano']}  (frases sem o nome)")
    print(f"  Entendeu o comando certo: {resumo['comando_certo']}")
    print(f"  Palavras certas (média):  {resumo['palavras_media']}")
    print(f"  Tempo do reconhecimento:  {resumo['tempo_medio']} por frase")
    print(f"  Só pelo volume (antes):   comando certo {resumo['so_volume_comando_certo']}, "
          f"acordou por engano {resumo['so_volume_acordou_por_engano']}")
    print(f"  O detector percebeu o fim {resumo['detector_terminou_antes_media_s']:+.2f}s antes (média; + = mais rápido)")
    if resumo["nao_ouviu"]:
        print(f"  Não ouviu:                {resumo['nao_ouviu']} frase(s)")
    print(f"\nRelatório salvo em: {PASTA / f'relatorio-{carimbo}.json'}")
    print("Avise o Claude que terminou: ele analisa e ajusta a Morrigan para a sua voz.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
