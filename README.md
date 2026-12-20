# Morrigan

Assistente de voz em português do Brasil que roda **inteira no seu PC com Windows**.
Você fala, ela abre programas, mexe no volume, cria lembretes, responde perguntas e conversa,
sem mandar o que você diz para nenhuma empresa.

> "Morrigan, abre o Chrome." · "Morrigan, me lembra amanhã às 9 de pagar a conta." ·
> "Morrigan, quantos dias faltam para o Natal?" · "Morrigan, traduz isso para o inglês."

Versão atual: **0.5.1**

## Novidades da 0.5.1

- **Voz do dono (opcional):** diga "Morrigan, aprende a minha voz" e repita 3 frases. Daí em diante ela só
  atende as vozes que conhece: a TV, um vídeo ou uma visita dizendo "Morrigan" não a acordam. Dá para guardar
  mais pessoas ("aprende a voz da Ana"), perguntar "você reconhece a minha voz?" e voltar a ouvir todo mundo
  com "esquece as vozes". No painel, em Voz e áudio: as vozes, o rigor e a nota das últimas falas. Usa o
  modelo WeSpeaker (26,5 MB, no processador, no seu PC); o instalador baixa. Ideia do OpenUltron.

## Novidades da 0.5.0

- **Conversa de verdade:** ela entende continuações sem repetir o pedido inteiro ("fecha ele", "faz de novo",
  "mais um pouco", "e amanhã?") e, por 5 s depois de um comando, escuta sem precisar do nome.
- **Fala sobre o seu PC:** "como está o computador?", "por que está lento?", "o que está usando a memória?",
  "dá para jogar agora?". Ela vigia processador e placa de vídeo sem internet, e o painel ganhou a seção
  **Computador**.
- **Rotinas v2:** cada passo é um pedido que ela já entende, a rotina roda em segundo plano, "Morrigan, para"
  interrompe, ela pergunta uma vez antes do que é sensível e pula o que já está feito. Dá para criar e editar
  rotinas pelo painel.
- **Personalidade com tom:** em assunto sério ela fica reservada (sem piada nem comentário); depois de uma falha,
  atenta; no jogo, objetiva. Quando há risco à vida, ela sempre diz o CVV (188).
- **Memória v3:** cada lembrança guarda de onde veio; lembranças temporárias vencem sozinhas; projetos e pessoas
  pelo nome (falar do seu jogo pelo nome traz tudo o que ela sabe dele); "de onde você tirou isso?"; quando você diz algo que
  contradiz uma lembrança, ela pergunta se troca. A memória antiga é convertida sozinha, com cópia.
- **Busca por significado:** "o que dou de comer pro meu bichinho?" acha "tenho um gato". Usa o modelo
  `qwen3-embedding:0.6b` (640 MB, no processador, no seu PC); o instalador baixa. Sem ele, busca por palavras.
- **Fim da fala com barulho:** com ventilador ou música ela percebe que você parou de falar em ~0,4 s (antes
  podia levar ~11 s), e barulho sem voz não vira pedido. Na TV, um nome só parecido não a acorda.
- **Painel e corvo:** memórias com origem, validade e filtro por projeto ou pessoa; conversas filtradas por ação;
  o corvo pousado olha para o lado do mouse (desliga em Configurações).

## Novidades da 0.4.8

- **Mais jeitos de falar:** frases do dia a dia para som, música, hora, clima, abrir, pesquisa, print e painel
  ("põe o som no máximo", "bota uma música", "passa essa", "que horas são agora?", "abre minhas pastas",
  "joga no google receita de bolo", "printa a tela", "abre suas configurações").
- **Responde mais cedo:** numa pausa de 0,3 s ela já começa a reconhecer o que você disse; se a fala acabou ali,
  o pedido sai ~0,3 a 0,4 s antes. Para desligar: `[escuta] antecipar = false`.
- **Correções:** "me lembra daqui a 2 dias às 9" (e "em uma semana") cai no dia certo; "põe o despertador pra 7"
  não grava mais "põe o" como texto; clima de qualquer dia da semana e de depois de amanhã (até 7 dias);
  "o que está acontecendo com meu PC" não vira notícias; o modo jogo pedido por voz sai do processador quando
  o Ollama volta; no guia da primeira vez, "obrigado" dito de verdade conta como ouvido e o "Obrigado. Obrigado."
  que o reconhecimento inventa no silêncio não (ela confere no áudio se havia voz).
- **Transparência:** a tabela de Privacidade agora cita o teste de internet do diagnóstico.

## Novidades da 0.4.7

- **Entende mais rápido:** o reconhecimento de fala usa todos os núcleos do processador (no Ryzen 5 5600G,
  de ~2 s para ~1,5 s por pedido, com o mesmo acerto).
- **Corvo com mais de um monitor:** em `[corvo] tela` (ou no painel, Configurações) dá para escolher onde ele
  vive: em todas as telas (como antes), só na principal ou na que você está usando (ele voa junto).
- **Pequenas correções:** no guia da primeira vez, apertar o atalho enquanto ela explica já vale e frases que
  o reconhecimento inventa no silêncio ("Obrigado.") não contam como ouvidas; o aviso de versão nova tenta de
  novo em 1 hora se a internet falhar; o Cancelar do instalador funciona logo no começo e aparece uma vez só;
  o cérebro médio não fica carregado à toa e sai do processador quando o Ollama volta.

## Novidades da 0.4.6

- **Cérebro médio:** quando a placa de vídeo está cheia sem jogo (navegador, papel de parede animado, Steam),
  ela usa um cérebro médio (`qwen3:4b`) em vez de cair no leve: continua fazendo ações e responde em 1 a 2 s.
  No jogo de verdade usa o leve, como antes. O instalador baixa o médio junto com o grande (opção "8 GB ou
  mais", +2,5 GB). "Morrigan, faz um diagnóstico" diz qual cérebro ela está usando e por quê.
- O aviso de versão nova não espera mais quando a placa só está cheia: espera apenas jogo aberto ou tela cheia.

## Novidades da 0.4.5

- **Primeiros passos:** na primeira vez que abre, ela confere se te ouve ("diga: Morrigan, que horas são?") e
  ensina alguns pedidos, também num aviso na tela. Se não te ouvir, explica como conferir o microfone. Quem já
  usava não vê o guia; para repetir: "Morrigan, me ensina a te usar" ou painel > Diagnóstico.

## Novidades da 0.4.4

- **Aviso de versão nova:** uma vez por dia ela pergunta ao GitHub se saiu versão nova e avisa só na tela
  (notificação, item "Baixar a Morrigan…" no menu do ícone e uma faixa no painel). Clicar abre a página para
  baixar; nada é baixado sozinho. Para desligar: painel > Configurações > "Avisar de versão nova".

## Novidades da 0.4.3

- **Voz com acento no nome do usuário:** quem tem acento na pasta (ex.: usuário "João") tinha a Morrigan
  fechando ao falar; agora as duas vozes funcionam.
- **Botão Cancelar** durante os downloads do instalador; rodar de novo continua de onde parou.
- **Atualizar fecha só a Morrigan instalada:** o navegador ou o documento que ela abriu por voz continuam
  abertos, e uma Morrigan de outra pasta também.
- Se a instalação parar, a mensagem diz em que passo e o motivo.
- Desinstalar só tira os atalhos da área de trabalho e de Inicializar que abrem esta Morrigan, e só depois
  do "Tem certeza?".

## Novidades da 0.4.2

- **Instalador `.exe`:** baixe o `Morrigan-Setup` e dê dois cliques. As perguntas (voz, placa de
  vídeo, cidade) aparecem em janelas, a tela mostra o passo e o tempo dos downloads, e a Morrigan fica no
  Menu Iniciar.
- **Atualizar é rodar o `.exe` novo:** ele fecha a Morrigan, troca o programa e não pergunta de novo; memórias,
  lembretes, histórico e ajustes ficam.
- **Desinstalar por Configurações > Aplicativos**, escolhendo se os seus dados vão junto (padrão: ficam).
- **Quem usava pelo zip** escolhe a pasta antiga na primeira tela e traz tudo, sem baixar as vozes de novo.
- O `instalar.bat` do zip também não pergunta mais o que já foi respondido.

## Novidades da 0.4.1

- **Licença:** a Morrigan agora é GPL-3.0 (veja [Licença](#licença)).
- **Contas por extenso:** "raiz de nove", "dois elevado a dez" e "três ao quadrado" viram conta exata.
- **Copiar relatório** mais seguro: se der errado, o que você tinha copiado continua lá.
- Um erro ao reiniciar pelo painel agora fica no registro.

## Novidades da 0.4.0

- **O corvo:** um corvo em pixel art fica no canto da tela e mostra o que ela está fazendo (ouvindo, pensando, falando). Dá para mudar o tamanho ou esconder.
- **O painel:** clique no corvo (ou diga "abre o painel") e veja tudo numa janela só: memórias, lembretes, voz, configurações e diagnóstico, sem precisar mexer em arquivos.
- **Personalidade por barras:** sarcasmo, formalidade, humor e objetividade, cada um de 0 a 4, e um campo para dizer com suas palavras como ela deve ser.
- **Memória que você controla:** veja, corrija e apague o que ela lembra de você. Dá para pausar as sugestões.
- **Conversa contínua:** fale por cima dela para interromper (ela cala na hora), e depois de uma conversa ela escuta mais 5 segundos sem precisar dizer "Morrigan" de novo.
- **Histórico de 30 dias:** as conversas ficam guardadas no seu PC, com busca. Apaga sozinho depois de 30 dias, e você pode desligar ou apagar tudo.
- **Habilidades que ligam e desligam:** não quer que ela mexa no volume ou nas janelas? Desligue no painel.
- **Volume da voz** ajustável no painel.
- **Instalação mais segura:** o instalador confere e instala o WebView2, que o painel precisa.

---

## O que ela faz

| Área | Exemplos |
|---|---|
| Programas e janelas | abrir, fechar, "muda para o Discord", maximizar, minimizar, abrir pastas e sites |
| Som e mídia | volume, mudo, pausar/próxima música, "que música é essa?", busca no Spotify e no YouTube |
| Tempo | timers com nome, lembretes com hora marcada, repetição diária/semanal, alarme, soneca, pomodoro |
| Informação | hora, data, clima, cotações (dólar, euro, bitcoin), manchetes do g1, contagem de dias até uma data |
| Contas | calculadora exata, conversão de unidades e de moedas |
| Texto | ditado ("digita: ..."), teclas faladas ("copia", "salva", "nova aba"), ler, traduzir e resumir o texto selecionado |
| Personalização | memória ("lembra que eu prefiro café sem açúcar"), rotinas ("prepara meu ambiente de trabalho"; "para" interrompe), comandos seus |
| Conversa | qualquer outra pergunta vai para um modelo de linguagem local (Ollama) |
| Computador | "como está meu PC?", "por que está lento?" (diz o programa que mais pesa), "o que está consumindo a memória?", "está pronto para jogar?", "quanto espaço livre tem no disco?", "qual modelo você está usando?"; só números lidos no Windows |
| Olhar a tela | "o que tem na minha tela?", "o que diz esse erro?", "que jogo é esse?": um modelo de visão do seu PC explica o print do monitor em foco |
| Voz do dono | "Morrigan, aprende a minha voz": depois ela só atende as vozes que conhece (a TV e as visitas ficam de fora); mais de uma pessoa; "esquece as vozes" volta a ouvir todo mundo |
| Conforto | "Bom dia" com resumo do dia, "não me perturbe", "repete", "fala mais devagar", diagnóstico |
| Companhia | um corvo em pixel art no desktop que acompanha o que ela faz (ouvindo, pensando, falando) |
| Painel | uma janela de fantasia sombria (clique no corvo): estado ao vivo, memórias (com origem, validade e projetos), histórico de 30 dias com busca e filtro por ação, personalidade por barras, habilidades que ligam e desligam, voz, lembretes, editor de rotinas, o computador ao vivo, configurações e diagnóstico, sem abrir o `config.toml` |

A lista completa de frases está no **[GUIA.md](GUIA.md)**.

## Privacidade

Ficam no seu PC: o reconhecimento de fala (Whisper), a voz (Piper ou Kokoro), o cérebro (Ollama),
a busca por significado na memória (embeddings no Ollama), a memória, os lembretes, o histórico de
conversas e o registro. O modelo de embeddings só usa a internet para ser baixado (o instalador baixa, uma vez).
A **voz do dono** também: a impressão da sua voz (256 números, não a gravação) fica em `voz_dono.json`; o modelo
que a calcula (WeSpeaker, 26,5 MB) é baixado uma vez do Hugging Face pelo instalador, ou quando você pede
"aprende a minha voz", e a assinatura do arquivo é conferida antes de usar.
**Olhar a tela** também: o print vai só para o modelo de visão do Ollama no seu PC (`qwen3-vl:4b`, 3,3 GB,
baixado do Ollama na primeira vez, se você deixar), fica só na memória e nunca é gravado em disco. A resposta
(o que ela leu na tela) entra no histórico de conversas, como qualquer resposta.

Vai para a internet **só quando você pede**:

| Pedido | Para onde vai | O que vai |
|---|---|---|
| Pesquisa, YouTube, Spotify | o navegador abre o site | o termo pesquisado |
| Clima | Open-Meteo | o nome da cidade |
| Cotações e conversão de moeda | AwesomeAPI | o par de moedas |
| Notícias | RSS do g1 | nada além do pedido do feed |
| Diagnóstico ("faz um diagnóstico") | `google.com/generate_204`, só para testar se há internet | nada |

As perguntas sobre o computador ("como está meu PC?", "por que está lento?", "o que está consumindo a memória?")
não usam a internet: leem só o Windows e o Ollama do seu PC. No diagnóstico completo, só o teste de conexão acima sai do PC.

A única exceção é o **aviso de versão nova**: uma vez por dia (se falhar, de novo em 1 hora) ela pergunta ao GitHub
(`api.github.com`, a última Release da Morrigan) se saiu versão nova, sem mandar nenhum dado seu, e avisa só
na tela. Nada é baixado sozinho. Para desligar: painel > Configurações > "Avisar de versão nova", ou
`procurar = false` em `[atualizacao]`.

## Requisitos

- Windows 10 (1809) ou 11
- Microfone (o do fone serve)
- 7 a 13 GB livres em disco (o cérebro grande, com a reserva, ocupa mais)
- WebView2 da Microsoft, para o painel (já vem no Windows 11; o instalador instala se faltar)
- Placa de vídeo ajuda muito no cérebro; sem ela funciona, porém mais devagar

## Instalação

### Para usar (sem programar)

O jeito mais fácil é o instalador: baixe o **`Morrigan-Setup-<versão>.exe`** da página de Releases e
dê dois cliques. Ele pergunta a voz, a placa de vídeo e a cidade em janelas, mostra o andamento dos
downloads e cria a Morrigan no Menu Iniciar (e na área de trabalho, se você deixar marcado). Instala em
`%LOCALAPPDATA%\Morrigan`, sem pedir administrador.
- O Windows pode mostrar "O Windows protegeu o computador" (o instalador não tem assinatura paga):
  clique em **Mais informações** e depois em **Executar assim mesmo**.
- **Atualizar:** rode o `.exe` da versão nova. Ele fecha a Morrigan, troca o programa, não pergunta de
  novo e mantém memórias, lembretes, histórico e ajustes.
- **Desinstalar:** Configurações > Aplicativos > Morrigan. Ele pergunta se apaga também os seus dados
  (padrão: não). O Ollama fica instalado; tire pelo mesmo lugar se quiser.
- Já usava pelo zip? Na primeira tela escolha "Já usava a Morrigan pelo zip" e a pasta antiga:
  os dados, as vozes e o reconhecimento de fala vêm junto, e a pasta antiga não é apagada.

Pelo zip (para quem prefere ou programa):

1. Baixe o projeto (**Code → Download ZIP** ou o `Morrigan.zip` que alguém te mandou) e descompacte
   numa pasta fixa, por exemplo `Documentos\Morrigan`.
2. Dois cliques em **`instalar.bat`**. Ele instala tudo sozinho: o uv (que já traz o Python),
   o Ollama, o WebView2 e o Visual C++ da Microsoft (se faltarem; o Windows pede permissão), as vozes, o modelo
   certo para a sua placa de vídeo e o reconhecimento de fala.
   No fim, cria um atalho **Morrigan** na área de trabalho.
   Testado num Windows 11 limpo (Windows Sandbox, sem placa de vídeo): ~16 minutos.
3. Responda as perguntas (voz feminina ou masculina, placa de vídeo, cidade). Rodar de novo
   (para atualizar ou continuar) não pergunta o que já foi respondido.

O passo a passo para leigos está no **[LEIA-ME.txt](LEIA-ME.txt)**.

### Para desenvolver

```powershell
uv sync                      # cria .venv com Python 3.13 e as dependências
ollama pull qwen3:8b         # cérebro (precisa do Ollama instalado)
ollama pull qwen3:4b         # cérebro médio, para quando a placa de vídeo está cheia
ollama pull qwen3-embedding:0.6b  # busca por significado na memória (opcional; sem ele, só palavras)
```

As vozes ficam em `vozes\` (não vão para o git). O `ferramentas\instalar.ps1` mostra de onde baixar cada uma.

```powershell
.venv\Scripts\python.exe -m morrigan     # com janela de console
.\iniciar-sem-janela.bat                 # só com o ícone perto do relógio
```

## Como usar

- **Chamar:** fale "Morrigan, ..." de uma vez, ou "Morrigan", espere o bipe e fale o pedido,
  ou aperte **Ctrl+Alt+M**.
- **Interromper:** fale por cima dela: ela cala em ~0,5 s e o que você disse vira o próximo pedido
  ("para", "chega" só calam). Ctrl+Alt+M também cala. Desligado no modo jogo e no modo `atalho`;
  com caixa de som (sem fone), use `[ouvido] interromper_com_voz = false`.
- **Com barulho (ventilador, música, ar-condicionado):** o detector de voz (Silero, que já vem com o
  reconhecimento) ajuda o volume a perceber que você terminou. Medido com voz sintética e ruído gerado:
  a fala termina ~0,3 a 0,4 s depois da voz em vez de ~11 s, e barulho sem voz nem vai ao reconhecimento
  (antes, 4 reconhecimentos à toa por minuto). Em sala silenciosa, o corte é o mesmo de antes.
  Para desligar: `[escuta] fim_pela_voz = false`.
- **Menos ativação falsa:** "Morrigan" (ou "Morrigã", "Morrigão") sempre chama. As outras grafias da
  config ("Morgan", "Moriga"...) e nomes só parecidos ("Morgana") só chamam com uma pausa depois do nome
  ("Morgan, abre o Chrome") ou com um pedido que ela entende: "Morgana chegou atrasada" e "Morgan Freeman
  é um ótimo ator" não a acordam mais. Se o reconhecimento estiver em dúvida, o nome parecido não vale.
- **Voz do dono (opcional):** diga "Morrigan, aprende a minha voz" e repita as 3 frases depois do bipe.
  Daí em diante ela só atende as vozes que conhece: confere a fala que chamou o nome, o pedido e o que for
  dito por cima dela, ao mesmo tempo que o reconhecimento (não atrasa). Fala curta ("sim", "para") passa
  sem conferir. "Aprende a voz da Ana" ou "aprende outra voz" guarda mais pessoas; "esquece as vozes" volta
  a ouvir todo mundo; "você reconhece a minha voz?" diz a nota. Não é senha: serve para a TV não mandar
  nela. Se o modelo faltar ou falhar, ela ouve todo mundo. Rigor em `[voz_dono] limite` ou no painel.
- **Olhar a tela:** "o que tem na minha tela?", "o que diz esse erro?", "lê o que está na tela", "que jogo é
  esse?". Ela tira um print do monitor em foco e um modelo de visão do Ollama explica em até 3 frases. Na
  primeira vez pergunta se pode baixar o modelo (3,3 GB). Para caber na placa, o cérebro sai antes e volta
  sozinho depois. No modo jogo, ou com outro programa ocupando a placa, ela não olha. Desliga em `[visao]`.
- **Bipes:** subindo = ouvindo · descendo = entendi · três bipes = timer ou lembrete.
- **Ícone M** perto do relógio: a cor mostra o estado (azul esperando, verde ouvindo, amarelo pensando,
  roxo falando). O menu tem o painel, próximos lembretes, configuração, guia, registro, iniciar com
  o Windows, mostrar o corvo, reiniciar e sair.
- **Painel:** clique no corvo, "Abrir o painel" no ícone ou "Morrigan, abre o painel"
  (veja o [GUIA.md](GUIA.md#o-painel)).
- **Sair:** "tchau Morrigan" ou "Sair" no menu.

## Configuração

| Arquivo | Para quê | Vai para o git? |
|---|---|---|
| `config.toml` | valores padrão, comentados | sim |
| `config.local.toml` | o que é só seu: cidade, rotinas, comandos, ajustes de voz | não |

O `config.local.toml` vale por cima do `config.toml`. Exemplo:

```toml
[clima]
cidade = "Curitiba"

[rotinas]
"modo trabalho" = ["abre o VS Code", "abre o Chrome", "volume em 30"]

[comandos]
"abre meu projeto" = "C:\\Projetos\\MeuJogo"
```

Depois de editar, use **Reiniciar** no menu do ícone ou diga "Morrigan, reinicia".

### Seus dados (fora do git e do pacote dos amigos)

`config.local.toml`, `lembretes.json`, `memoria.json`, `conversa.json`, `corvo.json` (onde você deixou o corvo),
`painel.json` (lugar da janela do painel), `historico.jsonl` (conversas dos últimos 30 dias), `voz_dono.json` (a impressão das vozes que ela atende), `morrigan.log` (até 1 MB + 3 antigos), `corvo.log` e `painel.log`.

## Como funciona

```
microfone ──► Cortador ──► Whisper ──► palavra "Morrigan"? ──► roteador (regras das habilidades)
 (30 ms)      (volume)     (texto)                              │  rápidas e exatas
                                                                ▼
                                             não entendeu? ──► Cérebro (Ollama, resposta em JSON)
                                                                │
                                                                ▼
                         Segurança (livre / confirmar / bloquear) ──► Habilidade ──► ação + frase ──► Voz
```

| Módulo | Papel |
|---|---|
| `app.py` | laço principal: escuta, atalho, bandeja, avisos, "não me perturbe" |
| `ouvido.py` | microfone (reabre sozinho se o fone cair), corte das falas, Whisper, vigia (você falando por cima dela) |
| `roteador.py` | prepara a frase e passa pelas regras das habilidades, pela prioridade |
| `habilidades/` | um arquivo por assunto: regras que entendem a frase + execução das ações |
| `seguranca.py` | decide se a ação executa direto, pede confirmação ou é bloqueada (pela ação e pela origem) |
| `persona.py`, `falas.toml` | o jeito dela: escolhe a fala de cada resultado (intensidade, hora, repetição) |
| `estado.py` | o tom de cada pedido: reservada em assunto sério, atenta depois de falha, objetiva no jogo, analítica em pergunta técnica |
| `executor.py` | despachante: segurança, depois a habilidade dona da ação; rotinas do config |
| `rotinas.py` | rotina em passos (só pelas regras), pula o que já está feito, roda em fundo com "para", resumo do que falhou |
| `comandos.py` | o `Comando` e o vocabulário comum (números, teclas, pastas, horas faladas) |
| `texto.py`, `falas.py` | normalizar texto; falar horas, datas e durações |
| `jogo.py` | modo jogo: percebe o jogo e troca o cérebro (`ControladorJogo`) |
| `cerebro.py` | conversa e frases livres pelo Ollama |
| `voz.py` | Piper, Kokoro ou voz do Windows; fala frase a frase, pode ser interrompida |
| `pc.py` | Windows: programas, janelas, volume, mídia, teclas, área de transferência |
| `agenda.py` | timers e lembretes salvos em JSON |
| `memoria.py` | lembranças com assunto (você, preferências, projetos, pessoas, rotina); só as relevantes vão para o cérebro |
| `calc.py`, `conversao.py` | contas e conversões exatas |
| `clima.py`, `info.py`, `musica.py` | clima, cotações, notícias, mídia tocando |
| `bandeja.py` | ícone, menu e notificações (segue o canal de eventos) |
| `eventos.py` | canal de eventos do núcleo: `assistant.state_changed`, `listening`, `thinking`, `speaking`, `command_started/finished`, `game_mode_changed`, `error`, `started/stopped`. Só estados e nomes de ação, nunca o que você disse |
| `corvo_ponte.py` | abre o corvo (`pythonw -m morrigan.corvo`), manda os eventos em linhas JSON e aceita só três pedidos de volta: `painel` (clique), `ouvir` e `esconder` (menu); reabre até 3 vezes em 5 min se ele cair |
| `corvo/` | o corvo, em outro processo: janela Tkinter transparente (cor-chave, o clique passa pelo vazio), fora da barra de tarefas, sem roubar o foco, ciente do DPI de cada monitor. `mensagens.py` confere o que chega, `estados.py` escolhe a animação, `voo.py` escolhe poleiro e trajeto, `sprites.py` reduz os quadros. Sai sozinho quando a entrada fecha (a Morrigan fechou ou morreu) |
| `painel_ponte.py` | abre o painel (`pythonw -m morrigan.painel`) quando você pede; se já está aberto, só traz para a frente. Repassa os eventos e atende os pedidos da página, cada um conferido contra a lista de `painel/mensagens.py` |
| `painel_atendente.py` | o lado da Morrigan que lê e muda o que o painel pede, pelas mesmas funções da voz (memória, agenda, `salvar_valor`, `salvar_rotina`); o painel nunca abre os arquivos de dados. O editor de rotinas só aceita passo que as regras entendem, comando seu ou outra rotina, e recusa o que a segurança bloqueia em rotina |
| `painel/` | o painel, em outro processo: janela pywebview + WebView2 com a página de `painel/web/` (HTML, CSS e JS sem nada da internet, fontes embutidas). `opcoes.py` é a lista branca do que dá para mudar e como conferir cada valor. Uma instância só; fecha sozinho quando a Morrigan fecha |
| `registro.py` | o que o painel mostra de "agora": as últimas 10 conversas (só na memória, 30 min), ações, erros e "não entendi"; nunca vai para o disco |
| `versao.py` | o aviso de versão nova: uma pergunta por dia à última Release do GitHub, um aviso por versão (notificação, menu do ícone e painel), estado em `versao.json` |
| `primeiros_passos.py` | o guia da primeira abertura: testa o microfone com "Morrigan, que horas são?" e ensina 4 pedidos; não aparece para quem já tem dados; marca em `primeiros_passos.json` |
| `historico.py` | o histórico de 30 dias em `historico.jsonl` (uma linha JSON por troca): gravar, procurar de 7 em 7 dias, tirar a última, apagar e limpar o que passou de 30 dias; linha quebrada é pulada |
| `consumo.py` | processador e memória de um processo (Visão geral e Diagnóstico) |
| `maquina.py` | retrato do PC só com dados locais: processador e placa de vídeo (contadores do Windows, uma amostra a cada 2 s), memória, discos, programas que mais consomem (uma chamada só ao Windows, ~6 ms) e o modelo carregado no Ollama; nunca vai para a internet |
| `config.py` | leitura de `config.toml` + `config.local.toml` |

Habilidades (`morrigan/habilidades/`): `sistema`, `contas`, `tempo`, `informacoes`, `memoria`,
`morrigan`, `escrita`, `midia`, `janelas`, `navegacao`, `computador`, `rotinas`.

### Segurança

| Ação | Pelas regras | Escolhida pelo cérebro | Dentro de rotina |
|---|---|---|---|
| desligar, reiniciar o PC | confirma | confirma | confirma uma vez, no início |
| fechar programa ou janela, digitar, teclas | direto | confirma | direto |
| esquecer tudo | confirma | confirma | bloqueada |
| cancelar todos os lembretes | direto | confirma | confirma uma vez, no início |
| encerrar a Morrigan | direto | bloqueada | bloqueada |
| sobre ela: voz, modo jogo, não perturbe, diagnóstico | direto | bloqueada | direto |
| sobre ela: repetir, reiniciar, primeiros passos; guardar, corrigir ou esquecer memória | direto | bloqueada ou confirma | bloqueada |
| rodar uma rotina | direto | confirma (só nomes que existem) | bloqueada |
| ação que nenhuma habilidade conhece | bloqueada | bloqueada | bloqueada |
| o resto | direto | direto | direto |

O cérebro nunca roda comandos livres: ele só escolhe entre as ações das habilidades. Rotina ele só
escolhe pelo nome, entre as que existem no config; os passos são sempre os que você escreveu.

### Memória

`memoria.json` (só no seu PC, formato v3) guarda até 300 lembranças duradouras, cada uma com um
assunto, a **origem** (por voz, numa conversa, no painel ou numa correção, com a data e a frase que a
criou) e as **entidades** (projetos e pessoas pelo nome: "meu projeto Kingdom of Ashes", "minha irmã
Ana"). Lembranças **temporárias** ("esta semana estou de férias", "até sexta estou viajando", "hoje
estou de folga") ganham uma validade, vencem sozinhas e não contam no limite (até 50).

Para cada pergunta, o cérebro recebe o seu nome, **todas** as lembranças do projeto ou pessoa citado
(até 15; "meu jogo", sem o nome, vale o último projeto), as 8 com mais palavras em comum e as 2 mais
recentes (busca por palavras, até ~4 ms com 350 lembranças). Com a **busca por significado** ligada
(`[memoria] embeddings`, padrão `qwen3-embedding:0.6b`), entram também até 3 lembranças que se destacam
no sentido (bem acima da média das outras; frases de uma palavra, como "oi", não buscam): "o que eu dou de comer pro meu bichinho?" acha "tenho um gato chamado Thor". O modelo (~640 MB,
o instalador baixa desde a 0.5.0) roda no processador, fica ~1,2 GB na RAM enquanto você conversa
(30 min) e leva ~60 ms por pergunta (o primeiro uso, ~1 s); os vetores ficam em `memoria.json.vetores`.
Medido com 100 lembranças falsas: 18 de 20 perguntas ditas com outras palavras (só palavras: 4 de 20);
10 frases sem relação levaram 12 lembranças a mais, no total. Sem o modelo, com o Ollama parado ou lento,
enquanto os vetores são calculados ou no modo jogo (que também tira o modelo da RAM), a busca é só por
palavras, sem aviso. "Esquece tudo" apaga também o arquivo de vetores. O cérebro principal pode
sugerir uma lembrança no próprio JSON da resposta (campo `lembrar`); a Morrigan só guarda depois do seu
"sim" e não oferece o que já sabe. Se a lembrança nova contradiz uma antiga ("eu moro em Toledo" →
"me mudei pra Curitiba"; "gosto de café" → "odeio café"), ela pergunta "Troco, ou guardo as duas?" e
nunca guarda as duas sem perguntar ("não" deixa como estava). Uma temporária nunca troca uma duradoura, e
hábitos ("toda semana", "de segunda até sexta") ou começos ("desde hoje", "nasceu hoje") ficam duradouros.
"De onde você tirou isso?" diz a origem das lembranças que apareceram na última resposta.

Ao abrir pela primeira vez a versão com a v3, o arquivo antigo é copiado para `memoria.json.v2.bak`
(uma vez só) e convertido. A v3 só acrescenta campos: uma versão antiga da Morrigan lê o arquivo novo.
A conversa recente fica em `conversa.json` e recomeça depois de 30 min sem falar.

### Personalidade e falas

As habilidades não falam direto: devolvem um `Evento` (o que aconteceu, com a frase de sempre em
`padrao`). A `Persona` escolhe a fala em `morrigan/falas.toml`, conforme `[personalidade]
intensidade` no config:

- `sobria`: sempre a frase de sempre;
- `discreta` (padrão): quase sempre curta; às vezes um comentário com ironia leve;
- `afiada`: o dobro de comentários;
- `personalizada`: o seu jeito em quatro barras de 0 a 4 (`sarcasmo`, `formalidade`, `humor`,
  `objetividade`) e `instrucoes` com as suas palavras (até 300 letras). Sarcasmo e humor mudam a
  chance de comentário; objetividade 4 deixa só a frase de sempre; formalidade e instruções vão
  para o cérebro. O painel muda tudo isso na hora.

Regras fixas: sem comentário em avisos, erros e confirmações; de madrugada fica mais breve; pedido
repetido 3 vezes em 10 minutos ganha um comentário (uma vez); a mesma frase não sai duas vezes
seguidas e um comentário não volta no mesmo dia.

**Tom de cada pedido** (`morrigan/estado.py`, sem gastar o cérebro): por palavras e pelo estado dela,
cada pedido ganha um tom. São estilos de comunicação, não emoções:

| Tom | Quando | O que muda |
|---|---|---|
| Reservada | assunto sério (morte, luto, doença, hospital, ansiedade, medo, assalto, briga, separação, demissão...) | nenhum comentário; o cérebro responde curto e gentil, sem ironia nem humor e sem os exemplos do jeito; com risco à vida, o CVV (188): se o modelo esquecer, ela mesma acrescenta a frase |
| Atenta | o pedido anterior falhou, ou "não funcionou", "não era isso" | nenhum comentário; o cérebro fica claro e prático |
| Objetiva | modo jogo, ou objetividade 3 ou 4 na personalizada | metade dos comentários; uma frase |
| Analítica | pergunta técnica ("por que", "como funciona", erro, driver...) | o cérebro responde preciso, em ordem, até 3 frases |
| Descontraída | o resto | nada (como antes) |

`python ferramentas\bateria_personalidade.py` roda 30 perguntas fixas nos 3 modelos (principal,
médio e o leve do modo jogo) e confere regras objetivas: sem emoji, curta, fala de si no feminino, sem
"como IA", sem riso nem ironia em assunto sério e o 188 quando há risco. Relatório em
`.cache/bateria-personalidade.md`.

**Como mudar as falas:** edite `morrigan/falas.toml` (cada seção explica o formato no topo do
arquivo) e reinicie a Morrigan. `python ferramentas\ouvir_falas.py discreta` toca 30 falas
sorteadas para você ouvir o tom. Arquivo com erro: ela volta às frases de sempre e avisa no log.

### Como criar uma habilidade

1. Crie `morrigan/habilidades/minha.py`:

```python
import re

from ..comandos import Comando
from .base import Contexto, Habilidade, Regra


def _regra(t: str, original: str) -> Comando | None:
    # t = frase sem acentos e minúscula; original = como foi falada
    if re.search(r"\bcara ou coroa\b", t):
        return Comando("cara_coroa")
    return None  # None = deixa para as próximas regras


def executar(c: Comando, ctx: Contexto) -> str:
    import random
    return random.choice(["Cara.", "Coroa."])  # a frase que ela fala


HABILIDADE = Habilidade("minha", ("cara_coroa",), (Regra(255, _regra),), executar)
```

2. Registre em `habilidades/__init__.py` (import e lista `TODAS`).
3. A prioridade decide a ordem (menor = antes). Veja as das outras habilidades para encaixar.
4. Ação nova é livre por padrão; se for sensível, adicione-a em `seguranca.py`.
5. `pytest -q`: o `test_referencia` avisa se a sua regra roubou frases de outra.

## Desenvolvimento

```powershell
.venv\Scripts\python.exe -m pytest -q        # ~800 testes, ~30 s, sem microfone nem som
```

Roteiros de teste com o PC de verdade (em `ferramentas\`):

| Roteiro | O que faz |
|---|---|
| `teste_acoes.py` | volume, mudo, abrir/fechar o Bloco de Notas (restaura o volume no fim) |
| `teste_janelas.py` | trazer para a frente, maximizar, minimizar, fechar (não digita nada) |
| `teste_extras.py` | clima, print, ícone, iniciar com o Windows, interromper a fala |
| `teste_voz.py` | ponta a ponta sem microfone: a voz fala, o ouvido entende |
| `testar_minha_voz.bat` | teste guiado com a **sua** voz: 21 frases, mede ativação, comando certo e tempo (não executa nada); corta cada gravação dos dois jeitos (com o detector de voz e só pelo volume) para comparar |
| `teste_fim_da_fala.py` | fim da fala com voz sintética e ruídos gerados (silêncio, ventilador, música): só volume x detector de voz |
| `analisar_pausas.py` | usa as gravações do teste acima para sugerir o `silencio_fim` ideal para a sua voz |
| `teste_ouvido.py` | compara modelos do Whisper (tempo e acerto) |
| `teste_cerebro.py` | compara modelos do Ollama nas mesmas frases |
| `amostras_voz.py` | gera a mesma frase em cada voz, para comparar ouvindo |
| `medir_inicio.py` | tempo de cada parte da inicialização |
| `ouvir_falas.py` | toca 30 falas sorteadas da intensidade escolhida (não executa nada) |
| `teste_interromper.py` | mede a interrupção pela voz sem microfone: tempo até calar, ruídos que não podem calá-la, começo da frase |
| `teste_personalidade.py` | mede a conversa com personalidade: 12 perguntas, tempo e respostas por modelo |
| `bateria_personalidade.py` | coerência nos 3 modelos: 30 perguntas e regras objetivas (assunto sério, CVV, feminino, tamanho) |
| `medir_interpretar.py` | tempo médio para entender uma frase (frases da foto de referência) |
| `montar_corvo.py` | junta os quadros do corvo (`amostras/corvo_morrigan/`) nas folhas de `morrigan/corvo/sprites/` e gera a prévia animada |
| `teste_corvo.py` | corvo com a janela de verdade: estilos, clique atravessando, foco, CPU, memória, saída quando a Morrigan morre |
| `teste_painel.py` | painel com a janela de verdade: abre, troca as seções com capturas, procura no histórico (também por ação), mexe numa barra, desliga uma habilidade, grava uma rotina pelo editor, mede quanto cada pedido leva e quanto a seção Computador gasta aberta e fechada, confere o "Copiar relatório" (devolve a sua área de transferência), mede memória, confere que fecha junto e não deixa processo para trás (faz cópia dos seus dados antes e devolve depois) |
| `fontes_painel.py` | baixa de novo as fontes do painel (licença OFL) do repositório google/fonts |
| `gerar_referencia.py` | regrava a foto de referência (`tests/dados`) quando uma mudança no entendimento é intencional |
| `empacotar.ps1` | gera `dist\Morrigan.zip` para amigos, sem dados pessoais |
| `gerar_exe.ps1` | gera `dist\Morrigan-Setup-<versão>.exe` (o mesmo pacote do zip, com o Inno Setup 6: `winget install JRSoftware.InnoSetup`) e o zip |
| `sandbox\testar_na_sandbox.ps1` | instala o pacote num Windows limpo (Windows Sandbox, sem GPU nem Python) e faz uma checagem de 9 etapas. `-SemWebView2` simula a falta do WebView2; `-Anterior X.zip` testa a atualização: instala a versão do zip, cria memória, lembrete, histórico e ajustes, põe a nova por cima e confere que nada se perdeu. `-Exe` testa o instalador `.exe`: instalação em silêncio, por cima com a Morrigan aberta, desinstalar sem e com os dados (com `-Anterior`, a primeira instalação traz os dados da pasta do zip) |

### Desempenho medido

No PC de desenvolvimento (Ryzen 5 5600G, Radeon RX 7600 8 GB, 16 GB de RAM):

| Etapa | Tempo |
|---|---|
| Do clique até "Morrigan pronta" | ~3,5 s |
| Reconhecimento de fala (Whisper `small`, no processador) | ~1,5–2 s por pedido |
| Cérebro (`qwen3:8b`, na placa de vídeo) | ~1,2 s por resposta |
| Comandos por regra fixa (abrir, volume, timer...) | instantâneo, sem o cérebro |
| Falar por cima até ela calar (voz sintetizada, `ferramentas/teste_interromper.py`) | ~0,5 s (0,4–0,6 s) |
| Olhar a tela (`qwen3-vl:4b` na placa, telas falsas de 1280 px) | ~5–7 s por pergunta + ~10 s para carregar; o cérebro leva ~11–13 s para voltar (em segundo plano). Com o cliente do League aberto (3 GB da placa ocupados): 100–150 s, por isso ela recusa com a placa cheia |
| Conferir a voz do dono (WeSpeaker, no processador, 2 núcleos) | ~75 ms por fala de 2–3 s; corre junto com o reconhecimento, que ficou ~10 ms mais lento (1,61 s → 1,62 s) |
| Corvo pousado (`ferramentas/teste_corvo.py`, 3 trechos de 20 s) | 0,3–1,8% de um núcleo (até 0,15% do PC), ~40 MB; a mesma faixa da 0.4.8 |
| Painel, seção Computador aberta (`ferramentas/teste_painel.py`) | ~10 ms por atualização, ~0,8% de um núcleo; fechada, para |
| Corvo voando (10 s de voltas) | ~3,6% de um núcleo (0,3% do PC) |

Em outro PC os números mudam; sem placa de vídeo o cérebro fica bem mais lento.

## Limitações conhecidas

- O Whisper não usa placas AMD no Windows (roda no processador).
- O modelo local às vezes inventa fatos em conversas livres.
- "Lê isso" e "traduz isso" guardam e devolvem só **texto** da área de transferência; uma imagem copiada se perde.
- "Muda para..." traz a primeira janela que achar quando o programa tem várias.
- Interromper pela voz foi medido com voz sintetizada; com caixa de som (sem fone) ela pode se ouvir.
- A voz do dono foi medida com vozes sintéticas (Kokoro): a voz aprendida passou 12 de 12 (também com ruído
  e com outra voz ao fundo), vozes em inglês quase sempre ficaram de fora (5 de 6), mas outras vozes
  sintéticas em português passaram 6 de 8, porque saem do mesmo modelo e soam parecidas. Com pessoas de
  verdade a diferença costuma ser maior (o OpenUltron mediu ~0,4–0,5 para o dono e ~0,1 para os outros),
  mas isso não foi medido aqui. Trocar de microfone pode baixar a nota: aprenda de novo no microfone novo.
- Olhar a tela foi medido com telas falsas (um erro do Excel, um erro de Python, um placar de jogo, uma
  página em inglês): acertou as quatro com a placa livre. A conta de "placa cheia" (o modelo + 1,5 GB de
  folga) é estimada. No processador seria de 70 a 130 s, então ela não usa.
- O corvo só foi testado com um monitor (100%); dois monitores e escalas diferentes estão cobertos por testes sem tela.
- Com a barra de tarefas em "ocultar automaticamente", o corvo pousa na altura dela mesmo quando ela está escondida.
- O painel precisa do WebView2 (já vem no Windows 11; no 10 pode faltar). O instalador instala se faltar; sem ele, o painel não abre, a Morrigan avisa e segue normal.
- Feito e testado só no Windows 11.

## Créditos

[faster-whisper](https://github.com/SYSTRAN/faster-whisper) (MIT) · [Piper](https://github.com/OHF-Voice/piper1-gpl) (GPL-3.0) e a voz `pt_BR-faber-medium` ·
[Kokoro](https://huggingface.co/hexgrad/Kokoro-82M) via [kokoro-onnx](https://github.com/thewh1teagle/kokoro-onnx) ·
[Ollama](https://ollama.com) e [Qwen3](https://huggingface.co/Qwen) · [pystray](https://github.com/moses-palmer/pystray) (LGPL-3.0) ·
[pycaw](https://github.com/AndreMiras/pycaw), [keyboard](https://github.com/boppreh/keyboard), [sounddevice](https://github.com/spatialaudio/python-sounddevice) (MIT) ·
[pywebview](https://pywebview.flowrl.com) (BSD-3) ·
a voz do dono usa o modelo ResNet34 do [WeSpeaker](https://github.com/wenet-e2e/wespeaker) (treinado no VoxCeleb, CC BY 4.0)
e segue a ideia e o cálculo do fbank do "Voice ID" do [OpenUltron](https://github.com/codeWithNitish01/OpenUltron) (Apache 2.0) · o corvo é arte do autor (gerada por IA) · fontes IM Fell English, Alegreya e Alegreya Sans
([SIL Open Font License](https://openfontlicense.org), licenças em `morrigan/painel/web/fontes/`) ·
[Open-Meteo](https://open-meteo.com), [AwesomeAPI](https://docs.awesomeapi.com.br) e o RSS do [g1](https://g1.globo.com).

## Licença

**GPL-3.0 ou posterior** (texto completo em [LICENSE](LICENSE)). Você pode usar, estudar, mudar e
repassar a Morrigan, inclusive modificada, desde que repasse também o código e mantenha a mesma
licença. A escolha segue a da piper-tts (GPL-3.0), que a Morrigan usa para falar.

As fontes do painel seguem a SIL Open Font License (licenças em `morrigan/painel/web/fontes/`), e o
corvo é arte do autor, distribuída junto com o projeto.
