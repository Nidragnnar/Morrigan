# E1: contexto curto (desenho)

## Por quê

Hoje cada frase é entendida sozinha. "Abre o Spotify" funciona, mas logo depois "fecha ele" tenta fechar um
programa chamado "ele", "faz de novo" e "e amanhã?" vão para o cérebro sem ele saber o que acabou de
acontecer, e depois de um comando é preciso dizer "Morrigan" de novo. O E1 faz ela entender continuações
curtas, sem mandar a conversa inteira ao modelo e sem agir em suposição perigosa.

## Decisões

- **Spotify:** ela só abre a busca; o play é seu (sem a API, que exige internet, login e Premium).
- **Referências por regra, antes do cérebro:** rápidas, iguais em qualquer modelo, testáveis.
- **Memória de curto prazo só na memória do processo:** últimas ações dos últimos **2 minutos**; nada vai
  para o disco. A conversa continua com a regra atual (6 mensagens, 30 minutos).
- **O cérebro recebe uma linha** com as últimas ações (no máximo 3), não o histórico de comandos.

## O que ela entende

| Você diz | Depois de | Ela faz |
|---|---|---|
| "faz de novo", "de novo", "novamente", "outra vez", "mais uma vez" | qualquer ação recente | repete a última ação |
| "agora faz o contrário", "o contrário" | volume, mudo/som, abrir/fechar, próxima/anterior, modo jogo, não perturbe | a ação inversa |
| "mais", "mais um pouco", "aumenta", "abaixa", "menos" | volume | sobe ou desce de novo |
| "abre ele", "abre de novo", "fecha ele", "fecha ela" | abrir, fechar ou ir para um programa | o mesmo programa |
| "e amanhã?", "e no sábado?", "e depois de amanhã?" | clima | o clima do dia novo |
| "e o euro?", "e o bitcoin?" | cotação | a cotação da outra moeda |
| "quanto custa isso?" | pesquisa | pesquisa o preço do que foi pesquisado |
| "coloca Legião Urbana" | Spotify aberto ou buscado | pergunta "Quer ouvir alguma música específica de Legião Urbana?" e busca a música com o artista ("Tempo Perdido Legião Urbana") ou só o artista |
| "me explica melhor", "quanto custa isso?" sem pesquisa, o resto | — | vai para o cérebro, com a linha de contexto |

"Fecha isso" continua fechando a janela da frente, como hoje.

## Segurança

- Ação vinda de referência tem a origem **`contexto`**. Ela segue o risco das regras, mas estas sempre
  confirmam: desligar, reiniciar, bloquear, fechar janela, digitar, apertar tecla, guardar ou corrigir
  lembrança, esquecer, cancelar todos os lembretes. Fechar a Morrigan por referência é bloqueado.
- **Ambíguo pergunta, nunca adivinha:** dois programas possíveis ("Fecho o Spotify ou o Chrome?"); nenhum
  ("Fechar qual programa?"). Sem nada recente para repetir ou desfazer, ela diz isso.
- Não repete: falar de novo, fechar a Morrigan, memória, guia e reiniciar a Morrigan.

## Continuação depois de comandos

Depois de abrir ou ir para um programa, Spotify, clima, cotação, volume, pesquisa e próxima/anterior, ela
escuta 5 s sem precisar do nome (como já faz depois de conversa). Nessa janela **só atende o que as regras ou
o contexto entendem**; o resto é ignorado (TV, gente na sala). Não abre no modo jogo.
Chave nova: `[escuta] continuar_depois_de_comando = true`.

## Critérios (da auditoria)

1. Bateria de 40 ou mais diálogos de 2 a 3 falas com o resultado certo, incluindo os 7 exemplos do pedido.
2. Toda referência ambígua pergunta.
3. Nenhuma ação sensível por referência sem confirmação.
4. Entender uma frase continua abaixo de 5 ms.
5. Nenhuma regressão no corpus de frases naturais.
