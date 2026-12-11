# E2 — Memória v3 (desenho)

**Por quê:** hoje a memória guarda frases soltas e busca por palavras. Quem conversa sobre um projeto
("Kingdom of Ashes") quer que ela traga tudo dele, saiba de onde tirou cada coisa e não guarde duas
versões que se contradizem. Fonte: auditoria 0.5.0, seção E2 e etapa 5.

**Decisão do usuário:** sem embeddings nesta etapa (nada é baixado). A busca continua por palavras.

## O que muda

1. **Formato v3** (`memoria.json`, `"versao": 3`). Cada lembrança ganha:
   - `origem`: `{"via": "voz" | "sugestao" | "painel" | "correcao" | "antes", "frase": "...", "quando": "..."}`
     (`antes` = veio da v2, sem a frase);
   - `tipo`: `duradoura` ou `temporaria`, com `validade` (data ISO) na temporária;
   - `entidades`: nomes de projetos e pessoas ("Kingdom of Ashes", "Ana").
2. **Migração automática v2 → v3** ao abrir: antes de gravar, copia o arquivo para
   `memoria.json.v2.bak` (só se a cópia ainda não existir). A v3 só acrescenta campos: uma versão antiga
   lê o arquivo novo e ignora o resto, e a cópia volta tudo como era.
3. **Temporárias:** "esta semana estou de férias", "hoje estou de folga", "até sexta estou viajando",
   "este mês estou sem carro", "amanhã tenho prova". A validade sai da expressão; vencida, a lembrança
   some sozinha (ao abrir e ao buscar). Não contam no limite de 300 (no máximo 50 temporárias). Vão ao
   cérebro com "(vale até 14/12)".
4. **Entidades e projetos:** nome depois de projeto/jogo/livro/app/canal/empresa/banda/série
   ("meu projeto Kingdom of Ashes…", "projeto chamado X") e nome próprio depois de parente/amigo
   ("minha irmã Ana"). Uma lembrança nova que cita um nome já conhecido herda a entidade. Quando a
   pergunta cita o nome (comparação exata, sem acento), **todas** as lembranças dele vão ao cérebro
   (até 15), além das de sempre. "O que você sabe sobre meu projeto X" também.
5. **"De onde você tirou isso?"** (e "como você sabe disso?", "quem te disse isso?"): procura, entre as
   lembranças que foram ao cérebro no último pedido, as que aparecem na última resposta, e diz a origem
   ("Você me disse por voz em 03/12: 'lembra que eu…'"). Sem nenhuma: "Isso não veio da minha memória:
   é conhecimento geral e pode estar errado." "De onde você tirou que eu gosto de café?" busca o termo.
6. **Contradição:** lembrança nova que contraria uma antiga → ela pergunta "Antes você disse que X.
   Troco por: Y?" e nunca guarda as duas sem perguntar. Contradiz quando são do mesmo assunto ou entidade
   e: (a) a única diferença é um "não"; (b) gosto virou desgosto sobre a mesma coisa; (c) mesmo
   atributo de valor único (moro, trabalho, estudo, idade, aniversário); (d) mesma entidade e pelo menos
   metade das palavras em comum (sem contar "tem", "projeto", "irmã"...). A pergunta oferece três saídas:
   "troca", "as duas" ou "não" (deixa como estava; na sugestão do cérebro, conta como recusa). Revisão:
   a pergunta de três saídas evita que uma falsa contradição apague uma lembrança com um "sim".

## Fora desta etapa
Busca por significado (embeddings); painel mostrando origem e entidades (E7).

## Critérios
(a) migração com cópia, testada em dados falsos e reversível; (b) "Kingdom of Ashes" traz as lembranças
do projeto; (c) "de onde você tirou isso?" responde; (d) contradição pergunta; (e) busca abaixo de 10 ms
com 300 duradouras e 50 temporárias.
