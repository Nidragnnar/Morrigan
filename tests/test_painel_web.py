"""Painel (E5b): os arquivos da página (fontes, licenças, HTML, CSS, JS) estão no lugar."""

from morrigan.painel.janela import PAGINA

WEB = PAGINA.parent
FONTES = ("IMFellEnglish-Regular.ttf", "IMFellEnglish-Italic.ttf", "Alegreya[wght].ttf",
          "Alegreya-Italic[wght].ttf", "AlegreyaSans-Regular.ttf", "AlegreyaSans-Medium.ttf")
LICENCAS = ("OFL-IMFellEnglish.txt", "OFL-Alegreya.txt", "OFL-AlegreyaSans.txt")


def test_fontes_e_licencas_presentes():
    pasta = WEB / "fontes"
    for nome in FONTES:
        dados = (pasta / nome).read_bytes()
        assert dados[:4] in (b"\x00\x01\x00\x00", b"true"), nome  # TTF de verdade, não uma página de erro
    for nome in LICENCAS:
        assert "SIL OPEN FONT LICENSE" in (pasta / nome).read_text(encoding="utf-8").upper(), nome


def _textos():
    return {n: (WEB / n).read_text(encoding="utf-8") for n in ("index.html", "painel.css", "painel.js")}


def test_sem_recurso_externo():
    for nome, texto in _textos().items():
        assert "http://" not in texto and "https://" not in texto and "//cdn" not in texto, nome


def test_dez_secoes():
    import re
    from morrigan.painel.mensagens import SECOES
    ids = re.findall(r'<section class="pagina[^"]*" id="(\w+)"', _textos()["index.html"])
    assert ids == ["geral", "memorias", "conversas", "personalidade", "voz", "habilidades", "lembretes",
                   "computador", "config", "diag"]
    assert set(ids) == set(SECOES)
    botoes = re.findall(r'<button data-p="(\w+)"', _textos()["index.html"])
    assert botoes == ids


def test_so_pede_pedidos_conhecidos():
    import re
    from morrigan.painel.mensagens import PEDIDOS
    js = _textos()["painel.js"]
    usados = set(re.findall(r"pedir\('(\w+)'", js))
    assert usados and usados <= set(PEDIDOS), usados - set(PEDIDOS)
    assert {"resumo", "memorias", "memoria_editar", "memoria_esquecer", "memoria_esquecer_tudo",
            "lembretes", "lembrete_criar", "lembrete_cancelar", "rotinas", "rotina_rodar", "config",
            "config_mudar", "dispositivos", "vozes", "voz_testar", "personalidade_exemplo", "diagnostico",
            "habilidades", "reiniciar", "inicio_windows"} <= usados


def test_so_muda_opcoes_conhecidas():
    import re
    from morrigan.painel.opcoes import OPCOES
    usadas = set(re.findall(r"mudar\('([\w.]+)'", _textos()["painel.js"])) | set(
        re.findall(r'data-chave="([\w.]+)"', _textos()["index.html"]))
    assert usadas and usadas <= set(OPCOES), usadas - set(OPCOES)


def test_texto_da_morrigan_nunca_vira_html():
    js = _textos()["painel.js"]
    assert "innerHTML" not in js and "insertAdjacentHTML" not in js and "eval(" not in js


def test_paleta():
    css = _textos()["painel.css"]
    for var, cor in {"--breu": "#070509", "--ameixa": "#24102f", "--roxo": "#3b1a4d", "--violeta": "#9c74d8",
                     "--violeta-claro": "#c3a8ee", "--prata": "#aaa59a", "--ouro": "#b89550"}.items():
        assert f"{var}: {cor};" in css, var
    assert "prefers-reduced-motion" in css


def test_corvo_png():
    from PIL import Image
    im = Image.open(WEB / "corvo.png")
    assert im.size == (380, 438) and im.mode == "RGBA"


def test_pagina_avisa_erros_de_script():
    js = _textos()["painel.js"]
    assert "registrar_erro" in js and "'error'" in js and "unhandledrejection" in js


# ----- E5c -----

def _secao(html, nome):
    import re
    return re.search(rf'<section class="pagina[^"]*" id="{nome}">(.*?)\n  </section>', html, re.S).group(1)


def test_e5c_sem_avisos_de_proxima_versao():
    t = _textos()
    assert "próxima versão" not in t["index.html"] and "proxima versao" not in t["index.html"]


def test_e5c_controles_presentes():
    html = _textos()["index.html"]
    for marca in ('id="c-busca"', 'id="c-apagar"', 'data-chave="historico.gravar"', 'id="c-mais"',
                  'id="p-instrucoes"', 'data-chave="voz.volume"', 'id="h-lista"'):
        assert marca in html, marca
    for eixo in ("sarcasmo", "formalidade", "humor", "objetividade"):
        assert f'data-eixo="{eixo}"' in _secao(html, "personalidade"), eixo


def test_e5c_cidade_e_jogo_sairam_de_configuracoes():
    config = _secao(_textos()["index.html"], "config")
    assert "c-cidade" not in config and "jogo.automatico" not in config


def test_e5c_pedidos_novos_usados_e_sem_confirm():
    import re
    js = _textos()["painel.js"]
    usados = set(re.findall(r"pedir\('(\w+)'", js))
    assert {"historico", "historico_apagar", "memoria_pausar"} <= usados
    assert "confirm(" not in js and "alert(" not in js


def test_e7_pedidos_e_controles():
    import re
    js, html = _textos()["painel.js"], _textos()["index.html"]
    usados = set(re.findall(r"pedir\('(\w+)'", js))
    assert {"computador", "rotina_validar", "rotina_salvar", "rotina_apagar"} <= usados
    for i in ("pc-cpu", "pc-ram", "pc-placa", "pc-pesando", "pc-discos", "m-entidades", "c-acao",
              "r-nova", "r-editor", "r-nome", "r-passos", "r-salvar"):
        assert f'id="{i}"' in html, i
    # a seção Computador só atualiza aberta e com a janela à vista, a cada 2 s
    assert re.search(r"setInterval\(\(\) => \{ if \(atual === 'computador' && !document\.hidden\)", js)
    assert "2000)" in js
    # o pedido do histórico leva a ação escolhida
    assert re.search(r"pedir\('historico', \{[^}]*acao", js)


def test_voz_do_dono_no_painel():
    import re
    js, html = _textos()["painel.js"], _textos()["index.html"]
    usados = set(re.findall(r"pedir\('(\w+)'", js))
    assert {"voz_dono", "voz_dono_aprender", "voz_dono_esquecer"} <= usados
    for i in ("vd-estado", "vd-lista", "vd-aprender", "vd-ultimas", "v-limite"):
        assert f'id="{i}"' in html, i
    assert 'data-chave="voz_dono.ligado"' in html
    # as conferências atualizam com a seção Voz aberta e a janela à vista (para calibrar falando)
    assert re.search(r"setInterval\(\(\) => \{ if \(atual === 'voz' && !document\.hidden\)", js)
    from morrigan.painel.mensagens import PEDIDOS
    assert {"voz_dono", "voz_dono_aprender", "voz_dono_esquecer"} <= set(PEDIDOS)
    # a atualização não desfaz o "Esquecer mesmo?" nem mexe no rigor enquanto a pessoa arrasta
    corpo = js[js.index("async function carregarDono"):js.index("async function esquecerVoz")]
    assert "data-certeza" in corpo and "document.activeElement" in corpo
