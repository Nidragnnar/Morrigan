# Morrigan 0.4.0 — Etapa E5a (canal de eventos e o corvo)

Data: 2026-12-02 · Estado: aguardando aprovação

## Intenção

Dar identidade visual à Morrigan: um pequeno corvo em pixel art que vive no desktop, acompanha o
estado real dela (ouvindo, pensando, falando...) e transmite presença — discreto, sem atrapalhar
o trabalho nem os jogos. É a primeira parte da sua especificação "Interface medieval e companheiro
corvo"; o painel (E5b) e as mudanças de núcleo (E5c: histórico de conversas, personalidade por
eixos, configurar habilidades) vêm depois, em etapas próprias.

## Decidido por você

- **Ordem:** corvo primeiro (E5a), depois o painel (E5b), depois E5c.
- **Linguagem:** Python (Tkinter, que já vem com o Python, + chamadas ao Windows por `ctypes`).
  C++ só se a medição de memória/processador mostrar necessidade; aí só a janela é reescrita.
- **Da especificação (sua):** paleta e direção artística (preto, roxo, violeta, prata envelhecida;
  corvo preto com reflexos violetas e olhos roxos); janela transparente, sem borda, sempre no topo,
  sem roubar foco, cliques passando, fora da barra de tarefas, vários monitores, escala de DPI,
  ocultar/exibir, tamanho e velocidade ajustáveis, posição salva; voo horizontal e diagonal com
  mudanças suaves, pausas, pousos perto das bordas, movimentos de cabeça e asas, ócio variado;
  estados IDLE, LISTENING, THINKING, SPEAKING, EXECUTING, GAME_MODE, DISABLED vindos do estado
  real; sem lógica própria de voz ou IA; clique não executa comando do Windows; sprites em
  folhas de quadros, escala inteira sem borrar, nada gerado em tempo real; leve; sem processos
  órfãos; uma instância só; bandeja preservada.
- **Inspiração em Dragon Age:** só inspiração; nenhum nome, imagem ou símbolo do jogo.

## Objetivos

1. **Canal de eventos** no núcleo (`morrigan/eventos.py`): o núcleo publica
   `assistant.started`, `assistant.stopped`, `assistant.state_changed` (com o estado),
   `assistant.listening`, `assistant.thinking`, `assistant.speaking`,
   `assistant.command_started`, `assistant.command_finished`, `assistant.game_mode_changed`,
   `assistant.error`. A bandeja passa a ouvir esse canal (hoje é chamada direto); o corvo e,
   depois, o painel também.
2. **Corvo** como programa separado (`python -m morrigan.corvo`), aberto pela Morrigan, recebendo
   os eventos por um canal só de leitura (linhas JSON na entrada padrão), validadas.
3. **Sprites**: os 29 quadros que você mandou (`amostras/corvo_morrigan/`, 384×512), juntados
   em folhas por `ferramentas/montar_corvo.py`, salvos como PNG em `morrigan/corvo/sprites/` e
   versionados (mudança de 02/12: antes eram 32×32 desenhados por código). **Antes do resto, você aprova o visual**
   numa prévia animada (página com todas as animações).
4. Comportamento de voo, estados e animações conforme a sua especificação.
5. Configuração, menu da bandeja e comando de voz para mostrar/esconder.

## Não-objetivos

- O painel (E5b) e o que depende dele (clique abrir o painel).
- Brilho suave nos olhos (exigiria meia-transparência; pixel cheio dá o efeito de brilho).
- Pousar em cima de janelas abertas (borda de janelas que se movem); só bordas da tela e a
  barra de tarefas nesta etapa. *Chamada minha:* janelas mudam a todo instante e o corvo ficaria
  "caindo"; pode vir depois.
- Interações especiais (respostas curtas, animações exclusivas): o código deixa espaço, mas não faz.

## Anti-objetivos (fracasso mesmo "funcionando")

- Atrapalhar: roubar foco, bloquear clique em algo embaixo dele, aparecer na barra de tarefas,
  voar o tempo todo chamando atenção.
- Pesar: deixar a Morrigan abrir mais devagar, usar placa de vídeo, gastar processador parado,
  atrasar a escuta ou o áudio, deixar o Minecraft mais lento.
- Ficar órfão: corvo aberto depois que a Morrigan fechou (ou dois corvos).
- Derrubar a Morrigan: se o corvo travar ou faltar, ela continua normal.
- Pixels borrados ou corvo saindo da tela / preso entre monitores.

## Como funciona

### Processos e eventos

- `eventos.py`: publicador simples dentro do núcleo (`publicar(nome, **dados)`, `assinar(função)`).
  Falhas de um assinante são registradas e não afetam os outros nem o núcleo.
- `_estado()` do `app.py` publica `assistant.state_changed` (esperando/ouvindo/pensando/falando/jogo)
  além do evento específico; o executor publica `command_started/finished` em volta da execução;
  o modo jogo publica `game_mode_changed`; erros de comando publicam `assistant.error`
  (só o tipo, sem texto do usuário — nada sensível sai do núcleo).
- **Ponte do corvo** (`corvo_ponte.py`, no núcleo): abre o corvo com `pythonw -m morrigan.corvo`
  e escreve cada evento como uma linha JSON na entrada dele. Se o corvo morrer, reabre (no
  máximo 3 vezes em 5 min; depois desiste e registra no log). Ao sair, fecha a entrada.
- **No corvo:** uma thread lê a entrada; cada linha é validada (JSON, nome conhecido, campos
  esperados, tamanho máximo); inválidas são ignoradas e registradas. Fim da entrada (Morrigan
  fechou ou morreu) → animação de saída e encerra. Uma trava do Windows impede dois corvos.
- O corvo não abre programas, não executa comandos, não fala com o Ollama.

### Janela

- Tkinter `Toplevel` sem borda, `-topmost`, fundo numa cor-chave transparente
  (`-transparentcolor`): os pixels do fundo ficam invisíveis **e** deixam o clique passar.
- Estilos do Windows: `WS_EX_TOOLWINDOW` (fora da barra de tarefas e do Alt+Tab),
  `WS_EX_NOACTIVATE` (não rouba foco).
- Janela do tamanho do quadro do corvo; quem se move é a janela.
- DPI: processo "per-monitor aware"; redução = fator do tamanho × escala do monitor. Fatores:
  pequeno 0,2, médio 0,3, grande 0,4 do quadro original — a 100%, o corvo pousado fica com
  ~53, ~80 e ~106 px de largura. *Chamada minha:* médio ≈ 80 px; a prévia confirma.
- Monitores e área útil (sem a barra de tarefas) lidos do Windows; relidos quando mudam.

### Sprites

- Quadro de 380×438 px (recorte comum aos 29 quadros recebidos); folhas horizontais, uma por animação: `parado` (respira, pisca),
  `cabeca` (vira a cabeça), `voando` (ciclo de asas), `decolando`, `pousando`, `ouvindo`
  (cabeça erguida, asas mexendo), `falando` (bico e cabeça), `saindo`. Cada folha tem versão
  virada para a esquerda gerada na carga (espelho, sem interpolação).
- Redução feita uma vez na carga com Pillow: cor suavizada (Lanczos), transparência só 0 ou
  255 (a janela usa cor-chave, sem meio-termo); nenhum pixel do corvo pode cair na cor-chave.
- Cores: as dos quadros recebidos (azul-arroxeado, olho rosa-violeta).

### Comportamento

- **Pousado (IDLE):** a maior parte do tempo. Pousa na borda de baixo da área útil (em cima da
  barra de tarefas) ou nas laterais/cantos do monitor em que está. Ócio variado: pisca, vira a
  cabeça, arruma as asas, às vezes troca de lado. A cada 30–120 s (frequência ajustável) decide
  voar para outro ponto de pouso, às vezes em outro monitor vizinho.
- **Voo:** curvas suaves (ponto de destino + leve curva, aceleração e frenagem), horizontal ou
  diagonal, velocidade ajustável, sempre dentro da área dos monitores; decola e pousa com
  animação.
- **LISTENING:** se estiver pousado, ergue a cabeça e mexe as asas; se voando, pousa perto.
- **THINKING:** um pequeno voo circular ou troca de poleiro curta.
- **SPEAKING:** pousado, mexe o bico e a cabeça.
- **EXECUTING:** um voo curto de deslocamento, **só em comandos que passam de 1 s** (rotinas,
  abrir programa); comandos instantâneos não fazem o corvo voar. *Chamada minha:* senão ele voaria
  a cada pedido e brigaria com SPEAKING (que pede pousado).
- **Prioridade entre estados:** LISTENING/SPEAKING ganham de THINKING/EXECUTING; cada animação
  dura no mínimo ~0,6 s para não piscar.
- **GAME_MODE:** vai para um canto discreto (o canto inferior direito do monitor principal, por
  padrão) e quase não se move; só pisca. Opção para esconder no modo jogo. *Chamada minha:* se a
  medição com jogo aberto mostrar perda de quadros por segundo, o padrão vira "esconder" e o
  relatório diz isso.
- **DISABLED (esconder):** voa para fora da tela e o processo do corvo fecha (escondido não gasta
  nada). Só acontece quando você esconde (menu, voz, clique direito ou `mostrar = false`).
  *Chamada minha:* "não me perturbe" e Ollama fora não escondem o corvo; no "não me perturbe" ele
  fica pousado e quieto, como no ócio.
- **Clique esquerdo:** a Morrigan começa a ouvir, como o atalho (bipe e escuta). *Chamada minha:*
  sem painel ainda; ouvir não executa nada. **Arrastar:** ele fica pousado exatamente onde você soltou,
  mesmo no meio da tela, e passa a "ficar quieto" ali (não troca de poleiro; os estados animam no
  lugar) até você escolher "Voar". Esse lugar é salvo e é onde ele aparece ao abrir. *Chamada minha.* **Clique direito:** menuzinho com "Esconder o corvo", "Ficar quieto aqui"
  (para de voar até você mandar voar), "Voar". *Chamada minha.*
  Para o clique chegar ao núcleo, o corvo escreve uma linha na saída padrão (`{"pedido":"ouvir"}`);
  a ponte só aceita esse pedido e o de "esconder".

### Configuração

`config.toml`, nova seção `[corvo]` (valores podem ser sobrepostos no `config.local.toml`):

```toml
[corvo]
mostrar = true          # o corvo aparece no desktop
tamanho = 2             # 1 = pequeno, 2 = médio, 3 = grande (multiplica a escala do monitor)
velocidade = "normal"   # "devagar", "normal" ou "rapido" (voo)
frequencia = "calmo"    # "calmo", "normal" ou "agitado" (quanto ele troca de lugar)
no_jogo = "canto"       # "canto" (quieto num canto) ou "esconder"
```

- Posição pousada e "ficar quieto" ficam em `corvo.json` (seu, fora do git e do pacote).
- Menu da bandeja: "Mostrar o corvo" (marcado/desmarcado). Esconder ou mostrar por qualquer
  caminho (menu, voz, clique direito) grava `mostrar` (como a voz já grava velocidade/volume) e vale
  depois de reiniciar. A contagem de "reabrir até 3 vezes" é só para quedas, não para esconder.
- Voz: "Morrigan, esconde o corvo" / "mostra o corvo" (habilidade `morrigan`). *Chamada minha.*
- *Chamada minha:* "tema da interface" e "preferências de navegação" ficam para o painel (E5b);
  "inicialização automática" já existe no menu ("Iniciar com o Windows").

## Desempenho (metas)

- Inicialização da Morrigan: não mais lenta (o corvo abre em paralelo, depois de "pronta").
- Corvo pousado: até 2 quadros por segundo e < 0,5% de processador; voando: 12 quadros/s.
- Memória do processo do corvo: < 40 MB. Sem placa de vídeo (Tkinter desenha na CPU).
- Medidos por roteiro em `ferramentas/` e com o Minecraft aberto (se você puder, no seu teste).

## Testes

- Automáticos (pytest), sem janela: validação das mensagens; máquina de estados (evento → estado
  visual); planejador de voo com monitores falsos (nunca sai da área, pousa nas bordas, curvas
  suaves, respeita velocidade/frequência, canto no modo jogo); escolha da escala por DPI; sprites
  (todas as folhas existem, tamanho certo, transparência sem meio-termo, pés das poses pousadas na mesma linha);
  canal de eventos (assinante que falha não derruba); ponte (reabre até 3 vezes, só aceita os
  pedidos conhecidos); bandeja segue funcionando pelo canal.
- Roteiro automático com janela real (`ferramentas/teste_corvo.py`): abre o corvo, confere os
  estilos da janela (fora da barra de tarefas, sem foco), clique num pixel transparente cai na
  janela de baixo, fechar a entrada encerra o processo, segunda instância recusada, mede
  processador/memória pousado e voando, tira capturas de cada estado.
- Você testa: aparência, comportamento ao longo do dia, vários monitores, escala de tela, jogo.
- Suíte inteira (548 hoje) segue passando.

## Abordagens consideradas

- **A. Tkinter + chamadas ao Windows (escolhida):** sem dependência nova, leve; sem
  meia-transparência.
- **B. Qt (PySide6):** transparência total e ferramentas prontas; ~200 MB a mais e início mais lento.
- **C. Janela Win32 à mão (Python ou C++):** máxima qualidade; muito mais código delicado.
  C++ fica como plano B só da janela, se a medição pedir.

## Fica para o construtor

- Formato exato das mensagens JSON (respeitando os nomes de eventos acima).
- Algoritmo das curvas de voo e dos tempos de ócio, dentro do comportamento descrito.
- Como medir processador/memória no roteiro.
- Desenho exato dos sprites, dentro da paleta e das animações — sujeito à sua aprovação na prévia.
