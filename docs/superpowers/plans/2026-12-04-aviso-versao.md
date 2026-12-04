# Aviso de versão nova Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans. Steps use checkbox (`- [ ]`) syntax.

**Goal:** a Morrigan confere no GitHub, no máximo uma vez por dia, se saiu Release nova e avisa só na tela.

**Architecture:** módulo novo `morrigan/versao.py` (consulta, comparação, estado em `versao.json`, laço em
thread); ligações na bandeja (notificação e item do menu), no painel (faixa na Geral, opção nas Configurações,
pedido `baixar_versao`) e no `config.toml`.

**Tech Stack:** Python 3.13, httpx, pystray, pywebview; pytest.

**Spec:** `docs/superpowers/specs/2026-12-04-aviso-versao-design.md`

## Global Constraints

- Endereço: `https://api.github.com/repos/Nidragnnar/Morrigan/releases/latest`; `User-Agent: Morrigan`; timeout 10 s.
- Link aceito só se começar com `https://github.com/Nidragnnar/Morrigan/releases/`; senão `https://github.com/Nidragnnar/Morrigan/releases`.
- Notificação: `Saiu a Morrigan {v}. Para baixar, clique no ícone da Morrigan perto do relógio.`
- Menu: `Baixar a Morrigan {v}`. Painel: `Saiu a versão {v}` + botão `Baixar`. Opção: `Avisar de versão nova`.
- `[atualizacao] procurar = true` (padrão ligado, vale na hora). Desligado: nenhuma pergunta ao GitHub.
- Primeira conferência 120 s depois de abrir; laço a cada 60 s; pergunta ao GitHub no máximo a cada 24 h.
- Testes nunca acessam a internet (o `get` é injetado). pt-BR, comentários curtos.

## Review Focus

1. GitHub responde 403 (limite), 404 ou JSON sem `tag_name` → nada na tela, só registro (teste no Task 1).
2. `versao.json` quebrado ou ausente → recomeça do zero sem cair (teste no Task 1).
3. Relógio voltou (`conferido_em` no futuro) → confere de novo, não fica travado (teste no Task 1).
4. Tag `v0.5.0-beta` ou `latest` → ignorada (teste no Task 1).
5. Opção desligada no meio do dia → laço para de perguntar na hora e o menu/painel somem (teste no Task 1/2).

---

### Task 1: `morrigan/versao.py` e a opção no Config

**Files:** Create `morrigan/versao.py`, `tests/test_versao.py`; Modify `morrigan/config.py`, `config.toml`, `.gitignore`.

**Interfaces (Produces):**
- `numeros(tag: str) -> tuple[int, int, int] | None` — `"v0.4.4"`/`"0.4.4"` → `(0, 4, 4)`; outro formato → None.
- `consultar(get) -> tuple[str, str] | None` — chama `get(URL, headers=..., timeout=10)`; devolve `(versao_sem_v, pagina)`.
- `class AvisoVersao(cfg, arquivo: Path, avisar: Callable[[str], None], em_jogo: Callable[[], bool], get=httpx.get, agora=time.time)`
  - `nova -> tuple[str, str] | None` (só com a opção ligada e versão maior que `__version__`)
  - `passo() -> None` (consulta se passaram 24 h ou o relógio voltou; avisa uma vez por versão fora do jogo)
  - `iniciar() -> None` / `parar() -> None` (thread daemon: espera 120 s, depois `passo()` a cada 60 s)
- `Config.procurar_versao: bool = True`, lido de `[atualizacao] procurar`.

- [ ] Testes (RED): `test_numeros`, `test_consultar_aceita_so_link_do_repositorio`,
  `test_consultar_falha_em_silencio` (exceção, 403, JSON sem `tag_name`, tag `v0.5.0-beta`),
  `test_passo_uma_pergunta_por_dia`, `test_passo_relogio_voltou`, `test_avisa_uma_vez_por_versao`,
  `test_modo_jogo_adia_o_aviso`, `test_desligado_nao_pergunta_nem_mostra`, `test_versao_json_quebrado`,
  `test_nova_so_se_maior`, `test_config_procurar_versao`.
- [ ] Implementar; `versao.json` gravado por `.tmp` + `replace`; GREEN; suíte; commit "Versão nova: conferência no GitHub (uma vez por dia)".

### Task 2: Bandeja, painel, app e documentos

**Files:** `morrigan/app.py`, `morrigan/bandeja.py`, `morrigan/painel_atendente.py`, `morrigan/painel/mensagens.py`,
`morrigan/painel/opcoes.py`, `morrigan/painel/web/index.html`, `painel.js`, `painel.css`, `ferramentas/morrigan.iss`,
`README.md`, `GUIA.md`; testes nos arquivos existentes de cada um.

**Interfaces (Consumes):** `AvisoVersao.nova`, `iniciar`, `parar`.

- [ ] Testes (RED):
  - bandeja: `Bandeja(..., versao=callable)` monta o item `Baixar a Morrigan {v}` visível só com `versao()` não-None (teste do menu montado com pystray falso, como os testes atuais da bandeja; se não houver, teste da função `_item_versao`).
  - painel: `_resumo["versao_nova"]` é `{"versao", "pagina"}` ou None; pedido `baixar_versao` (sem campos) abre a página com `webbrowser.open` (trocado no teste) e recusa quando não há versão; `OPCOES["atualizacao.procurar"]` (sim/não, na hora).
  - estáticos: `index.html` tem a faixa na Geral e a chave `data-chave="atualizacao.procurar"`; `config.toml` tem `[atualizacao]`; `.iss` apaga `{app}\versao.json`; README cita o que vai para a internet; app cria `AvisoVersao` com `bandeja.notificar` e para no `_sair`.
- [ ] Implementar; GREEN; suíte; lint; commit "Versão nova: aviso na bandeja e no painel".
- [ ] Verificação na tela (notificação, menu, faixa do painel) fica na tabela de teste manual do relatório:
  os testes nunca abrem a Morrigan real nem a internet.
