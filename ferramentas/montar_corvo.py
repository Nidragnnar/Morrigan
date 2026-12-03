"""Monta as folhas de sprites do corvo a partir dos quadros soltos e gera a prévia.

Entrada: amostras/corvo_morrigan/<animação>/<animação>_N.png (384×512, fundo transparente).
Saída: morrigan/corvo/sprites/<animação>.png (quadros recortados lado a lado)
e amostras/corvo_previa/index.html (todas as animações nos 3 tamanhos, fundo escuro e claro).

Uso: uv run python ferramentas/montar_corvo.py
"""

import base64
import io
import json
import sys
from pathlib import Path

from PIL import Image

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from morrigan.corvo.sprites import ALTURA, ANIMACOES, FATOR, LARGURA, PASTA, quadros  # noqa: E402

ENTRADA = RAIZ / "amostras" / "corvo_morrigan"
PREVIA = RAIZ / "amostras" / "corvo_previa"
FPS = {"parado": 2, "cabeca": 4, "ouvindo": 2, "falando": 6,
       "voando": 12, "decolando": 8, "pousando": 8, "saindo": 8}


def soltos(nome: str) -> list[Image.Image]:
    arqs = sorted((ENTRADA / nome).glob(f"{nome}_*.png"), key=lambda p: int(p.stem.rsplit("_", 1)[1]))
    if len(arqs) != ANIMACOES[nome]:
        raise SystemExit(f"{nome}: esperava {ANIMACOES[nome]} quadros, achei {len(arqs)}")
    return [Image.open(a).convert("RGBA") for a in arqs]


def recorte_comum(todos: list[Image.Image]) -> tuple[int, int, int, int]:
    caixas = [q.getchannel("A").getbbox() for q in todos]
    return (min(c[0] for c in caixas), min(c[1] for c in caixas),
            max(c[2] for c in caixas), max(c[3] for c in caixas))


def montar() -> None:
    anims = {n: soltos(n) for n in ANIMACOES}
    caixa = recorte_comum([q for qs in anims.values() for q in qs])
    if (caixa[2] - caixa[0], caixa[3] - caixa[1]) != (LARGURA, ALTURA):
        raise SystemExit(f"recorte {caixa} não bate com {LARGURA}x{ALTURA}: atualize sprites.py")
    PASTA.mkdir(exist_ok=True)
    for nome, qs in anims.items():
        folha = Image.new("RGBA", (LARGURA * len(qs), ALTURA), (0, 0, 0, 0))
        for i, q in enumerate(qs):
            # alfa sem meio-termo, como a janela precisa
            q = q.crop(caixa)
            q.putalpha(q.getchannel("A").point(lambda v: 255 if v >= 128 else 0))
            folha.paste(q, (i * LARGURA, 0))
        folha.save(PASTA / f"{nome}.png", optimize=True)
        print(f"{nome}: {len(qs)} quadros")


def previa() -> None:
    PREVIA.mkdir(parents=True, exist_ok=True)
    dados = {}
    for tam, f in FATOR.items():
        for nome in ANIMACOES:
            qs = quadros(nome, f)
            w, h = qs[0].size
            folha = Image.new("RGBA", (w * len(qs), h), (0, 0, 0, 0))
            for i, q in enumerate(qs):
                folha.paste(q, (i * w, 0))
            buf = io.BytesIO()
            folha.save(buf, "PNG")  # embutida: a página abre sozinha, sem arquivos ao lado
            src = "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()
            dados[f"{nome}_{tam}"] = {"w": w, "h": h, "n": len(qs), "fps": FPS[nome], "src": src}
    (PREVIA / "index.html").write_text(HTML.replace("__DADOS__", json.dumps(dados)), encoding="utf-8")
    print("prévia:", PREVIA / "index.html")


HTML = """<!DOCTYPE html>
<html lang="pt-BR"><head><meta charset="utf-8"><title>Corvo da Morrigan — prévia</title>
<style>
body{margin:0;font:15px system-ui,sans-serif;background:#1b1720;color:#e8e2d0}
h1{font-size:20px;margin:16px 20px 4px} p{margin:4px 20px 12px;color:#b9b0c8}
.fundos{display:flex} .fundo{flex:1;padding:12px 20px}
.escuro{background:#1f2430} .claro{background:#e9e6dc;color:#2a2530}
.linha{display:flex;align-items:flex-end;gap:18px;flex-wrap:wrap;margin:10px 0}
.cel{text-align:center;font-size:12px} .spr{image-rendering:auto;background-repeat:no-repeat}
#cena{position:relative;height:260px;background:linear-gradient(#2b3550,#1d2233);overflow:hidden;margin:0 20px 20px;border-radius:6px}
#barra{position:absolute;left:0;right:0;bottom:0;height:40px;background:#101218;border-top:1px solid #333}
#voador{position:absolute}
</style></head><body>
<h1>Corvo da Morrigan — prévia das animações</h1>
<p>Velocidades e tamanhos como na tela de verdade (monitor a 100%). Embaixo, uma cena: pousado na barra de tarefas, decola, voa e pousa do outro lado.</p>
<div id="cena"><div id="barra"></div><div id="voador" class="spr"></div></div>
<div class="fundos"><div class="fundo escuro" id="esc"></div><div class="fundo claro" id="cla"></div></div>
<script>
const D=__DADOS__;
const NOMES={parado:"parado (respira, pisca)",cabeca:"vira a cabeça",ouvindo:"ouvindo",falando:"falando",
 voando:"voando",decolando:"decolando",pousando:"pousando",saindo:"saindo (esconder)"};
const TAM={1:"pequeno",2:"médio",3:"grande"};
function sprite(el,chave,espelho){const d=D[chave];el.style.width=d.w+"px";el.style.height=d.h+"px";
 el.style.backgroundImage=`url(${d.src})`;el.style.transform=espelho?"scaleX(-1)":"";el.dataset.k=chave;el._q=0;}
function montar(alvo){for(const t of [2,1,3]){const tit=document.createElement("div");tit.textContent="Tamanho "+TAM[t];
 alvo.appendChild(tit);const lin=document.createElement("div");lin.className="linha";alvo.appendChild(lin);
 for(const n in NOMES){const c=document.createElement("div");c.className="cel";const s=document.createElement("div");
  s.className="spr anim";sprite(s,n+"_"+t);c.appendChild(s);c.append(NOMES[n]);lin.appendChild(c);}}}
montar(document.getElementById("esc"));montar(document.getElementById("cla"));
let t0=performance.now();
function passo(agora){for(const s of document.querySelectorAll(".anim")){const d=D[s.dataset.k];
  const q=Math.floor((agora-t0)/1000*d.fps)%d.n;s.style.backgroundPosition=`-${q*d.w}px 0`;}
 cena(agora);requestAnimationFrame(passo);}
// cena: pousado -> decola -> voa (curva suave) -> pousa -> vira e volta
const v=document.getElementById("voador"),C=document.getElementById("cena");
let fase=0,ini=performance.now(),dir=1;const FASES=[["parado",3000],["cabeca",1000],["decolando",375],["voando",2600],["pousando",375]];
function cena(agora){const W=C.clientWidth,H=C.clientHeight,d=D["voando_2"],chao=H-40-d.h+4;
 let [nome,dur]=FASES[fase];let p=(agora-ini)/dur;if(p>=1){fase=(fase+1)%FASES.length;ini=agora;p=0;if(fase===0)dir=-dir;[nome,dur]=FASES[fase];}
 const xa=dir>0?40:W-40-d.w,xb=dir>0?W-40-d.w:40;let x=xa,y=chao;
 if(nome==="voando"){const s=p<.5?2*p*p:1-2*(1-p)*(1-p);x=xa+(xb-xa)*s;y=chao-Math.sin(Math.PI*p)*110;}
 else if(nome==="pousando"){x=xb;} else if(nome==="parado"||nome==="cabeca"){x=xa;}
 if(nome==="pousando"&&p>=0){x=xb;}
 if(v.dataset.k!==nome+"_2")sprite(v,nome+"_2",dir<0);v.style.transform=dir<0?"scaleX(-1)":"";
 const dd=D[nome+"_2"],q=Math.min(dd.n-1,Math.floor((agora-ini)/1000*dd.fps))%dd.n;
 const qq=(nome==="voando"||nome==="parado"||nome==="cabeca")?Math.floor((agora-ini)/1000*dd.fps)%dd.n:q;
 v.style.backgroundPosition=`-${qq*dd.w}px 0`;v.style.left=x+"px";v.style.top=y+"px";
 if(fase===4&&p>=.999)ini=agora;}
requestAnimationFrame(passo);
</script></body></html>
"""

if __name__ == "__main__":
    montar()
    previa()
