# E4 — Rotinas v2

## Por quê
As rotinas de hoje (`[rotinas]` no config: uma lista de frases) funcionam, mas:
- enquanto a rotina roda a Morrigan não ouve nada, então não dá para parar no meio;
- o fim só diz "Rotina X pronta" ou "não entendi: ..."; não diz o que falhou de verdade (o Steam não abriu);
- passo sensível (desligar o PC, modo jogo) é bloqueado em silêncio, em vez de confirmado;
- abre de novo o que já está aberto;
- não há rotina pronta para quem nunca abriu o config.

## Metas
1. **Cada passo é uma ação conhecida**: a frase do passo passa pelas regras (nunca pelo cérebro) e vira um
   comando de habilidade. Passo que as regras não entendem é avisado no fim e não roda.
2. **Roda em segundo plano**: a Morrigan continua ouvindo. "Morrigan, para" (ou "cancela a rotina", "chega")
   interrompe entre um passo e outro em menos de 1 s. Durante a rotina, outro pedido recebe
   "Estou no meio da rotina X. Diga 'para' se quiser interromper."
3. **Confirmação única no início**: se algum passo pede confirmação (desligar, reiniciar, cancelar todos os
   lembretes), ela pergunta uma vez antes de começar ("A rotina X vai desligar o computador. Posso seguir?").
   "Não" ou silêncio: não faz nada.
4. **Pular o que já está feito**: abrir um programa que já tem janela aberta; volume que já está no valor.
5. **Resumo no fim**: "Rotina X pronta." / "Fiz 4 de 5. Não achei o Steam." / "Parei a rotina X: fiz 2 de 5."
   Passos que informam (lembretes, computador, clima, hora...) falam o resultado depois do resumo.
6. **Duas rotinas prontas** no `config.toml` (editáveis pelo `config.local.toml` com o mesmo nome):
   - "prepara meu ambiente de trabalho": abre o Google, volume em 30, lembretes.
   - "prepara o PC para jogar": modo jogo e a checagem do E5 ("meu PC está pronto para jogar?").
7. **O cérebro só escolhe pelo nome**: ação nova `rotina`, alvo = nome de uma rotina que existe; o prompt
   lista os nomes. Nome que não existe: "Não conheço essa rotina." O cérebro nunca cria passo.

## Não metas
- Editor de rotinas no painel (E7). Continua pelo arquivo.
- Dois pedidos numa frase só ("abre o Spotify e põe Legião Urbana").
- Passos com espera ("espera 5 minutos") ou condição.

## Anti-metas
- Rotina rodar passo que o usuário não escreveu, ou o cérebro inventar passo.
- "Para" sozinho deixar de pausar a música fora de rotina.
- Rotina antiga do config parar de funcionar.

## Como (decisões)
- `morrigan/rotinas.py`: `planejar()` transforma a rotina em passos (rotina dentro de rotina se expande,
  até 2 níveis, como hoje); `Execucao` roda os passos numa linha de fundo com um `threading.Event` para
  cancelar; `resumo()` monta a fala.
- Habilidade nova `rotinas` (ação `rotina`). A frase "modo trabalho" / "ativa o modo trabalho" continua
  reconhecida antes das regras; o nome é comparado sem artigos e possessivos ("prepara o ambiente de
  trabalho" = "prepara meu ambiente de trabalho").
- Resultado de cada passo: o executor devolve texto e se deu certo (falha = não rodou, bloqueado, ou evento de
  falha da habilidade: `abrir.nao_achou`, `resultado.falha` etc.).
- Segurança, origem "rotina" (o usuário escreveu a rotina no arquivo): desligar, reiniciar e cancelar todos os
  lembretes passam de "bloqueado" para "confirma no início"; modo jogo, não perturbe, voz, diagnóstico passam a
  "direto". Continuam bloqueados: encerrar e reiniciar a Morrigan, primeiros passos, repetir, memória
  (guardar/corrigir/esquecer). Pelo cérebro, a ação `rotina` confirma ("Quer que eu rode a rotina X?").
- A linha de fundo inicializa o COM (volume) antes dos passos.
- O resumo chega pelo mesmo caminho dos avisos de lembrete (fila do laço principal).
- Painel ("Rodar" na rotina): mesma execução em fundo; se tiver passo que pede confirmação, recusa com
  "Essa rotina pede confirmação; peça por voz."

## Abordagens consideradas
1. **Linha de fundo + "para" pelo laço normal (escolhida)**: a escuta continua como sempre; nada de microfone
   disputado.
2. Ouvir 1 s entre os passos no próprio laço: atrasa toda rotina e perde o "para" dito durante um passo.
3. Formato novo no config (tabelas com `acao`/`alvo`): mais "declarativo", mas quebra o costume e as rotinas
   antigas; a frase passando só pelas regras já dá uma ação conhecida por passo.

## Critérios de pronto
(a) passo que falha é dito pelo nome; (b) "para" interrompe em menos de 1 s; (c) passo sensível confirma uma
vez no início; (d) o cérebro só escolhe rotinas existentes (teste de segurança); (e) rotinas antigas continuam.
