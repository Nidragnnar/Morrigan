# Instalador `.exe` (Inno Setup) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `dist\Morrigan-Setup-<versão>.exe`: instala a Morrigan em `%LOCALAPPDATA%\Morrigan` por janelas, atualiza sem perguntar de novo e desinstala por "Aplicativos".

**Architecture:** O Inno Setup copia o pacote (mesma lista do zip) e, no fim da cópia, roda o `instalar.ps1` escondido com as respostas das janelas. O `.ps1` escreve um arquivo de status que o Inno lê a cada 500 ms (timer) enquanto espera o PowerShell terminar. Funções puras do `.ps1` vão para um arquivo à parte, testado pelo pytest via `powershell -Command`.

**Tech Stack:** Inno Setup 6 (Pascal Script), PowerShell 5.1, Python 3.13/pytest.

**Spec:** `docs/superpowers/specs/2026-12-03-instalador-exe-design.md`

## Global Constraints

- Português do Brasil, comentários curtos em português; arquivos com LF; `.ps1` em UTF-8 com BOM (como o `instalar.ps1` atual).
- `ruff --select F` limpo; `uv run pytest -q` verde; testes nunca abrem janelas, programas nem matam a Morrigan do usuário (subprocessos com `creationflags=subprocess.CREATE_NO_WINDOW`).
- Nenhum arquivo de dados no `.exe`: `memoria.json*`, `lembretes.json*`, `historico.jsonl*`, `conversa.json*`, `corvo.json*`, `painel.json`, `config.local.toml`, `*.log`.
- `instalar.bat` continua funcionando igual (perguntas no console), só que pula as perguntas já respondidas.
- Sem `-Wait` em nenhum `.ps1` de instalação (teste existente): usar `WaitForExit`.
- AppId fixo: `{290D0699-93AF-4233-98D4-2A7004E32FC7}`. Instala sem administrador (`PrivilegesRequired=lowest`), em `{localappdata}\Morrigan`.
- Downloads longos: barra em movimento + "há N min" + "isto pode levar até 40 minutos". Os downloads do `.ps1` não mudam.
- Atalhos só no sucesso; registro em "Aplicativos" fica mesmo se falhar.
- "Primeira instalação" = `config.local.toml` (da pasta nova ou da antiga escolhida) sem `[voz] motor` e `[cerebro] modelo`.
- Desinstalar mantém Ollama, modelos dele, `uv` e o Python do `uv`; apaga dados só com "Sim" (padrão "Não"; silencioso só com `/APAGARDADOS=1`).
- Instalar o Inno Setup (`winget install JRSoftware.InnoSetup`) e rodar a Sandbox só com o ok do usuário. Nada de commit no main, push ou Release.

## Review Focus

1. Cidade com acento/aspas/`%`/`&` vinda da janela → chega certa ao `config.local.toml` (teste do Task 2 com "São José" e aspas removidas).
2. Status com acentos ("Conferindo o WebView2", "Baixando as vozes") → o Inno mostra certo (status gravado em UTF-8 com BOM; conferido na Sandbox pelo log do Inno, Task 5).
3. Pasta antiga escolhida que não é da Morrigan, ou com dados já na pasta nova → não sobrescreve nada da pasta nova (teste do Task 1).
4. Atualização com a Morrigan aberta → fechada antes da cópia; o fechamento nunca pega processo que não seja `-m morrigan…` (teste do Task 3 com módulo falso).
5. Falha no meio da primeira instalação → rodar de novo pergunta outra vez (respostas só gravadas depois do passo 5; Inno decide pela presença das chaves; teste do Task 2).

---

### Task 1: Funções do instalador em arquivo próprio

**Files:**
- Create: `ferramentas/instalar_funcoes.ps1`
- Test: `tests/test_instalador_exe.py`

**Interfaces:**
- Produces (dot-source `. "$PSScriptRoot\instalar_funcoes.ps1"`):
  - `Ler-Pessoal([string]$arquivo, [string]$secao, [string]$chave) -> [string]` — valor da chave na seção do TOML, sem aspas; `""` se o arquivo/seção/chave não existe. Parser por linha: seção `^\s*\[(.+?)\]\s*$`, chave `^\s*<chave>\s*=\s*"?(.*?)"?\s*$`.
  - `Escrever-Status([string]$arquivo, [string]$linha)` — acrescenta a linha (UTF-8 com BOM; não faz nada se `$arquivo` vazio).
  - `Tem-Modelo([string[]]$lista, [string]$modelo) -> [bool]` — `$lista` é a saída do `ollama list`; verdadeiro se alguma linha começa com `"$modelo "` (nome exato + espaço).
  - `Copiar-Antiga([string]$antiga, [string]$nova) -> [string[]]` — copia de `$antiga` para `$nova` os dados (`memoria.json`, `lembretes.json`, `historico.jsonl`, `conversa.json`, `corvo.json`, `painel.json`, `config.local.toml`) e as pastas `vozes` e `.cache\whisper`, **sem sobrescrever** o que já existe na nova; devolve os nomes copiados. Lança erro "Essa pasta não parece ser da Morrigan" se `$antiga\morrigan\__init__.py` não existe. Não apaga nada da antiga.
  - `Limpar-AtalhosAntigos([string]$antiga, [string[]]$atalhos)` — apaga cada `.lnk` de `$atalhos` cujo `WorkingDirectory` ou `TargetPath` começa com `$antiga` (comparação sem diferenciar maiúsculas).

- [ ] **Step 1: Escrever os testes** em `tests/test_instalador_exe.py`, com um helper `_ps(script: str, cwd) -> subprocess.CompletedProcess` que roda `powershell -NoProfile -NonInteractive -ExecutionPolicy Bypass -Command ". 'ferramentas/instalar_funcoes.ps1'; <script>"` com `CREATE_NO_WINDOW`, `encoding="utf-8"` e `[Console]::OutputEncoding=[Text.Encoding]::UTF8` no início do comando.
  - `test_ler_pessoal`: TOML com `[voz]\nmotor = "kokoro"\n\n[cerebro]\nmodelo = "qwen3:4b"\n[clima]\ncidade = "São José"` → `kokoro`, `qwen3:4b`, `São José`; chave ausente `[voz] velocidade` → `""`; arquivo inexistente → `""`; `motor` em outra seção não vale para `[cerebro]`.
  - `test_status_acrescenta_linhas_com_bom`: duas chamadas → arquivo começa com `b"\xef\xbb\xbf"` e tem as 2 linhas na ordem (`6|9|Baixando as vozes (175 MB)` incluído).
  - `test_tem_modelo`: lista `["NAME ID SIZE MODIFIED", "qwen3:1.7b  abc  1.4 GB  2 days ago"]` → `qwen3:1.7b` verdadeiro, `qwen3:1` falso, `qwen3:8b` falso.
  - `test_copiar_antiga_nao_sobrescreve`: antiga com `morrigan\__init__.py`, `memoria.json`="velha", `config.local.toml`, `vozes\a.onnx`, `.cache\whisper\m.bin`; nova já com `memoria.json`="nova" → nova mantém "nova", recebe `config.local.toml`, `vozes\a.onnx`, `.cache\whisper\m.bin`; antiga continua intacta.
  - `test_copiar_antiga_recusa_pasta_estranha`: pasta sem `morrigan\__init__.py` → código de saída ≠ 0 e "não parece ser da Morrigan" na saída de erro; nada copiado.
  - `test_limpar_atalhos_antigos`: cria (via `WScript.Shell` no mesmo comando) dois `.lnk` num tmp, um apontando para a antiga e outro para outra pasta → só o da antiga some.

- [ ] **Step 2:** `uv run pytest tests/test_instalador_exe.py -q` → Expected: FAIL (arquivo de funções não existe).
- [ ] **Step 3:** Implementar `ferramentas/instalar_funcoes.ps1` com as 5 funções.
- [ ] **Step 4:** `uv run pytest tests/test_instalador_exe.py -q` → Expected: 6 passed.
- [ ] **Step 5: Commit** `git add ferramentas/instalar_funcoes.ps1 tests/test_instalador_exe.py` / `git commit -m "Instalador: funções testáveis (config pessoal, status, modelo baixado, pasta antiga)"`

### Task 2: `instalar.ps1` com parâmetros, status e sem perguntas repetidas

**Files:**
- Modify: `ferramentas/instalar.ps1`
- Test: `tests/test_instalador_exe.py`, `tests/test_documentos.py::test_instalador_cuida_do_webview2` (continua passando)

**Interfaces:**
- Consumes: Task 1 (todas as funções).
- Produces: linha de comando usada pelo Inno (Task 4) e pela Sandbox (Task 5):
  `instalar.ps1 [-Automatico] [-SemAtalho] [-Modelo X] [-SemWebView2] [-Voz kokoro|piper] [-Cidade "..."] [-SemPerguntas] [-Status arq.txt] [-Antiga pasta]`
  Status: `n|9|texto` a cada passo; `aviso|texto` em cada `Aviso`; `erro|texto` no `Falha`; `fim|ok` no fim. Código de saída 0 = sucesso.

- [ ] **Step 1: Testes estáticos** em `tests/test_instalador_exe.py`:
  - `test_parametros_novos`: o bloco `param(` contém `$Voz`, `$Cidade`, `$SemPerguntas`, `$Status`, `$Antiga`; o arquivo faz dot-source de `instalar_funcoes.ps1`.
  - `test_read_host_so_em_perguntar`: `Read-Host` aparece exatamente 1 vez, dentro de `function Perguntar`, e `Perguntar` começa com um `throw` se `$SemPerguntas -or $Automatico`.
  - `test_respostas_gravadas_antes_dos_downloads`: no texto, `Salvar-Pessoal 'voz' 'motor'` e `Salvar-Pessoal 'cerebro' 'modelo'` vêm depois de `uv sync` e antes de `Passo 6`.
  - `test_pula_perguntas_ja_respondidas`: existe `Ler-Pessoal` para `'voz' 'motor'` e `'cerebro' 'modelo'`; cidade só é perguntada quando `$primeira`.
  - `test_pull_so_sem_modelo`: `ollama pull` fica dentro de `if (-not (Tem-Modelo ...))`.
  - `test_status_em_passo_aviso_falha`: `Passo`, `Aviso` e `Falha` chamam `Escrever-Status`; existe `Escrever-Status $Status 'fim|ok'`.
  - `test_antiga_antes_do_passo_1`: `Copiar-Antiga` e `Limpar-AtalhosAntigos` aparecem antes de `Passo 1`, só se `$Antiga`.
- [ ] **Step 2:** `uv run pytest tests/test_instalador_exe.py -q` → Expected: os 7 novos FAIL.
- [ ] **Step 3: Implementar.** Pontos que o teste não fixa:
  - Prioridade das respostas: parâmetro > `config.local.toml` > (`-Automatico`: piper / qwen3:8b) > pergunta. `$primeira = -not (motor e modelo já no config.local.toml)` calculado no início (antes de qualquer cópia, mas depois de `Copiar-Antiga`).
  - Bloco "respostas" logo depois do `uv sync` (passo 5): resolve voz e modelo (perguntas do console iguais às de hoje, mesma ordem: voz, placa), grava os dois e, se `-Cidade` não vazio, a cidade (sem `"`). As perguntas antigas dos passos 6, 7 e 9 saem de lá; o passo 9 só pergunta a cidade se `$primeira` e sem `-Cidade`.
  - `-Antiga`: no começo, `Copiar-Antiga $Antiga $Raiz` e `Limpar-AtalhosAntigos $Antiga @(<Desktop>\Morrigan.lnk, <Startup>\Morrigan.lnk)`; mensagem `Ok` com o que foi copiado. Erro de pasta estranha vira `Falha`.
  - Cabeçalho de comentários atualizado com os parâmetros novos.
- [ ] **Step 4:** `uv run pytest tests/test_instalador_exe.py tests/test_documentos.py -q` → Expected: all passed.
- [ ] **Step 5: Commit** `git commit -am "Instalador: respostas por parâmetro, status para o .exe, não pergunta de novo, pasta antiga"`

### Task 3: Fechar a Morrigan aberta

**Files:**
- Create: `ferramentas/fechar_morrigan.ps1`
- Test: `tests/test_instalador_exe.py`

**Interfaces:**
- Produces: `fechar_morrigan.ps1 [-Modulo morrigan]` — encerra (`Stop-Process -Force`) todo `python.exe`/`pythonw.exe` cuja `CommandLine` (via `Get-CimInstance Win32_Process`) casa com `-m\s+<Modulo>(\.\S+)?(\s|$)`; sai com 0 mesmo sem achar nada; espera até 5 s os processos sumirem.

- [ ] **Step 1:** `test_fechar_so_o_modulo_pedido`: sobe `sys.executable -c "import time; time.sleep(60)" -m morrigan_teste_fechar` e outro com `-m morrigan_teste_outro` (ambos `CREATE_NO_WINDOW`); roda o script com `-Modulo morrigan_teste_fechar` → o 1º termina (`poll()` não é None em 5 s), o 2º continua vivo (mata no `finally`). **Nunca** rodar o script com o módulo padrão no teste.
- [ ] **Step 2:** rodar → Expected: FAIL (script não existe).
- [ ] **Step 3:** Implementar.
- [ ] **Step 4:** rodar → Expected: PASS.
- [ ] **Step 5: Commit** `git add ferramentas/fechar_morrigan.ps1 tests/test_instalador_exe.py` / `git commit -m "Instalador: fecha a Morrigan aberta antes de atualizar ou desinstalar"`

### Task 4: Script do Inno e geração do `.exe`

**Files:**
- Create: `ferramentas/morrigan.iss`, `ferramentas/gerar_exe.ps1`
- Modify: `ferramentas/empacotar.ps1` (parâmetro `-Manter`)
- Test: `tests/test_instalador_exe.py`

**Interfaces:**
- Consumes: Tasks 2 e 3 (linhas de comando e formato do status).
- Produces: `gerar_exe.ps1` → `dist\Morrigan-Setup-<versão>.exe` (`<versão>` de `morrigan/__init__.py`). ISCC recebe `/DVersao=<v> /DPacote=<dist\Morrigan> /DIcone=<dist\morrigan.ico>`. Parâmetros de linha de comando do `.exe`: `/VERYSILENT /DIR=… /VOZ=piper|kokoro /MODELO=qwen3:… /CIDADE=… /ANTIGA=… /SEMWEBVIEW2=1`; desinstalador: `/APAGARDADOS=1`.

- [ ] **Step 0 (parada):** se o `ISCC.exe` não existe, pedir o ok do usuário e rodar `winget install JRSoftware.InnoSetup` (escopo do usuário). Procurar o ISCC em `$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe` e `${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe`.
- [ ] **Step 1: Testes estáticos** (`test_iss_*`):
  - `test_iss_basico`: contém `AppId={{290D0699-93AF-4233-98D4-2A7004E32FC7}`, `PrivilegesRequired=lowest`, `DefaultDirName={localappdata}\Morrigan`, `BrazilianPortuguese.isl`, `OutputBaseFilename=Morrigan-Setup-{#Versao}`, `MinVersion=10.0.17763`.
  - `test_iss_sem_dados`: a seção `[Files]` tem só entradas com `Source: "{#Pacote}\…"` e nenhum nome de dado das Global Constraints aparece em `[Files]`.
  - `test_iss_desinstala_sem_dados_por_padrao`: `MB_DEFBUTTON2` na pergunta de apagar dados; `[UninstallDelete]` tem `.venv`, `vozes`, `.cache`, `morrigan.ico`, `morrigan`, `ferramentas` e os 3 atalhos (`{userprograms}`, `{userdesktop}`, `{userstartup}` `\Morrigan.lnk`) e nenhum dado; `APAGARDADOS` presente.
  - `test_iss_texto_dos_downloads`: contém `isto pode levar até 40 minutos` e `há ` + `min`.
  - `test_empacotar_manter`: `empacotar.ps1` tem `[switch] $Manter` e só apaga `dist\Morrigan` sem ele.
  - `test_gera_exe` (skip se não há ISCC): roda `gerar_exe.ps1` (sem janela) → existe `dist\Morrigan-Setup-<versão>.exe` > 1 MB, e o zip continua sendo gerado.
- [ ] **Step 2:** rodar → Expected: FAIL.
- [ ] **Step 3: Implementar o `.iss`.** Decisões fixas:
  - `[Setup]`: `WizardStyle=modern`, `DisableDirPage=yes`, `DisableProgramGroupPage=yes`, `UsePreviousAppDir=yes`, `CloseApplications=no`, `ArchitecturesAllowed=x64compatible`, `SetupIconFile={#Icone}`, `UninstallDisplayIcon={app}\morrigan.ico`, `OutputDir` = `dist`, `AppVersion={#Versao}`, `AppName=Morrigan`, `AppPublisher=Nidragnnar`.
  - `[Files]`: `Source: "{#Pacote}\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion` e `Source: "{#Pacote}\ferramentas\fechar_morrigan.ps1"; Flags: dontcopy`.
  - `[Tasks]`: `atalho` "Criar atalho na área de trabalho" (marcada), `iniciar` "Iniciar com o Windows" (`Flags: unchecked`).
  - Páginas próprias (ordem): "Já usava a Morrigan?" (opção "É a primeira vez" / "Já usava (escolher a pasta antiga)") → pasta antiga (`CreateInputDirPage`, só se a 2ª opção; valida `morrigan\__init__.py`) → voz (Feminina (Kokoro) / Masculina (Piper)) → placa (3 opções com os textos do `instalar.ps1`) → cidade (opcional). `ShouldSkipPage`: perguntas e tarefas somem se `{app}\config.local.toml` ou o da pasta antiga já têm `[voz] motor` e `[cerebro] modelo` (função Pascal `JaRespondido(arquivo): Boolean`, parser por linha igual ao `Ler-Pessoal`); "Já usava" some se `{app}` já respondido.
  - `PrepareToInstall`: `ExtractTemporaryFile('fechar_morrigan.ps1')` e roda escondido (`SW_HIDE`, espera). `InitializeUninstall`: roda `{app}\ferramentas\fechar_morrigan.ps1` igual.
  - `CurStepChanged(ssPostInstall)`: monta a linha do `instalar.ps1` (`-SemPerguntas -SemAtalho -Status "{tmp}\status.txt"` + `-Voz/-Modelo/-Cidade` só na primeira, `-Antiga` se escolhida, `-SemWebView2` se `/SEMWEBVIEW2=1`; cidade sem `"` nem `%`), roda por `{cmd} /c "powershell … > "{app}\instalacao.log" 2>&1"` com `SW_HIDE` e `ewWaitUntilTerminated`. Antes, `SetTimer(0, 0, 500, CreateCallback(@LerStatus))`; depois, `KillTimer`. `LerStatus` lê o status (`LoadStringsFromFile`), põe "Passo n de 9: texto" no `WizardForm.StatusLabel`, a posição do passo no `ProgressGauge`, e no `FilenameLabel` "há N min — isto pode levar até 40 minutos" quando o passo atual passa de 1 min (tempo por `GetTickCount` desde a troca de passo); uma `TNewProgressBar` extra com `Style := npbstMarquee` fica visível enquanto o PowerShell roda. Se o status chegar com acentos errados, gravar o status em UTF-16 LE no Task 2 (ruling no ledger).
  - Sucesso (código 0): cria `{userprograms}\Morrigan.lnk` (sempre) e `{userdesktop}\Morrigan.lnk` (se primeira e tarefa `atalho`) com `CreateShellLink` (`{app}\.venv\Scripts\pythonw.exe`, `-m morrigan`, pasta `{app}`, ícone `{app}\morrigan.ico`); se primeira e tarefa `iniciar`, roda `pythonw -c "from morrigan.bandeja import definir_inicio_com_windows; definir_inicio_com_windows(True)"` escondido. Avisos (`aviso|`) vão para o texto da página final.
  - Falha (≠ 0): sem atalhos; `MsgBox` com o texto do último `erro|` + "Feche, abra de novo e rode o instalador outra vez." e pergunta "Abrir o registro da instalação?" (`ShellExec` no `instalacao.log`); página final diz que não terminou; o `[Run]` não roda.
  - `[Run]`: `{app}\.venv\Scripts\pythonw.exe` `-m morrigan`, `WorkingDir: {app}`, `Flags: postinstall nowait skipifsilent`, `Check: InstalouBem`, descrição "Abrir a Morrigan agora".
  - Desinstalação: em `usUninstall`, se `/APAGARDADOS=1` ou (não silencioso e `MsgBox('Apagar também as suas memórias, lembretes, histórico e ajustes?', mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES`), marca para apagar; em `usPostUninstall` apaga os padrões de dados das Global Constraints + `*.log.*`, `*.tmp`, `install-log*.txt` e tenta `RemoveDir({app})`; se não silencioso, `MsgBox` final: "O Ollama continua instalado (outros programas podem usar). Para tirar: Configurações > Aplicativos > Ollama."
- [ ] **Step 4:** `empacotar.ps1 -Manter` mantém `dist\Morrigan`; `gerar_exe.ps1`: roda `empacotar.ps1 -Manter`, gera `dist\morrigan.ico` com o `.venv` do repositório (`bandeja._imagem((150, 80, 200))`, mesmos tamanhos do `instalar.ps1`), chama o ISCC, apaga `dist\Morrigan` e mostra o caminho e o tamanho do `.exe`.
- [ ] **Step 5:** `uv run pytest tests/test_instalador_exe.py -q` → Expected: all passed (com `test_gera_exe` rodando de verdade se o ISCC estiver instalado).
- [ ] **Step 6: Commit** `git add ferramentas/morrigan.iss ferramentas/gerar_exe.ps1 ferramentas/empacotar.ps1 tests/test_instalador_exe.py` / `git commit -m "Instalador .exe: script do Inno Setup e gerar_exe"`

### Task 5: Sandbox testa o `.exe`

**Files:**
- Modify: `ferramentas/sandbox/testar_na_sandbox.ps1`, `ferramentas/sandbox/rodar_teste.ps1`
- Test: `tests/test_instalador_exe.py` (estático); execução real na Sandbox no fim (com ok)

**Interfaces:**
- Consumes: Task 4 (parâmetros do `.exe` e do desinstalador), `atualizacao.py` (`semear`/`conferir` sem mudanças, rodando com `cwd` na pasta da Morrigan).
- Produces: `testar_na_sandbox.ps1 -Exe [-Anterior X.zip]`; etapas em `etapas.tsv`.

- [ ] **Step 1:** `test_sandbox_modo_exe`: `testar_na_sandbox.ps1` tem `[switch] $Exe` e chama `gerar_exe.ps1`; `rodar_teste.ps1` tem as marcas `exe primeira`, `exe por cima`, `desinstalar sem dados`, `desinstalar com dados`, usa `/APAGARDADOS=1`, `/DIR=` e espera o desinstalador pelo sumiço de `unins000.exe` (não pelo processo, que se relança).
- [ ] **Step 2:** rodar → Expected: FAIL.
- [ ] **Step 3: Implementar** o roteiro do modo `.exe` em `rodar_teste.ps1` (quando `pacote\Morrigan-Setup.exe` existe):
  1. Se há `Morrigan-anterior.zip`: instala o zip em `trabalho\Antiga` (função `Instalar` com destino como parâmetro) e roda `semear` lá.
  2. `.exe` silencioso: `/VERYSILENT /SUPPRESSMSGBOXES /DIR=trabalho\Morrigan /VOZ=piper /MODELO=qwen3:1.7b` (+ `/ANTIGA=trabalho\Antiga` se houver; + `/SEMWEBVIEW2=1` com a marca) → marca `exe primeira` (código 0 e `.venv` existe); copia `instalacao.log` para os resultados; se houve antiga, `conferir` → `atualizacao.json`.
  3. Sobe `pythonw -m morrigan` da pasta nova, espera 20 s, roda o `.exe` de novo sem respostas → marca `exe por cima` (código 0, a Morrigan foi fechada, `config.local.toml` ainda com `qwen3:1.7b`); `conferir` de novo se houve antiga.
  4. `checagem.py` como hoje.
  5. `unins000.exe /VERYSILENT /SUPPRESSMSGBOXES` → marca `desinstalar sem dados` (somem `.venv`, `vozes`, `morrigan\`, `unins000.exe`, os 3 atalhos; ficam `memoria.json` e `config.local.toml` quando semeados, ou `config.local.toml` sem antiga).
  6. `.exe` silencioso de novo e `unins000.exe /VERYSILENT /SUPPRESSMSGBOXES /APAGARDADOS=1` → marca `desinstalar com dados` (pasta `trabalho\Morrigan` não existe mais).
  - `testar_na_sandbox.ps1 -Exe`: roda `gerar_exe.ps1` e copia o `.exe` para a entrada como `Morrigan-Setup.exe` (removido da entrada quando sem `-Exe`).
- [ ] **Step 4:** rodar → Expected: PASS.
- [ ] **Step 5: Commit** `git commit -am "Sandbox: teste do instalador .exe (primeira, por cima, desinstalar com e sem dados)"`

### Task 6: Documentos

**Files:**
- Modify: `README.md`, `GUIA.md`, `LEIA-ME.txt`
- Test: `tests/test_documentos.py`

- [ ] **Step 1:** `test_documentos_falam_do_exe`: `README.md` e `LEIA-ME.txt` contêm `Morrigan-Setup`, `Mais informações` e `Executar assim mesmo`; `GUIA.md` ou `LEIA-ME.txt` contém `Aplicativos` (desinstalar) e explica que o Ollama fica; README cita `gerar_exe.ps1` e `-Exe` na tabela da Sandbox.
- [ ] **Step 2:** rodar → Expected: FAIL.
- [ ] **Step 3:** Escrever: como instalar pelo `.exe` (aviso azul do SmartScreen: "Mais informações > Executar assim mesmo"), atualizar (rodar o `.exe` novo), desinstalar ("Configurações > Aplicativos > Morrigan"; dados só se marcar; Ollama fica e como tirar), "quem já usava pelo zip: escolha a pasta antiga". O zip continua descrito para quem programa.
- [ ] **Step 4:** `uv run pytest -q` → Expected: all passed; `ruff --select F` limpo.
- [ ] **Step 5: Commit** `git commit -am "Documentos: instalador .exe"`

---

**Depois das tarefas (fora do plano de código):** revisão final (Opus), uma passada de correções, Sandbox `-Exe -Anterior <zip da v0.4.1>` com o ok do usuário, relatório e tabela de testes manuais (janelas, textos, progresso, desinstalar clicando). Versão e Release ficam para depois, com o ok do usuário.
