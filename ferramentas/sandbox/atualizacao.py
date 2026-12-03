"""Teste de atualização (roda DENTRO da Sandbox, na pasta da Morrigan instalada).

semear PASTA_RESULTADOS: cria dados de um usuário (memória, lembrete, histórico, ajustes) com as
    próprias classes da Morrigan e guarda a impressão digital de cada arquivo.
conferir PASTA_RESULTADOS VERSAO: depois da versão nova por cima, confere que nada se perdeu.
Grava atualizacao.json na pasta de resultados; sai com 1 se algo falhou.
"""

import hashlib
import json
import sys
from datetime import datetime, timedelta
from pathlib import Path

RAIZ = Path.cwd()
sys.path.insert(0, str(RAIZ))
DADOS = ("memoria.json", "lembretes.json", "historico.jsonl", "config.local.toml")
AJUSTES = {("clima", "cidade"): "Toledo", ("personalidade", "sarcasmo"): 3, ("corvo", "tamanho"): 3}


def _digitais() -> dict:
    return {n: hashlib.sha256((RAIZ / n).read_bytes()).hexdigest() if (RAIZ / n).exists() else None
            for n in DADOS}


def semear(res: Path) -> int:
    from morrigan.agenda import Agenda
    from morrigan.config import salvar_valor
    from morrigan.historico import Historico
    from morrigan.memoria import Memoria
    Memoria(RAIZ / "memoria.json").adicionar("Você prefere chá sem açúcar")
    ag = Agenda(RAIZ / "lembretes.json", avisar=lambda f: None)
    ag.adicionar(datetime.now() + timedelta(days=30), "pagar a luz")
    ag.parar()
    Historico(RAIZ / "historico.jsonl").anotar("quem foi Napoleão", "Um general francês.")
    for (secao, chave), valor in AJUSTES.items():
        salvar_valor(secao, chave, valor)
    d = _digitais()
    (res / "antes.json").write_text(json.dumps(d, indent=1), encoding="utf-8")
    faltam = [n for n, h in d.items() if h is None]
    print("semeado:", ", ".join(n for n in d if d[n]), "| faltam:", faltam)
    return 1 if faltam else 0


def conferir(res: Path, versao: str) -> int:
    import morrigan
    from morrigan.agenda import Agenda
    from morrigan.config import carregar
    from morrigan.historico import Historico
    from morrigan.memoria import Memoria
    antes = json.loads((res / "antes.json").read_text(encoding="utf-8"))
    depois = _digitais()
    r = {"versao": morrigan.__version__}
    r["arquivos_iguais"] = {n: antes[n] == depois[n] for n in ("memoria.json", "lembretes.json", "historico.jsonl")}
    r["memoria"] = any("chá sem açúcar" in str(m) for m in Memoria(RAIZ / "memoria.json").listar())
    ag = Agenda(RAIZ / "lembretes.json", avisar=lambda f: None)
    r["lembrete"] = [i.texto for i in ag.listar()] == ["pagar a luz"]
    ag.parar()
    r["historico"] = [t.voce for d in Historico(RAIZ / "historico.jsonl").buscar()["dias"] for t in d["trocas"]] \
        == ["quem foi Napoleão"]
    cfg = carregar()
    r["ajustes"] = {"cidade": cfg.cidade == "Toledo", "sarcasmo": cfg.sarcasmo == 3,
                    "corvo_tamanho": cfg.corvo_tamanho == 3}
    ok = (r["versao"] == versao and all(r["arquivos_iguais"].values()) and r["memoria"] and r["lembrete"]
          and r["historico"] and all(r["ajustes"].values()))
    r["ok"] = ok
    (res / "atualizacao.json").write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(r, ensure_ascii=False))
    return 0 if ok else 1


if __name__ == "__main__":
    modo, pasta = sys.argv[1], Path(sys.argv[2])
    sys.exit(semear(pasta) if modo == "semear" else conferir(pasta, sys.argv[3]))
