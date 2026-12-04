# Acertos do instalador Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans. Steps use checkbox (`- [ ]`) syntax.

**Goal:** os 8 acertos do desenho no `.exe` e nos `.ps1`, com a Sandbox cobrindo a primeira instalação completa.

**Architecture:** mudanças locais em `ferramentas/fechar_morrigan.ps1`, `instalar.ps1`, `instalar_funcoes.ps1`,
`morrigan.iss` e no roteiro da Sandbox; testes em `tests/test_instalador_exe.py`.

**Tech Stack:** Inno Setup 6.7, PowerShell 5.1, pytest.

**Spec:** `docs/superpowers/specs/2026-12-04-acertos-instalador-design.md`

## Global Constraints

- Os mesmos do plano `2026-12-03-instalador-exe.md` (pt-BR, BOM nos `.ps1`/`.iss`, testes sem janela, nunca
  fechar a Morrigan do usuário nos testes, nada no main/push/Release sem ok).
- Formato do status ganha `pid|N`; `erro|` continua sendo a última causa.

## Review Focus

1. Fechar a Morrigan de outra pasta (a do desenvolvedor) ao atualizar → nunca (teste do Task 1 com duas `.venv`).
2. Cancelar → nenhum PowerShell/uv/ollama sobrando e rodar de novo continua (Sandbox, Task 4).
3. Erro de rede fora do `Falha` → mensagem com o passo (teste do Task 2 rodando um trecho que falha).
4. Desinstalar com atalho da área de trabalho de uma Morrigan do zip → atalho fica (teste do Task 3 reusa `Limpar-AtalhosAntigos`).
5. Atualização apaga só `morrigan` e `ferramentas` → nenhum dado (teste estático do `[InstallDelete]`).

---

### Task 1: Fechar só a Morrigan da pasta

**Files:** `ferramentas/fechar_morrigan.ps1`, `ferramentas/morrigan.iss`, `tests/test_instalador_exe.py`

- [ ] Teste `test_fechar_so_a_da_pasta`: cria duas venvs (`uv venv` em `tmp/a/.venv` e `tmp/b/.venv`, sem rede), sobe
  `-c "import subprocess,sys,time; subprocess.Popen([sys.executable,'-c','import time; time.sleep(60)','-m','morrigan.corvo']); time.sleep(60)" -m morrigan`
  com o python de cada uma; roda `fechar_morrigan.ps1 -Pastas <tmp/a>` → o pai e o filho de `a` terminam, os de `b` seguem.
  `test_fechar_sem_pastas_nao_fecha_nada`: sem `-Pastas`, código 0 e os processos seguem. Remove o teste antigo do `-Modulo`.
- [ ] RED; implementar (raízes = `ExecutablePath` começando com `<pasta>\.venv\` + `CommandLine` com `-m morrigan…`; mais
  os descendentes por `ParentProcessId`); GREEN.
- [ ] `.iss`: `PrepareToInstall` passa `-Pastas "{app}"` (e a antiga, se houver); `InitializeUninstall` passa `{app}`.
  Teste estático: as duas chamadas têm `-Pastas`.
- [ ] Commit "Instalador: fecha só a Morrigan da pasta instalada".

### Task 2: Erro com motivo, pasta em branco, barra final

**Files:** `ferramentas/instalar.ps1`, `ferramentas/instalar_funcoes.ps1`, `ferramentas/morrigan.iss`, testes

- [ ] `test_erro_fora_do_falha_vai_para_o_status`: o `instalar.ps1` tem um `trap` no topo que chama
  `Erro-Inesperado $Status $script:passo $_` (nova função em `instalar_funcoes.ps1`); teste da função:
  `Erro-Inesperado arq 6 'Impossível conectar'` grava `erro|Passo 6: Impossível conectar. Confira a internet e rode o instalador de novo.`
  e não duplica se o último `erro|` já existe (veio do `Falha`).
- [ ] `test_pasta_antiga_normalizada`: `Copiar-Antiga` e `Limpar-AtalhosAntigos` aceitam `<pasta>\.` e `<pasta>\` iguais a `<pasta>`.
- [ ] Testes estáticos do `.iss`: `NextButtonClick` recusa `Trim(PaginaAntiga.Values[0]) = ''`; cidade passa por
  `SemBarraFinal`; pasta antiga na raiz ganha `.`; comentário sobre `%`.
- [ ] RED → implementar → GREEN; commit "Instalador: erro com motivo, pasta antiga em branco, barra final".

### Task 3: Atalhos na desinstalação e arquivos velhos

- [ ] Testes estáticos: `[UninstallDelete]` não tem mais `{userdesktop}`/`{userstartup}`; o `InitializeUninstall` chama
  `Limpar-AtalhosAntigos` com `{app}` e os dois atalhos; `[InstallDelete]` tem só `{app}\morrigan` e `{app}\ferramentas`.
- [ ] RED → implementar → GREEN; `gerar_exe.ps1` compila; commit "Instalador: desinstalar só tira os atalhos desta pasta; atualização sem arquivos velhos".

### Task 4: Cancelar e Sandbox

- [ ] `instalar.ps1` grava `pid|$PID` logo no começo. `.iss`: botão "Cancelar" (`TNewButton`) visível só enquanto o PowerShell
  roda; confirmação "Cancelar a instalação? Rode o instalador de novo depois para continuar de onde parou."; mata com
  `taskkill /PID N /T /F`; `/CANCELARTESTE=segundos` faz o mesmo sem perguntar. Cancelado → código 1, página final "cancelada".
- [ ] Sandbox `-Exe` sem `-Anterior`: `exe cancelado` (código 1, nenhum `powershell`/`uv`/`ollama pull` de pé 10 s depois),
  `exe primeira` com `/CIDADE="São José d'Ávila (SP) & 1^!"` e `/DIR` em `trabalho\Pasta Ação\Morrigan` (cidade igual no
  `config.local.toml`), depois o resto como hoje.
- [ ] Testes estáticos (pid no status, botão, `taskkill /T`, marcas da Sandbox); commit; Sandbox com o ok já dado.
