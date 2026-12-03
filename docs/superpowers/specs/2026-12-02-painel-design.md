# Morrigan 0.4.0 — Etapa E5b (o painel)

Data: 2026-12-02 · Estado: aguardando aprovação

## Intenção

Dar à Morrigan uma janela própria, de fantasia medieval sombria, onde você vê o que ela está
fazendo e ajusta o que hoje só se muda no `config.toml` ou pela voz. É a segunda parte da sua
especificação "Interface medieval e companheiro corvo" (a primeira, E5a, foi o corvo). O painel
é a "casa" da Morrigan: tem que parecer um software moderno com identidade de fantasia, nunca um
painel administrativo genérico, e não pode pesar em nada quando está fechado.

## Decidido por você

- **Tecnologia (opção A):** página HTML/CSS numa janela do Windows, com **pywebview + WebView2**
  (o WebView2 já vem no Windows 11; aqui está na versão 158). Processo separado, que só existe
  enquanto a janela está aberta.
- **Direção visual: Vitral.** Na Visão geral, uma janela gótica de vidro violeta com o corvo e o
  estado atual em destaque; o resto sóbrio, em linhas e listas, sem cartões arredondados.
  Referência: `amostras/painel_maquete/vitral.html` (maquete clicável das 9 seções, aprovada como
  direção; os textos e números dela são inventados).
- **Seções que dependem da E5c aparecem com o que existe hoje:** Conversas (as 3 trocas recentes
  e um aviso), Personalidade (sóbria / discreta / afiada; os eixos aparecem apagados como
  "próxima versão"), Habilidades (as 10, só leitura).
- **Clique no corvo abre o painel.** "Ouvir" vai para o menu do botão direito do corvo. O nome e o
  atalho continuam chamando a Morrigan.
- **Da especificação (sua):** paleta (preto profundo, roxo escuro, violeta, prata envelhecida,
  dourado discreto); ornamentos góticos sem prejudicar a leitura; nada de neon, excesso de
  transparência ou texturas pesadas; as 9 seções na navegação lateral; o painel não executa nada
  com privilégio de administrador; mensagens entre processos validadas; não expor informação
  sensível no diagnóstico; preservar a bandeja e a separação `config.toml` / `config.local.toml`;
  sem processos órfãos; uma instância só.
- **Dragon Age:** só inspiração; nenhum nome, imagem ou símbolo do jogo.

## Objetivos

1. **Processo do painel** (`pythonw -m morrigan.painel`), aberto pela Morrigan quando você pede:
   clique no corvo, item "Abrir o painel" na bandeja (o primeiro do menu) ou "Morrigan, abre o
   painel". Se já estiver aberto, só vem para a frente. Fechar a janela encerra o processo.
2. **As 9 seções** com o conteúdo da maquete:
   - **Visão geral:** vitral com o corvo e o estado ao vivo (esperando, ouvindo, pensando,
     falando, jogo); mente, Ollama, voz, modo jogo, microfone, saída, corvo, "acordada desde";
     próximos lembretes; feito há pouco (nomes amigáveis das últimas ações); consumo (processador
     e memória da Morrigan, tempo da última resposta).
   - **Memórias:** listar, buscar, filtrar por assunto (você, preferências, projetos, pessoas,
     rotina, com contagem), editar na linha, esquecer uma, esquecer todas (com confirmação),
     data de cada uma, "N de 300".
   - **Conversas:** as trocas recentes, você e ela diferenciados, com a hora e o comando que
     cada resposta usou; aviso de que o histórico completo vem depois. **Decidido por você:**
     vêm de um registro novo de **todas** as trocas (pelo cérebro ou pelas regras fixas) que fica
     **só na memória do programa**: nunca vai para o disco, some ao fechar ou reiniciar, cada
     troca vence em 30 minutos e "esquece o que eu acabei de falar" apaga dele também. *Chamada
     minha:* até 10 trocas (a maquete mostra 3; 10 cobre uma conversa curta sem guardar demais).
   - **Personalidade:** escolher sóbria / discreta / afiada, com frase de exemplo de cada e
     "Ouvir um exemplo"; vale na hora. Eixos apagados.
   - **Voz e áudio:** motor (Piper, Kokoro, Windows), voz do motor, velocidade, "Ouvir a voz";
     microfone (lista dos dispositivos), sensibilidade (automática ou valor), pausa que encerra a
     fala, interromper com a voz, baixar o som ao ouvir.
   - **Habilidades:** as 10, com o que fazem e uma frase de exemplo. Só leitura.
   - **Lembretes e rotinas:** lembretes, alarmes e timers com quando acontecem e "Cancelar";
     criar um lembrete (texto + quando, entendido pelo mesmo leitor de datas da voz); rotinas do
     config com "Rodar".
   - **Configurações:** como chamar (nome e atalho / só nome / só atalho), atalho, cérebro,
     cidade do clima, modo jogo automático, abrir com o Windows, e as opções do corvo (mostrar,
     tamanho, voo, quanto voa, no modo jogo).
   - **Diagnóstico:** estado dos serviços (Ollama, microfone, saída, corvo, Morrigan,
     reconhecimento), erros recentes, quantas vezes "não entendi" hoje, últimos comandos com
     ok/falhou, "Copiar relatório". Só nomes de ações e tipos de erro; nunca o que você falou.
3. **Ponte painel ↔ Morrigan**, no mesmo molde da ponte do corvo, mas de mão dupla: o painel
   **pede** e a Morrigan faz e grava. O painel nunca abre `memoria.json`, `lembretes.json`,
   `conversa.json` nem `config.local.toml`.
4. **Fontes embutidas** (licença OFL, arquivos de licença junto): IM Fell English (títulos),
   Alegreya Sans (texto), Alegreya (falas dela). Funciona sem internet.

## Não-objetivos

- Histórico de conversas, personalidade por eixos e configurar cada habilidade (E5c).
- Editar rotinas, comandos e apelidos pelo painel (continuam no config; o painel só roda rotinas).
- Tema claro ou segundo tema. *Chamada minha:* "tema da interface" da especificação fica sendo só
  o Vitral nesta etapa; a escolha de tema entra quando houver um segundo.
- Gráficos de consumo ao longo do tempo (só o valor atual).
- Painel em outra máquina ou no celular.

## Anti-objetivos (fracasso mesmo "funcionando")

- Pesar quando fechado: qualquer processo, thread ou memória do painel com a janela fechada.
- Atrasar a escuta, a voz ou a resposta porque o painel pediu alguma coisa.
- Gravar por cima de algo que a Morrigan acabou de gravar (memória, lembrete, config).
- Mostrar no diagnóstico ou na Visão geral o que você falou (fora da seção Conversas, que é
  justamente para isso) ou dados do `config.local.toml` que não aparecem na tela de propósito.
- Parecer painel administrativo: cartões arredondados iguais, ícones genéricos, neon.

## Arquitetura

```
Morrigan (processo principal)              Painel (pythonw -m morrigan.painel)
  canal de eventos ──► PontePainel ──stdin──► leitor ──► janela pywebview ──► página (HTML/JS)
                       ▲                                       │ js_api
  executa e grava ◄────┴── valida pedido ◄──stdout── escritor ◄┘
```

- **Transporte:** linhas JSON, como o corvo. Morrigan → painel: eventos do canal e respostas
  (`{"resposta": id, "dados": ...}`). Painel → Morrigan: pedidos `{"pedido": nome, "id": n,
  ...campos}`. Tudo validado dos dois lados (tamanho máximo da linha, nomes conhecidos, tipos e
  limites de cada campo); pedido estranho é ignorado e logado.
- **Pedidos (lista fechada):**
  - leitura: `resumo` (Visão geral), `memorias`, `conversas`, `lembretes`, `rotinas`,
    `config`, `dispositivos`, `vozes`, `diagnostico`;
  - mudança: `memoria_editar(texto_antigo, novo)`, `memoria_esquecer(texto)`,
    `memoria_esquecer_tudo`, `lembrete_criar(texto, quando)`, `lembrete_cancelar(id)`,
    `rotina_rodar(nome)`, `config_mudar(chave, valor)` (só chaves de uma lista branca, com o
    valor conferido por chave), `voz_testar`, `personalidade_exemplo`, `reiniciar`,
    `inicio_windows(ligar)`.
  - Rodar rotina passa pelo mesmo caminho de um pedido falado (executor), com as mesmas regras de
    segurança.
- **Quem grava:** a Morrigan, pelas mesmas funções que a voz usa (`Memoria`, `Agenda`,
  `salvar_valor`), sob as travas que já existem. Assim não há duas fontes gravando o mesmo
  arquivo.
- **Pedidos não seguram o núcleo:** a ponte atende numa thread própria; leitura de dados é rápida
  (memória em RAM); `voz_testar` e `personalidade_exemplo` falam pela fila normal da voz.
- **Configuração:** cada chave da lista branca diz se vale **na hora** (personalidade, cidade,
  modo jogo automático, opções do corvo, interromper com a voz, baixar o som) ou **ao reiniciar**
  (motor e voz, velocidade da voz, microfone, sensibilidade, pausa, cérebro, atalho, como
  chamar). Para as segundas, o painel mostra "Reiniciar a Morrigan para aplicar" com o botão.
  Tudo vai para o `config.local.toml` via `salvar_valor`.
- **O que o núcleo passa a guardar (em memória, sem disco):** últimas 20 ações concluídas (nome
  da ação, ok, hora), últimos 20 erros (tipo e um texto fixo por tipo, sem conteúdo do usuário),
  contador de "não entendi" do dia, tempo da última resposta, hora em que acordou. Vêm do canal
  de eventos (`command_finished`, `error`) e de um evento novo para "não entendi" (nome a
  definir no plano, entra na lista `NOMES`).
- **Consumo:** processador e memória do próprio processo da Morrigan (e do corvo, pelo PID que a
  ponte do corvo já conhece) por chamadas ao Windows (`ctypes`), sem dependência nova.
- **Ciclo de vida:** a Morrigan abre o painel sob demanda; uma trava `Local\MorriganPainel` evita
  dois; se já está aberto, a Morrigan manda `{"evento": "painel.frente"}` e ele vem para a frente.
  Se a Morrigan fecha, a entrada do painel fecha e ele termina (como o corvo). Se o painel cai,
  nada acontece com a Morrigan; o próximo pedido abre um novo.
- **Reiniciar pelo painel:** *chamada minha:* o painel volta sozinho. A Morrigan nova recebe
  `--abrir-painel` (junto de `--reiniciado`) e abre o painel na mesma seção (Configurações) depois
  que o antigo terminou pelo fim da entrada; a trava do painel espera alguns segundos como a do
  corvo, então o antigo e o novo não se atropelam.
- **"Ouvir a voz":** *chamada minha:* toca a voz **escolhida na tela**, mesmo antes de aplicar.
  Se for a mesma da atual, usa a fila normal; se for outra, a Morrigan carrega um motor
  temporário numa thread à parte, fala a frase de teste e descarta o motor. A voz dela nunca
  espera por isso; o painel mostra "preparando a voz..." enquanto carrega.
- **Corvo:** o clique esquerdo passa a pedir `{"pedido": "painel"}` (entra em `PEDIDOS` da ponte
  do corvo); o menu do botão direito ganha "Ouvir" no topo. Arrastar continua igual.
- **Página:** um `index.html` com CSS e JS próprios em `morrigan/painel/web/`, sem framework e sem
  nada da internet. A página fala com o Python pelo `js_api` do pywebview e recebe eventos por
  `evaluate_js`. A Visão geral atualiza ao vivo pelo canal; as outras seções pedem os dados ao
  abrir e depois de cada mudança.
- **Janela:** 1120×700 inicial, redimensionável (mínimo ~960×620), título "Morrigan", ícone da
  Morrigan, posição e tamanho lembrados. Sem `topmost`, sem roubar foco ao abrir por clique
  (é você quem pediu, então ela pode vir para a frente).

## Estrutura de arquivos

```
morrigan/painel/__init__.py
morrigan/painel/__main__.py      processo: argumentos, trava, log painel.log, abre a janela
morrigan/painel/mensagens.py     validação das linhas nos dois sentidos
morrigan/painel/janela.py        pywebview: janela, js_api, leitor/escritor da ponte
morrigan/painel/web/index.html   página (as 9 seções)
morrigan/painel/web/painel.css
morrigan/painel/web/painel.js
morrigan/painel/web/fontes/      .woff2 + OFL.txt
morrigan/painel_ponte.py         lado da Morrigan: abre o processo, valida e atende pedidos
```

Mudanças: `app.py` (ponte do painel, abrir/trazer, registro das últimas ações e erros),
`eventos.py` (evento de "não entendi"), `corvo_ponte.py` e `corvo/janela.py` (clique → painel,
"Ouvir" no menu), `bandeja.py` ("Abrir o painel"), habilidade `morrigan` + `falas.toml`
("abre o painel"), `pyproject.toml` (pywebview), `.gitignore` (`painel.log`, `painel.json`),
README e GUIA.

## Testes

- Registro de conversas: entra troca do cérebro e de comando fixo; vence em 30 min; "esquece o
  que eu acabei de falar" apaga; nada dele chega ao disco (nenhum arquivo novo, `conversa.json`
  inalterado por ele).

- Validação das mensagens nos dois sentidos (nomes, tipos, limites, linha grande, JSON quebrado).
- Cada pedido de leitura devolve o formato certo; cada pedido de mudança chama a mesma função que
  a voz usa e não grava arquivo pelo painel.
- `config_mudar`: chave fora da lista é recusada; valor fora do permitido é recusado; chave "na
  hora" muda já; chave "ao reiniciar" grava e avisa.
- Diagnóstico e "feito há pouco" nunca contêm texto falado (teste com uma frase marcada).
- Ponte: abre, traz para a frente sem abrir outro, painel que cai não derruba nada, fechar a
  Morrigan fecha o painel (sem órfãos).
- Corvo: clique pede "painel"; "Ouvir" no menu pede "ouvir".
- Página: um roteiro abre o painel de verdade, passa pelas 9 seções, tira capturas e confere que
  nenhuma deu erro de JS (para eu ver e para você conferir).
- Medição: memória e processador com o painel aberto e parado; confirmação de que nada sobra
  depois de fechar.

## Riscos

- **WebView2 ausente no PC de um amigo (Windows 10 antigo):** o painel não abre; a Morrigan e o
  corvo seguem normais e o log/aviso diz o que instalar. O instalador (E6) pode checar isso.
- **Memória com o painel aberto:** estimativa de 100 a 150 MB (WebView2 abre processos próprios);
  medida de verdade no fim.
- **pywebview no pacote dos amigos:** dependência nova (com pythonnet); conferir no empacotamento
  da E6.

## Deixado para o construtor

- Nomes exatos de funções, do evento de "não entendi" e das chaves da lista branca.
- Textos amigáveis de cada ação em "feito há pouco" (a partir dos nomes de ação existentes).
- Detalhes de layout em telas menores que a inicial, dentro da direção Vitral.
