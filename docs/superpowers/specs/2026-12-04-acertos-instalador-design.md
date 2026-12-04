# Morrigan — Acertos do instalador `.exe` (desenho curto)

Data: 2026-12-04 · Estado: aprovado por você em 04/12

## Por quê

Os amigos já recebem o `Morrigan-Setup` (0.4.2). A revisão final deixou 9 pontos menores; estes são os
que afetam quem instala, mais um teste de Sandbox que ainda faltava (a primeira instalação completa pelo `.exe`).

## Abordagens

- **Corrigir cada ponto no lugar (escolhida):** mudanças pequenas no `.iss` e nos `.ps1`, cada uma com teste.
- Reescrever a chamada do PowerShell sem o `cmd /c` (resolveria o ponto 5 também): mexe no que já passou na
  Sandbox e o registro da instalação perderia a saída do `uv`/`ollama`. Descartada.

## O que muda

1. **Fechar só a Morrigan desta pasta:** `fechar_morrigan.ps1 -Pastas a,b` encerra os `python(w)` que rodam
   `-m morrigan…` a partir de `<pasta>\.venv\` e todos os processos filhos deles (o Python de base, o corvo,
   o painel). Sem `-Pastas`, não fecha nada. O `.exe` passa `{app}` (e a pasta antiga, na migração).
2. **Erro com motivo:** um `trap` no `instalar.ps1` grava `erro|Passo N: <mensagem>. Confira a internet e
   rode o instalador de novo.` para qualquer erro que não passou pelo `Falha`.
3. **Pasta antiga em branco** é recusada na página.
4. **Barra final:** cidade sem `\` no fim; pasta antiga na raiz (`D:\`) vai como `D:\.`; o `.ps1` compara
   pastas já normalizadas.
5. **`%` no nome do usuário:** não muda (raríssimo; anotado no `.iss`).
6. **Desinstalar** só apaga os atalhos da área de trabalho e de Inicializar que apontam para `{app}`
   (`Limpar-AtalhosAntigos`); o do Menu Iniciar continua no `[UninstallDelete]`.
7. **Cancelar:** botão "Cancelar" na página de progresso, com confirmação; encerra o PowerShell e os filhos
   (`taskkill /T` no PID que o `.ps1` grava como `pid|N`). A página final diz "cancelada; rode de novo para
   continuar". Para a Sandbox: `/CANCELARTESTE=segundos` cancela sozinho, sem pergunta.
8. **Arquivos velhos:** `[InstallDelete]` apaga `{app}\morrigan` e `{app}\ferramentas` antes da cópia.
9. **Sandbox `-Exe` sem `-Anterior`:** cancela a primeira tentativa no meio (deve sair com código 1 e sem
   PowerShell sobrando), roda de novo até o fim com a cidade `São José d'Ávila (SP) & 1^!` e a pasta
   `trabalho\Pasta Ação\Morrigan`, e confere a cidade no `config.local.toml`.

## Fora

`%` no nome do usuário; o pedido escondido do Visual C++ (só num PC real); assinatura de código.
