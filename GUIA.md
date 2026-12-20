# Morrigan: guia rápido

Assistente de voz local para o PC. Tudo roda na sua máquina: o reconhecimento de fala
(Whisper), a voz (Piper ou Kokoro) e o "cérebro" (Ollama). Só vai para a internet o que você
pede: pesquisas (abrem o navegador), clima (envia o nome da cidade ao Open-Meteo),
cotações (AwesomeAPI) e notícias (RSS do g1).

## Como abrir

- **`iniciar-sem-janela.bat`**: abre só com o ícone **M** perto do relógio (recomendado).
- **`iniciar.bat`**: abre com uma janela que mostra o que ela ouve e responde (bom para testar).
- **Iniciar com o Windows**: clique com o botão direito no ícone **M** e marque "Iniciar com o Windows".

Se tentar abrir duas vezes, a segunda avisa que ela já está aberta.

## Primeiros passos

Na primeira vez que abre, ela confere se te ouve: pede para você dizer **"Morrigan, que horas são?"**,
responde e ensina alguns pedidos (também aparecem num aviso no canto da tela). Diga **"pula"** para pular.
Se ela não te ouvir, explica como conferir o microfone e tenta de novo na próxima abertura (até 3 vezes).
Quem já usava e só atualizou não vê o guia. Para repetir: **"Morrigan, me ensina a te usar"** ou painel >
Diagnóstico > **Refazer os primeiros passos**.

## Como chamar

- Fale **"Morrigan, abre o Chrome"** de uma vez, ou
- Fale **"Morrigan"**, espere o bipe e fale o pedido, ou
- Aperte **Ctrl+Alt+M**, espere o bipe e fale o pedido.

**Interromper:** é só **falar por cima dela**. Ela cala na hora (menos de meio segundo) e o que
você disse vira o próximo pedido, sem precisar chamar "Morrigan" de novo. Se ela tinha feito uma
pergunta ("Quer mesmo desligar?"), o que você disse é a resposta.
- "Para", "chega", "cala a boca" ou "tá bom" por cima dela: ela só cala.
- Tosse, teclado e mouse não devem calá-la; uma pessoa falando alto perto do microfone pode.
- Apertar **Ctrl+Alt+M enquanto ela fala** também faz ela calar.
- Usa **caixa de som** em vez de fone? Desligue `[ouvido] interromper_com_voz` (veja Ajustes):
  com caixa, o microfone ouve a própria Morrigan e ela pode parar sozinha.

**Com ventilador ou música ligados:** ela percebe que você terminou de falar mesmo com barulho, e o
barulho sozinho não é tratado como fala. Para ela te chamar, diga "Morrigan" com uma pausa depois
("Morrigan, abre o Chrome"): assim a TV falando "Morgana" ou "Morgan" não a acorda.
**Só a sua voz (opcional):** diga **"Morrigan, aprende a minha voz"**. Ela fala 3 frases; repita cada
uma depois do bipe, com a voz de sempre, num lugar quieto. Daí em diante ela só atende quem ela conhece:
a TV, um vídeo ou uma visita falando "Morrigan" não a acordam. "Sim", "não" e "para" curtinhos passam sem
conferir.
- **"Morrigan, aprende a voz da Ana"** (ou "aprende outra voz"): guarda mais uma pessoa da casa. Se
  alguém que ela não conhece disser "aprende a minha voz", ela pergunta o nome: a voz de quem já está
  guardado nunca é trocada pela de outra pessoa. "Para" ou "deixa pra lá" no meio desiste.
- **"Morrigan, você reconhece a minha voz?"**: diz se reconheceu e a nota (de 0 a 1).
- **"Morrigan, esquece as vozes"** (ou "esquece a voz da Ana"): volta a ouvir todo mundo. Esses
  comandos valem para qualquer voz, para ninguém ficar sem ser atendido.
- Se ela te ignorar (outro microfone, gripe), aprenda de novo ou abaixe o "Rigor com a voz" no painel.
  Se ela recusar o nome duas vezes seguidas, avisa como aprender a voz.
- Não é senha: serve para a TV não mandar nela. Se o arquivo do modelo faltar, ela atende todo mundo.

**Olhar a tela:** "Morrigan, o que diz esse erro?" Ela tira um print do monitor onde está a janela em foco
e um modelo de visão do seu PC explica em até 3 frases. Leva uns 15 segundos (ela tira o cérebro da placa
de vídeo, olha e devolve). O print fica só na memória: não é gravado nem sai do PC.
- Na primeira vez ela pergunta se pode baixar o modelo (3,3 GB) e avisa quando terminar.
- No modo jogo, ou com outro programa ocupando a placa de vídeo, ela não olha (ia demorar minutos).
- Ela só olha quando você pede com a frase; nem o cérebro nem uma rotina olham sozinhos.

**Bipes:** subindo = estou ouvindo; descendo = entendi, estou pensando; três bipes = timer ou lembrete.
Lembretes também aparecem como notificação no canto da tela.
Depois de uma conversa (pergunta livre), ela escuta mais 5 s sem precisar chamar de novo.
Depois de abrir um programa, Spotify, volume, clima, cotação, pesquisa ou próxima música também:
aí ela só atende o que entender ("fecha ele", "mais um pouco", "e amanhã?"), sem baixar o som; conversa
da sala é ignorada, e para pausar, desligar, fechar ou dizer tchau é preciso dizer o nome. São no máximo
3 continuações seguidas sem o nome.
Para desligar: `[escuta] continuar_depois_de_comando = false`. No modo jogo isso não acontece.

**Cor do ícone:** azul-acinzentado = esperando · verde = ouvindo · amarelo = pensando · roxo = falando · cinza escuro = modo jogo.

**Menu do ícone** (botão direito no **M**): próximos lembretes, configuração, guia, registro,
iniciar com o Windows, reiniciar e sair.

**Para sair:** diga **"tchau Morrigan"** ou use "Sair" no menu do ícone.

## O que ela entende

| Pedido | Exemplos |
|---|---|
| Abrir programa ou site | "abre o Chrome", "abre o bloco de notas", "abre o YouTube", "liga o Spotify" (programa instalado com ela aberta também é achado; se não existir, ela oferece pesquisar) |
| Fechar programa | "fecha o Chrome" (igual a clicar no X; o programa pergunta se quer salvar) |
| Abrir pasta | "abre a pasta de downloads", "abre meus documentos" |
| Volume | "aumenta o volume", "abaixa o volume em 20", "volume em 30", "abaixa o som", "volume no máximo", "tira o som", "volta o som" |
| Música/vídeo | "pausa a música", "continua", "próxima música", "passa a música", "música anterior" |
| O que está tocando | "que música é essa?", "o que está tocando?" (Spotify, YouTube no navegador e outros players) |
| Spotify | "toca Linkin Park no Spotify" ou só "toca Linkin Park" (abre a busca; o play é com você), "bota uma música" (ela pergunta o quê) |
| Memória | "lembra que eu prefiro café sem açúcar", "meu nome é Ana", "lembra que esta semana estou de férias" (vale até domingo), "de onde você tirou isso?", "como você sabe que eu moro em Toledo?", "o que você sabe sobre mim?", "o que você sabe sobre meu projeto / minhas preferências / meu gato?", "corrige: eu prefiro chá" (ela confirma o que troca), "esquece que eu tomo café", "esquece isso" (a última lembrança e a conversa recente), "esquece tudo sobre mim" (pede confirmação), "não guarda nada por hoje", "pode voltar a sugerir" |
| Timer | "timer de 5 minutos", "timer do arroz de 10 minutos", "marca uma hora e meia", "quanto falta?", "cancela o timer" |
| Soneca | logo depois de um aviso: "soneca" (5 min), "mais 10 minutos", "adia por 15 minutos" |
| Datas | "quantos dias faltam para o Natal?", "quantos dias faltam pro dia 15 de março?", "que dia da semana cai 25 de dezembro?" |
| Não me perturbe | "não me perturbe" (1 hora), "fica quieta por 30 minutos", "pode voltar". Enquanto isso ela não atende pelo nome (o atalho funciona) e lembretes só aparecem na tela |
| Lembrete | "me lembra daqui a 10 minutos de tirar o bolo", "me avisa em meia hora pra ligar pro João" |
| Lembrete com hora | "me lembra amanhã às 9 de pagar a conta", "me lembra às 3 da tarde de buscar o carro", "me lembra na sexta às 18 de comprar pão" |
| Lembrete repetido | "todo dia às 22h me lembra de tomar o remédio", "toda segunda às 8 me lembra da reunião" |
| Alarme | "me acorda amanhã às 7", "coloca um alarme para as 6 e 15 da manhã", "põe um alarme para daqui a 20 minutos" (vira timer) |
| Ver e cancelar | "quais são meus lembretes?", "cancela o lembrete de pagar a conta", "cancela todos os lembretes" |
| Ditado | "digita: Olá, tudo bem?" (escreve na janela que estiver em foco) |
| Print | "tira um print", "printa a tela" (salva em Imagens\Screenshots) |
| Olhar a tela | "o que tem na minha tela?", "o que diz esse erro?", "explica esse erro", "lê o que está na tela", "que jogo é esse?", "o que você está vendo?" (veja abaixo) |
| Clima | "como está o tempo?", "vai chover amanhã?", "tá frio lá fora?", "preciso levar guarda-chuva?" (configure a cidade antes) |
| Resumo do dia | "bom dia, Morrigan", "boa noite", "o que tenho pra hoje?" (hora, data, clima e lembretes de hoje) |
| Hora e data | "que horas são?", "tem horas?", "que dia é hoje?", "em que mês estamos?" |
| Pesquisa | "pesquisa receita de bolo", "joga no Google horário do jogo", "toca lofi no YouTube", "pesquisa no YouTube" (ela pergunta o quê) |
| Janelas | "muda para o Chrome" (abre se não estiver aberto), "maximiza", "minimiza essa janela", "fecha essa janela", "troca de janela", "minimiza tudo" |
| Texto selecionado | selecione com o mouse e diga "lê isso" (ou "lê o que eu selecionei"), "traduz isso" (ou "traduz para o inglês"; a tradução fica na área de transferência) ou "resume isso". Se a área de transferência tinha uma imagem, ela se perde |
| Conversões | "converte 10 milhas em quilômetros", "quantos centímetros tem 5 polegadas", "30 graus celsius em fahrenheit", "converte 100 dólares em reais" |
| Pomodoro | "começa um pomodoro" (4 x 25 min com pausas de 5 e pausa longa de 15), "pomodoro de 50 minutos", "cancela o pomodoro" |
| Contas | "quanto é 17 vezes 23?", "quanto é 15% de 230?", "raiz de 144", "2 elevado a 10" (conta exata, sem o cérebro) |
| Cotações | "quanto está o dólar?", "cotação do euro", "preço do bitcoin", "cotação" (dólar e euro) |
| Notícias | "quais as notícias de hoje?" (3 manchetes do g1) |
| Energia | "bloqueia o computador", "desliga o PC" (pede confirmação e espera 1 minuto), "cancelar desligamento" |
| Teclas | "aperta enter", "copia", "cola", "recorta", "desfaz", "salva", "seleciona tudo", "nova aba", "fecha essa aba", "atualiza a página", "tela cheia" |
| Rotinas e comandos seus | "modo trabalho", "abre meu projeto"... (você cria no `config.local.toml`, veja abaixo) |
| Modo jogo | liga sozinho quando você joga (ou "Morrigan, modo jogo"); "sai do modo jogo" desliga |
| Computador | "como está meu computador?", "por que o PC está lento?", "o que está consumindo minha memória?", "o que está usando o processador?", "meu PC está pronto para jogar?", "qual modelo você está usando?", "quanto espaço livre tem no disco?" |
| Sobre ela | "repete" (fala de novo a última resposta), "fala mais devagar/rápido/baixo/alto" (fica salvo), "faz um diagnóstico", "reinicia", "qual a sua versão?" |
| Continuar o que ela acabou de fazer (até 2 min) | "fecha ele", "abre ele de novo", "faz de novo", "agora faz o contrário", "mais um pouco", "e amanhã?" (depois do clima), "e o euro?" (depois da cotação), "quanto custa isso?" (depois de uma pesquisa); com o Spotify aberto, "coloca Legião Urbana" (ela pergunta a música e busca as duas coisas) |
| Conversa | qualquer outra pergunta vai para o modelo local |

Sobre o computador, ela só fala números que leu no Windows (os mesmos do Gerenciador de Tarefas), e
nada vai para a internet. "Por que está lento?" confere: memória acima de 90%, processador acima de 85%
por uns 10 segundos, disco do Windows com menos de 10 GB livres e memória da placa de vídeo cheia;
para cada um, diz o programa que mais pesa (pode ser o próprio cérebro dela). Temperatura ela não sabe:
o Windows não informa isso sem o programa do fabricante.

Quando é o modelo (e não um pedido direto seu) que decide fechar um programa ou janela, digitar
ou apertar teclas, ela pergunta antes ("Quer mesmo que eu feche o Chrome?"). Desligar e reiniciar
o PC sempre pedem confirmação; responda "sim" — silêncio ou qualquer outra coisa cancela.
Pelo "faz de novo" ou "o contrário", o que é sensível (desligar, bloquear, fechar janela, digitar,
teclas, memória) sempre pergunta antes. Se "ele" puder ser dois programas, ela pergunta qual
("Fecho o Spotify ou o Chrome?"); se não houver nada recente, ela diz isso em vez de adivinhar.

O jeito dela de falar muda no painel, em **Personalidade** (vale na hora): sóbria (frases fixas),
discreta (padrão: curta, às vezes uma ironia leve), afiada (mais comentários) ou o seu jeito em
quatro barras, com instruções suas. Veja [O painel](#o-painel).

Em qualquer jeito, ela percebe a situação: em assunto sério (morte, doença, ansiedade, briga, demissão)
fica sem ironia nem piada, curta e gentil; se você falar em tirar a própria vida, ela sugere ligar
**188** (CVV, de graça, 24 horas). Depois de algo que deu errado ela fica prática; no modo jogo, breve.

Quando você conta algo seu numa conversa ("estou fazendo um jogo em Godot"), ela pode perguntar no
fim: "Quer que eu guarde que está fazendo um jogo em Godot?". Só guarda com "sim". "Não" e ela não
pergunta de novo; ficar em silêncio não muda nada. No máximo uma vez por conversa e três por dia,
e nunca senha, documento, dinheiro ou saúde.

Quando você fala de um projeto pelo nome ("meu projeto Kingdom of Ashes"), ela junta tudo o que sabe
dele: depois, ao citar o nome (ou "meu jogo"), todas as lembranças do projeto entram na conversa. Se
algo novo contradiz o que ela sabe ("me mudei pra Curitiba" e ela lembra que você mora em Toledo), ela
pergunta: "Antes você disse que mora em Toledo. Troco por: se mudou pra Curitiba, ou guardo as duas?".
Responda "troca", "as duas" ou "não". "De onde você tirou isso?" diz quando e como você contou.

Ela também acha lembranças pelo **sentido**, não só pelas palavras: se você contou "tenho um gato
chamado Thor" e pergunta "o que eu dou de comer pro meu bichinho?", ela lembra do Thor. Para isso
precisa de um modelo extra no Ollama (cerca de 640 MB), que o instalador baixa junto com o cérebro.
Se o download dele falhar, tudo funciona igual, só pelas palavras; para baixar depois, rode o
instalador de novo ou `ollama pull qwen3-embedding:0.6b` num terminal.

Timers e lembretes ficam salvos em `lembretes.json` e sobrevivem se a Morrigan ou o PC
forem desligados. Se um lembrete vencer com ela fechada, ela avisa assim que abrir
(até 7 dias de atraso). Os repetidos não avisam atrasado: só passam para a próxima vez.
"Às 5" depois do meio-dia vira 17h; para dizer a hora exata use "da manhã", "da tarde" ou "da noite".

## Modo jogo

O cérebro grande ocupa ~5,6 GB da placa de vídeo. Com um jogo aberto, os dois disputam a
memória e **ficam mais lentos** (medido com o Minecraft: o cérebro escreveu na metade da velocidade).

Por isso, quando você joga, a Morrigan **tira o cérebro grande da placa** (o ícone fica cinza
escuro) e, se você conversar com ela, usa o **cérebro leve** (`qwen3:1.7b`, 1,4 GB): responde em
menos de 1 segundo, mas erra mais fatos. Os comandos (volume, música, timer, abrir...) não mudam.

Quando a placa enche **sem jogo** (navegador, papel de parede animado, Steam abertos), ela usa o
**cérebro médio** (`qwen3:4b`, 2,5 GB): continua fazendo ações pelo cérebro e responde em 1 a 2 segundos.
Se um jogo abrir, troca para o leve na hora; quando o jogo fecha e a placa segue cheia, volta ao médio.
Se nem o médio couber (por exemplo, um jogo em janela que não está na lista `[jogo] processos`),
ela desce para o leve. Ponha seus jogos na lista para ela perceber o jogo na hora.
O instalador baixa o médio junto com o grande (opção "8 GB ou mais"). Sem o médio, ela usa o leve.
"Morrigan, faz um diagnóstico" diz qual cérebro ela está usando e por quê.

Liga sozinho quando há jogo em tela cheia, quando a placa de vídeo enche, ou quando um programa da
lista `[jogo] processos` está aberto (ex.: `processos = ["javaw"]` no `config.local.toml`).
Desliga sozinho quando o cérebro grande cabe de novo na placa (conferido duas vezes seguidas).
"Sai do modo jogo" desliga na hora e pausa o modo automático por 30 minutos.
No modo jogo, falar por cima **não** a interrompe (você pode estar conversando com amigos):
só o Ctrl+Alt+M a cala.

## O corvo

Um corvo pousa em cima da barra de tarefas e acompanha a Morrigan:

| Ela está... | O corvo |
|---|---|
| esperando | fica pousado, respira, pisca, vira a cabeça; de vez em quando troca de lugar |
| ouvindo | ergue a cabeça, atento |
| pensando | dá uma volta curta no ar e pousa de novo |
| falando | mexe o bico |
| fazendo algo demorado | voa para outro lugar |
| no modo jogo | vai para o canto de baixo à direita e fica quieto |

- **Clique nele**: abre o painel (abaixo).
- **Arraste**: ele fica onde você soltar, quieto, até você mandar voar. Ao abrir, ele volta para lá.
- **Botão direito**: "Ouvir" (como o Ctrl+Alt+M; enquanto ela fala, a cala), "Esconder o corvo",
  "Ficar quieto aqui" e "Voar".
- **Pela voz**: "esconde o corvo" / "mostra o corvo". No ícone perto do relógio: "Mostrar o corvo".
- Pousado, ele **vira para o lado do mouse** quando o mouse chega perto. Para desligar:
  `[corvo] olhar_cursor = false` ou painel > Configurações > "Olhar para o mouse".
- O corvo nunca rouba o foco da janela em que você está e o clique passa pelo espaço vazio em volta dele.

Ajustes em `[corvo]`: `tamanho` (1 pequeno, 2 médio, 3 grande), `velocidade` (`devagar`, `normal`,
`rapido`), `frequencia` (quanto troca de lugar: `calmo`, `normal`, `agitado`), `no_jogo`
(`canto` ou `esconder`) e `tela`, para quem tem mais de um monitor: `todas` (passeia por todos, o padrão),
`principal` ou `ativa` (fica no monitor da janela em que você está e voa junto quando você muda de monitor). Esconder ou mostrar pela voz, menu ou ícone fica gravado.
Também dá para mudar tudo isso no painel, em Configurações, sem reiniciar.

## O painel

Uma janela da Morrigan onde você vê o que ela está fazendo e ajusta as coisas sem abrir o
`config.toml`. Para abrir: **clique no corvo**, **"Abrir o painel"** no menu do ícone perto do
relógio (ou um clique no ícone), ou diga **"Morrigan, abre o painel"** (ou "abre suas configurações"). Se já estiver aberto, ele só
vem para a frente. Fechar a janela fecha o painel; a Morrigan continua.

| Seção | O que tem |
|---|---|
| Visão geral | o vitral com o corvo e o estado dela ao vivo; cérebro, Ollama, voz, modo jogo, microfone, saída, corvo, desde quando está acordada; próximos lembretes; o que ela fez há pouco; quanto ela gasta do PC |
| Memórias | o que ela sabe de você: procurar, filtrar por assunto ou por projeto/pessoa, editar, esquecer uma ou todas (pede confirmação). Embaixo de cada uma: de onde veio ("pela voz", "por sugestão", "pelo painel", "por correção"; parando o mouse em cima aparece a frase que você disse), até quando vale (as temporárias) e os projetos e pessoas citados |
| Conversas | o histórico dos últimos 30 dias, por dia: procurar, ver só comandos ou só conversas, escolher uma ação ("Abri um programa", "Mudei o volume"...), "Mais antigos", apagar tudo (pede confirmação) e a chave "Gravar conversas" |
| Personalidade | sóbria, discreta ou afiada, ou o seu jeito em quatro barras (sarcasmo, formalidade, humor, objetividade) e instruções suas; "Ouvir um exemplo"; vale na hora |
| Voz e áudio | motor, voz, velocidade, volume da voz e "Ouvir a voz" antes de trocar; microfone, sensibilidade, pausa que encerra a fala, interromper com a voz, baixar o som ao ouvir; **quem ela atende**: as vozes aprendidas (Esquecer pede um segundo clique), "Aprender uma voz" (ela pergunta o nome; diga o seu para aprender a sua de novo), ligar e desligar, o rigor e a nota das últimas falas, para calibrar falando |
| Habilidades | as 10 habilidades com uma chave para ligar ou desligar cada uma, e as opções delas: cidade do clima (Informações), pausar sugestões de lembrança (Memória), modo jogo automático, cérebro leve e lista de jogos (Morrigan) |
| Lembretes e rotinas | cancelar lembretes, alarmes e timers; criar um lembrete ("amanhã às 9", "daqui a 20 minutos", "todo dia às 15"); rodar, criar, editar e apagar rotinas (veja [Rotinas](#rotinas-e-comandos-seus)) |
| Computador | processador, memória, placa de vídeo e discos; o que está pesando e quem mais usa; onde está o cérebro dela. Atualiza a cada 2 segundos só com essa página aberta |
| Configurações | como chamar, atalho, cérebro, abrir com o Windows e as opções do corvo |
| Diagnóstico | como estão Ollama, microfone, saída, corvo e a própria Morrigan; erros recentes; quantas vezes ela não entendeu hoje; últimos comandos; "Copiar relatório" para mandar a quem te ajuda |

- O que muda na hora vale na hora. Como chamar, atalho, cérebro, voz e microfone só valem depois
  de reiniciar: o painel mostra **"Reiniciar a Morrigan para aplicar"** com o botão, e volta aberto
  em Configurações.
- O painel grava pela própria Morrigan, nos mesmos arquivos e do mesmo jeito que a voz: não tem
  perigo de mexer no painel e falar com ela ao mesmo tempo. Tudo vai para o `config.local.toml`;
  o `config.toml` fica como está.
- **Histórico de conversas:** tudo o que vocês falam (comandos e conversas) fica 30 dias no
  `historico.jsonl`, só no seu PC; o que passa de 30 dias some sozinho. "Esquece o que eu acabei de
  falar" tira a última troca (se for dos últimos 30 minutos). Desligar "Gravar conversas" para de
  gravar, mas não apaga o que já está lá: para isso, "Apagar histórico". O histórico não vai para o
  cérebro; ele só lembra a conversa recente, como sempre.
- **Personalidade por barras:** sarcasmo e humor mudam o quanto ela comenta nas frases curtas
  ("Abrindo o Chrome."); objetividade no máximo deixa só a frase curta. Formalidade e as suas
  instruções valem nas conversas com o cérebro. Mexer numa barra vira "personalizada"; clicar em
  sóbria, discreta ou afiada volta ao jeito pronto.
- **Habilidade desligada** só deixa de atender pedidos de voz (ela diz "Essa habilidade está
  desligada no painel."). O que já está marcado continua: lembretes tocam, memórias valem. A
  própria Morrigan não desliga, e "esquece o que eu acabei de falar", fechar e cancelar um
  desligamento sempre funcionam.
- **Volume da voz** (25% a 200%) muda só a voz dela, não o volume do Windows. É o mesmo que
  "fala mais alto/baixo".
- O Diagnóstico mostra só nomes de ações e tipos de erro, nunca o que você falou.
- O painel usa o **WebView2** da Microsoft, que já vem no Windows 11. O instalador confere e, se
  faltar, instala sozinho. Se mesmo assim o painel não abrir, a Morrigan avisa ("O painel não
  abriu") e segue normal. Para resolver: baixe o WebView2 no site da Microsoft
  (https://go.microsoft.com/fwlink/p/?LinkId=2124703), abra o arquivo e tente o painel de novo.
- Fechado, o painel não gasta nada: ele é um programa à parte que só existe com a janela aberta.

## Rotinas e comandos seus

O jeito mais fácil é pelo painel, em **Lembretes e rotinas > Nova rotina**: dê um nome e escreva os
passos, um por linha. Embaixo de cada passo ela já diz se entende ("Não entendo esse passo", "Pede
confirmação por voz antes de começar a rotina"); um passo que ela não entende não deixa salvar. Vale
na hora, sem reiniciar. "Editar" e "Apagar" (clique duas vezes) ficam ao lado de cada rotina; apagar
uma das prontas só a esconde de você.
O nome não pode ser um comando que ela já entende ("bom dia", "para", "volume em 30"), porque a rotina
passaria na frente dele, nem parecido com outra rotina pela voz ("meu modo trabalho" e "modo trabalho").

Também dá para escrever à mão no `config.local.toml` (crie se não existir, na pasta da Morrigan):

```toml
[rotinas]
"modo trabalho" = ["abre o VS Code", "abre o Chrome", "volume em 30"]
"modo stream" = ["fecha o Chrome", "abre o OBS", "volume em 60"]

[comandos]
"abre meu projeto" = "C:\\Projetos\\MeuJogo"
"abre o email" = "https://mail.google.com"
```

Diga "Morrigan, modo trabalho" (ou "ativa o modo trabalho", "roda a rotina modo trabalho").
Já vêm duas prontas: **"prepara meu ambiente de trabalho"** (abre o Google, volume em 30 e diz seus
lembretes) e **"prepara o PC para jogar"** (modo jogo e a checagem do PC). Para mudar uma delas, copie a
linha do `config.toml` para o `config.local.toml` com o mesmo nome e troque os passos.

Como a rotina funciona:
- Cada passo é um pedido normal, entendido pelas regras (o cérebro nunca inventa passo), ou um dos
  seus `[comandos]`.
- Ela roda em segundo plano: diga **"Morrigan, para"** e ela interrompe antes do próximo passo.
  Outros pedidos no meio da rotina recebem "Estou no meio da rotina..." (cancelar o desligamento
  e "tchau, Morrigan" valem sempre).
- O que já está feito é pulado: programa já aberto, volume já no valor.
- No fim ela diz o resultado: "Rotina modo trabalho pronta." ou "Fiz 2 de 3. Não achei OBS.".
- Desligar, reiniciar o PC ou cancelar todos os lembretes numa rotina: ela pergunta uma vez, antes de
  começar, e no fim lembra que dá para cancelar. Encerrar ou reiniciar a Morrigan e mexer na memória
  não rodam em rotina.
- Pelo painel, a rotina que pede confirmação só roda por voz.
Depois de editar o arquivo à mão, use "Reiniciar" no menu do ícone (pelo painel não precisa).

## Ajustes (`config.toml`, ou "Abrir configuração" no menu do ícone)

O `config.toml` traz os padrões. O que é só seu (cidade, rotinas, comandos, velocidade da voz)
fica no `config.local.toml`, que vale por cima dele e não vai para o GitHub nem para o pacote
dos amigos. Os ajustes falados ("fala mais devagar") e os do painel são gravados lá automaticamente.
Quase tudo abaixo também muda pelo painel, sem abrir arquivo.

- `[clima] cidade`: sua cidade, ex.: `cidade = "Curitiba"`.
- `[escuta] modo`: `ambos`, `palavra` ou `atalho`.
- `[escuta] atalho`: a combinação de teclas.
- `[escuta] abaixar_ao_ouvir`: com o PC alto (acima de 25%), ela baixa o volume enquanto escuta seu pedido e devolve depois.
- `[voz] motor`: `piper` (masculina, a mais rápida), `kokoro` (mais natural; `kokoro_voz = "pf_dora"` feminina,
  `"pm_alex"`/`"pm_santa"` masculinas) ou `windows` (voz Maria). Para comparar, rode
  `ferramentas\amostras_voz.py` e ouça os arquivos da pasta `amostras`.
- `[ouvido] modelo`: `small` (acerta mais) ou `base` (mais rápido).
- `[ouvido] microfone`: parte do nome do microfone (ex.: `"fifine"`); vazio = o padrão do Windows.
  Se o fone for desconectado e reconectado, ela volta a ouvir sozinha em alguns segundos.
- `[ouvido] interromper_com_voz`: `true` (padrão) = falar por cima dela faz ela parar e ouvir.
  Use `false` se o som sai em caixa de som (sem fone).
- `[voz] velocidade` e `volume`: criados quando você fala "fala mais devagar", "mais baixo" etc.
- `[cerebro] modelo`: `qwen3:8b` (recomendado, ~1,2 s), `qwen3.5:9b` (~4 s) ou `qwen3.5:2b` (~0,6 s, mais fraco).
- `[cerebro] modelo_medio`: `qwen3:4b` (padrão), usado quando a placa de vídeo está cheia sem jogo.
- `[apelidos]`: o que você fala = nome do programa no Menu Iniciar.

Depois de mudar, use "Reiniciar" no menu do ícone (ou diga "Morrigan, reinicia").
Se algo der errado, diga "Morrigan, faz um diagnóstico" ou veja "Abrir registro" no menu.
O registro guarda até 1 MB e mais 3 arquivos antigos (`morrigan.log.1` a `.3`).

## Versão nova

Quando sai uma versão nova, aparece um aviso no canto da tela, o item **"Baixar a Morrigan …"** no menu do
ícone perto do relógio e uma faixa na Visão geral do painel. Clicar abre a página da versão no GitHub: baixe o
`Morrigan-Setup` e dê dois cliques (ele atualiza sem perguntar de novo, e seus dados ficam). Ela confere uma vez
por dia e avisa uma vez por versão; se você estiver jogando (jogo aberto ou tela cheia), espera o jogo acabar. Para desligar: painel > Configurações >
**Avisar de versão nova**.

## Seus dados

Ficam só no seu PC, na pasta da Morrigan, e não vão para o GitHub nem para o pacote dos amigos:
`lembretes.json` (timers e lembretes), `memoria.json` (o que ela sabe sobre você), `conversa.json` (a conversa
recente, apagada depois de 30 min sem falar), `corvo.json` (onde você deixou o corvo), `painel.json` (tamanho e
lugar da janela do painel), `historico.jsonl` (conversas dos últimos 30 dias), `voz_dono.json` (a impressão das vozes que ela atende: números, não a gravação), `versao.json` (quando conferiu a versão nova), `primeiros_passos.json` (se o guia da primeira vez já foi feito), `morrigan.log` e `painel.log` (registros).
A memória entra nas conversas com o cérebro, que também roda no seu PC.

## Mandar para amigos

O mais fácil é mandar o instalador: rode `ferramentas\gerar_exe.ps1` (precisa do Inno Setup 6,
gratuito: `winget install JRSoftware.InnoSetup`). Ele gera `dist\Morrigan-Setup-<versão>.exe` e o
`dist\Morrigan.zip`, os dois sem seus dados, sem modelos e com a cidade em branco. O amigo dá dois
cliques no `.exe`; para desinstalar, Configurações > Aplicativos > Morrigan.

Só o zip: `ferramentas\empacotar.ps1` (botão direito > Executar com o PowerShell). O amigo
descompacta e segue o `LEIA-ME.txt` (dois cliques no `instalar.bat`).
