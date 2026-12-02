# Personalidade (E2) — Plano de Implementação

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Dar à Morrigan um jeito próprio (discreto, irônico, leal) nas falas dos comandos e na conversa, sem mudar o que ela entende ou faz.

**Architecture:** Habilidades devolvem `Evento(chave, padrao, dados, direto)`; o executor passa o evento à `Persona`, que escolhe a fala em `morrigan/falas.toml` conforme intensidade, hora, repetição e histórico. Na intensidade sóbria a fala é sempre `padrao` (= frase de hoje). A conversa ganha um parágrafo de personalidade no prompt.

**Tech Stack:** Python 3.13, `tomllib`, pytest. Sem dependências novas.

**Spec:** `docs/superpowers/specs/2026-12-01-personalidade-design.md`

## Global Constraints

- Sem dependências novas; Windows; Python 3.13.
- Sóbria = frases **exatamente** iguais às de hoje; a suíte existente roda em sóbria e continua passando sem mudar asserts (exceto o teste de `voz_ajuste` que chama a habilidade direto, que passa a ler `.padrao`).
- Comando: uma frase curta; com comentário, no máximo duas curtas; nenhuma fala do arquivo passa de 120 caracteres.
- `Persona.falar` < 1 ms; carregar `falas.toml` < 20 ms; 1ª frase da conversa no máximo ~10% mais tarde que hoje (medida com `teste_cerebro.py`).
- Nunca comentário em evento `direto`, de madrugada (0h–5h, exceto a variante `madrugada` 1x por noite) ou em dose `nunca`.
- `config.toml` ganha só `[personalidade] intensidade = "discreta"`; `lembretes.json`/`memoria.json` não mudam.
- Perguntas e confirmações (`ctx.perguntar`, `seguranca.pergunta`) não mudam.
- Comentários curtos em português; commits em português, autor Nidragnnar, sem atribuição ao Claude.
- Testes: `.venv\Scripts\python.exe -m pytest -q`; checagem: `uvx ruff@0.9.10 check morrigan ferramentas tests --select F`; foto de referência intocada.

## Review Focus

1. Arquivo `falas.toml` com erro de sintaxe ou chave com lista vazia → ela fala o `padrao`, nunca fica muda nem lança. → Tarefa 1.
2. Molde com dado que o evento não trouxe (`{nome}` sem nome) → variante descartada, sem falar chaves entre `{}`. → Tarefa 1.
3. Rotina executando 4 comandos → não conta como repetição (só o que é falado entra no histórico). → Tarefa 2.
4. Conteúdo (texto lido, tradução, notícias, conta) nunca é alterado; no máximo ganha comentário antes. → Tarefa 1 (`conteudo=True`) e Tarefa 3.
5. Modelo leve com prompt novo → continua devolvendo JSON válido e frases curtas. → Tarefa 5 (medição + teste de prompt curto).

---

### Task 1: Evento e Persona

**Files:**
- Create: `morrigan/persona.py`, `morrigan/falas.toml` (só o comentário de cabeçalho explicando o formato; as chaves vêm na Tarefa 3), `tests/test_persona.py`, `tests/conftest.py`
- Modify: `morrigan/habilidades/base.py` (classe `Evento`), `morrigan/config.py` (`personalidade: str = "discreta"`, lida de `[personalidade] intensidade`), `config.toml` (seção nova comentada)

**Interfaces:**
- Produces: `base.Evento(chave: str, padrao: str, dados: dict = {}, direto: bool = False, conteudo: bool = False)` — dataclass frozen; `conteudo=True` = `padrao` é conteúdo (não troca, só pode ganhar comentário antes).
- Produces: `persona.Persona(cfg, relogio=datetime.now, aleatorio: random.Random | None = None, arquivo: Path = <morrigan/falas.toml>)` com `falar(evento: Evento | str, registrar: bool = True) -> str` (`str` passa direto) e `nome_usuario: Callable[[], str]` atribuível (padrão `lambda: ""`).
- Produces: `persona.carregar_falas(arquivo) -> dict[str, dict]` (arquivo inválido → `{}` + log de aviso).
- Formato de cada chave no toml: `dose` ("nunca" | "rara" | "normal"; padrão "normal"), listas `base`, `comentario`, `afiada`, `repetida`, `madrugada` (todas opcionais).
- Probabilidades: comentário com chance 0 / 0,1 / 0,25 por dose; afiada dobra (máx. 0,5) e soma `afiada` a `comentario`. `{nome_usuario}` só se `nome_usuario()` não vazio e no máximo 1 em 5 falas.

- [ ] **Step 1:** `conftest.py`: fixture `autouse` que faz `monkeypatch.setattr(Config, "personalidade", "sobria")` (atributo de classe do dataclass) — para `Config()` sair sóbria em toda a suíte. `test_persona.py` cria `Config()` e muda `cfg.personalidade` à mão.
- [ ] **Step 2:** Testes em `test_persona.py` (arquivo de falas de teste escrito em `tmp_path`):
  - `test_sobria_fala_o_padrao` (`Evento("abrir.app", "Abrindo Chrome.", {"nome": "Chrome"})` → `"Abrindo Chrome."`).
  - `test_chave_ausente_fala_o_padrao` (discreta).
  - `test_arquivo_quebrado_fala_o_padrao` (toml inválido) e `test_lista_vazia_fala_o_padrao`.
  - `test_molde_sem_dado_e_descartado` (base `["{nome} aberto.", "Feito."]`, dados sem `nome` → sempre `"Feito."`).
  - `test_dose_normal_perto_de_um_quarto` (1000 falas com `Random(1)`, relógio 15h, comentários entre 180 e 320) e `test_dose_rara` (40–160) e `test_dose_nunca` (0).
  - `test_afiada_dobra` (dose normal → 400–600 em 1000).
  - `test_direto_nunca_comenta`.
  - `test_madrugada_sem_comentario_e_variante_uma_vez` (relógio 3h: 1ª fala pode ser `madrugada`, nunca de novo na mesma noite; nenhum `comentario`).
  - `test_repeticao_comenta_uma_vez` (mesma chave 3x em 10 min → 3ª é `repetida`; 4ª e 5ª não; após 11 min sem a chave, zera).
  - `test_nao_repete_frase_seguida` (base com 2 opções, 200 falas: nunca duas iguais seguidas).
  - `test_comentario_nao_volta_no_dia` (comentário com 2 opções e dose forçada a 1 via toml `dose="normal"` + aleatório que sempre sorteia: depois de usar os 2, só base até mudar o dia).
  - `test_nome_no_maximo_um_em_cinco`.
  - `test_conteudo_nunca_alterado` (`Evento("info.noticias", "Manchete A.", conteudo=True)` → termina com `"Manchete A."`; se tiver comentário, vem antes).
  - `test_registrar_false_nao_conta_repeticao`.
  - `test_falar_rapido` (10 000 falas < 1 s).
- [ ] **Step 3:** Rodar → FAIL (módulo não existe).
- [ ] **Step 4:** Implementar `Evento`, `persona.py`, chave de config e seção do `config.toml`.
- [ ] **Step 5:** Suíte + ruff → PASS. Commit "Persona: escolhe a fala pelo evento, intensidade, hora e repetição".

### Task 2: Ligar a persona no executor e no app

**Files:** Modify `morrigan/executor.py`, `morrigan/app.py`, `tests/falsos.py`. Test: `tests/test_integracao.py`.

**Interfaces:**
- Consumes: Task 1.
- `Executor.__init__` cria `self.persona = Persona(cfg, relogio)`; `self.persona.nome_usuario = self.memoria.nome`.
- `Executor.executar(c, falar=True) -> str`: resultado da habilidade (`Evento` ou `str`) → `self.persona.falar(r, registrar=falar)`. `personalizado` chama `self.executar(cmd, falar=False)` nos passos de rotina.
- App: "Morrigan pronta"/"Oi, {nome}. Morrigan pronta." → `Evento("morrigan.pronta", padrao, {"nome_usuario": nome})`; "Não entendi, e o Ollama não está rodando..." → `Evento("cerebro.ausente", padrao, direto=True)`; `_dar_avisos` → `Evento("aviso", frase, direto=True, conteudo=True)`.

- [ ] **Step 1:** Testes em `test_integracao.py`: `test_rotina_nao_conta_como_repeticao` (persona com toml de teste onde `repetida` existe; rotina de 3 passos iguais "volume em 30" não faz o próximo pedido direto sair `repetida`); `test_aviso_fica_igual_em_discreta` (aviso "Lembrete: pagar a conta." falado igual com `personalidade="discreta"`).
- [ ] **Step 2:** Rodar → FAIL.
- [ ] **Step 3:** Implementar; `falsos.montar_morrigan` aceita `personalidade` (padrão sóbria).
- [ ] **Step 4:** Suíte + foto → PASS. Commit "Persona ligada no executor e nas falas do app".

### Task 3: Habilidades devolvem eventos + falas no tom discreto (um commit por habilidade)

**Files:** `morrigan/habilidades/<arquivo>.py`, `morrigan/falas.toml`. Test: suíte existente (sóbria) + `tests/test_falas_arquivo.py` (criado no 1º commit desta tarefa).

**Interfaces:** `padrao` = exatamente a string devolvida hoje; `""` continua `""` (não vira evento). Chaves e dados (dose entre parênteses):

| Habilidade | Chave | Dados | Dose |
|---|---|---|---|
| navegacao | `abrir.app` | nome | normal |
| | `abrir.site` | nome | normal |
| | `abrir.nao_achou` / `abrir.pesquisando` | nome | rara |
| | `fechar.ok` / `fechar.nao_aberto` | nome | rara / nunca (direto) |
| | `pasta.abrindo` | — | rara |
| | `pesquisa.google` / `pesquisa.youtube` | termo | normal |
| janelas | `focar.abrindo` / `focar.nao_achou` | nome | rara / direto |
| midia | `volume.definido` | valor | nunca |
| | `som.voltou` | — | rara |
| | `spotify.busca` | termo | normal |
| | `musica.tocando` | — (conteudo) | rara |
| tempo | `tempo.hora` | hora, minuto | nunca (só `repetida`) |
| | `tempo.data` | — (conteudo) | nunca (só `repetida`) |
| | `timer.iniciado` | duracao, nome | rara |
| | `lembrete.relativo` / `lembrete.agendado` / `alarme.agendado` | duracao / quando | normal |
| | `soneca.ok` / `soneca.sem_aviso` | duracao | rara / direto |
| | `lembretes.lista` / `lembretes.vazio` | — (conteudo) | rara |
| | `cancelar.ok` / `cancelar.nada` | — | rara / direto |
| | `timer.restante` / `timer.nenhum` | — (conteudo) | nunca |
| | `pomodoro.inicio` | — (conteudo) | rara |
| | `datas.resposta` / `datas.invalida` | — (conteudo) | rara / direto |
| memoria | `memoria.guardou` / `memoria.ja_sabia` / `memoria.nome` | nome_usuario | normal |
| | `memoria.lista` / `memoria.vazia` | — (conteudo) | rara |
| | `memoria.esqueceu` / `memoria.nao_achou` | — | rara / direto |
| informacoes | `info.resumo`, `info.clima`, `info.cotacao`, `info.noticias` | — (conteudo) | rara |
| | `info.sem_internet` | — | direto |
| contas | `contas.resultado` | — (conteudo) | rara |
| | `contas.sem_internet` | — | direto |
| escrita | `selecao.vazia` / `selecao.sem_cerebro` | — | direto |
| | `selecao.lida` / `selecao.traduzida` / `selecao.resumida` | — (conteudo) | nunca |
| sistema | `print.ok` | — | normal |
| | `energia.agendado` | verbo | nunca |
| | `energia.cancelado` / `energia.nada` | — | rara / direto |
| morrigan | `morrigan.versao` | — (conteudo) | rara |
| | `voz.ajustada` | — | normal |
| | `jogo.ligado` / `jogo.desligado` | — | rara |
| | `silencio.ligado` (conteudo: a hora) / `silencio.desligado` | — | rara |
| | erros/"Ainda não..." | — | direto |

- [ ] **Step 1 (1º commit):** `test_falas_arquivo.py`: `test_falas_validas` (toda chave do toml: `dose` válida, listas de str ≤ 120 chars), `test_moldes_so_usam_dados_conhecidos` (dicionário `DADOS_POR_CHAVE` no próprio teste, copiado da tabela), `test_toda_fala_tem_dono` (toda chave do toml está em `DADOS_POR_CHAVE`).
- [ ] **Por habilidade (ordem: navegacao, midia, tempo, memoria, sistema, janelas, informacoes, contas, escrita, morrigan):**
  1. Trocar os `return` pelo `Evento` da tabela (`padrao` idêntico).
  2. Escrever as falas da chave no `falas.toml` (base 2–4, comentário 1–4 no tom discreto do spec, `afiada` 1–2, `repetida`/`madrugada` onde fizer sentido).
  3. Suíte + foto → PASS; olhar 20 falas sorteadas em discreta (`python -c` imprimindo) para conferir o tom.
  4. Commit "Falas: <habilidade>".

### Task 4: Conversa com personalidade

**Files:** Modify `morrigan/cerebro.py`, `ferramentas/teste_cerebro.py`. Test: `tests/test_cerebro.py`.

**Interfaces:**
- `cerebro.PERSONALIDADE: dict[str, str]` (intensidade → parágrafo, ≤ 4 linhas, 2–3 exemplos curtos; inclui "Essa me escapou. Repete?" como exemplo de não entender, fala de si no feminino, não finge ser humana) e `PERSONALIDADE_LEVE: dict[str, str]` (≤ 2 linhas). Sóbria = `""` (prompt de hoje, byte a byte).
- `SISTEMA`/`SISTEMA_SO_CONVERSA` montados com o parágrafo da intensidade de `cfg.personalidade`.
- `teste_cerebro.py --personalidade`: 12 perguntas fixas (conversa fiada ×3, factual ×3, pedido de ajuda ×2, sobre ela ×2, provocação ×2); por modelo e intensidade: tempo até 1ª frase, total, JSON válido, resposta; grava `.cache/teste-personalidade.md`.

- [ ] **Step 1:** Testes: `test_prompt_sobrio_igual_ao_de_hoje` (string copiada do `SISTEMA` atual), `test_prompt_discreto_curto` (parágrafo ≤ 600 caracteres; leve ≤ 250), `test_prompt_leve_continua_so_conversa` (esquema `["conversa"]`).
- [ ] **Step 2:** Rodar → FAIL. **Step 3:** implementar. **Step 4:** PASS.
- [ ] **Step 5:** Rodar `teste_cerebro.py --personalidade` com qwen3:8b e qwen3:1.7b em sóbria e discreta (Ollama local; modo jogo pode estar ativo — rodar só se a placa permitir, senão anotar). Critérios: JSON válido em 100%; 1ª frase ≤ +10%; ler as respostas e reescrever o parágrafo se soar grosseiro, longo ou genérico (no máximo 3 rodadas).
- [ ] **Step 6:** Commit "Conversa com personalidade" com os números na mensagem.

### Task 5: Documentação, medição final e entrega para ouvir

**Files:** `README.md` (módulos `persona.py`/`falas.toml`; seção "Como mudar as falas"), `GUIA.md` (linha: `[personalidade] intensidade` sóbria/discreta/afiada), `ferramentas/ouvir_falas.py` (gera 30 falas sorteadas em discreta e as fala com a voz configurada — para você ouvir sem dar comandos).

- [ ] **Step 1:** Escrever docs e `ouvir_falas.py` (só lê; não executa ações).
- [ ] **Step 2:** `medir_inicio.py`, suíte, ruff; reiniciar a Morrigan e conferir "pronta" no log.
- [ ] **Step 3:** Commit "Documentação da personalidade".
