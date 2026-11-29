# Morrigan: guia rápido

Assistente de voz local para o PC. Tudo roda na sua máquina: o reconhecimento de fala
(Whisper), a voz (Piper) e o "cérebro" (Ollama). Nada é enviado para a internet,
exceto quando você pede uma pesquisa (abre o navegador).

## Como usar

1. Dê dois cliques em `iniciar.bat`. Espere ouvir **"Morrigan pronta."** (leva uns 10 s).
2. Chame de um destes jeitos:
   - Fale **"Morrigan, abre o Chrome"** de uma vez, ou
   - Fale **"Morrigan"**, espere o bipe e fale o pedido, ou
   - Aperte **Ctrl+Alt+M**, espere o bipe e fale o pedido.
3. Depois de uma conversa (pergunta livre), ela escuta mais 5 s sem precisar chamar de novo.
4. Para sair: diga **"tchau Morrigan"** ou feche a janela.

## O que ela entende

| Pedido | Exemplos |
|---|---|
| Abrir programa | "abre o Chrome", "abre o bloco de notas", "inicia o Steam" |
| Fechar programa | "fecha o Chrome" (igual a clicar no X; o programa pergunta se quer salvar) |
| Abrir pasta | "abre a pasta de downloads", "abre documentos" |
| Volume | "aumenta o volume", "abaixa o volume em 20", "volume em 30", "tira o som", "volta o som" |
| Música/vídeo | "pausa a música", "continua", "próxima música", "música anterior" |
| Hora e data | "que horas são?", "que dia é hoje?" |
| Pesquisa | "pesquisa receita de bolo", "toca lofi no YouTube" |
| Janelas | "minimiza tudo" |
| Energia | "bloqueia o computador", "desliga o PC" (pede confirmação e espera 1 minuto), "cancelar desligamento" |
| Conversa | qualquer outra pergunta vai para o modelo local |

## Ajustes (`config.toml`)

- `modo`: `ambos`, `palavra` ou `atalho`.
- `atalho`: a combinação de teclas.
- `[voz] motor`: `piper` (voz neural masculina) ou `windows` (voz Maria, feminina).
- `[ouvido] modelo`: `small` (acerta mais) ou `base` (mais rápido).
- `[cerebro] modelo`: o modelo do Ollama.
- `[apelidos]`: o que você fala = nome do programa no Menu Iniciar.

Se algo der errado, o registro fica em `morrigan.log`.
