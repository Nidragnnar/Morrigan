# E5 — Diagnóstico do computador

## Por quê
Hoje a Morrigan sabe dizer como ela mesma está (microfone, Ollama, internet), mas não como está o PC.
Quem pergunta "por que meu PC está lento?" quer um culpado com nome e um número que bata com o
Gerenciador de Tarefas, não um palpite do modelo.

## Metas
- `morrigan/maquina.py`: retrato do PC com dados reais e locais, em menos de 300 ms.
- Perguntas por regra (habilidade nova **computador**, desligável no painel):
  1. "como está meu computador?" — resumo.
  2. "por que o PC está lento?" — regras claras e o processo culpado.
  3. "o que está consumindo minha memória / o processador?" — os 3 que mais usam.
  4. "qual modelo você está usando?" — modelo, onde está (placa ou processador) e quanto ocupa.
  5. "meu PC está pronto para jogar?" — sim/não com o motivo.
  6. "qual a temperatura do processador?" — diz que não sabe (o Windows não dá sem programa do fabricante).
- "Faz um diagnóstico" ganha uma linha com o PC inteiro.

## Não metas
- Painel: a seção Diagnóstico continua como está (fica para a E7).
- Nada de matar ou fechar processos sugeridos: ela só informa.
- Temperatura, velocidade de ventoinha, saúde do disco (SMART): não lidos.

## Anti-metas (falha mesmo funcionando)
- Inventar número ou culpado. Se um dado não puder ser lido, a frase omite a parte, não chuta.
- Mandar qualquer coisa para a internet. `maquina.py` só fala com o Windows e com o Ollama local.
- Deixar a Morrigan mais pesada: a vigia custa ~6 ms a cada 2 s.

## Como (decisões)
- **Processos**: uma chamada `NtQuerySystemInformation(SystemProcessInformation)` (ctypes, sem
  dependência nova) lê nome, memória privada (a coluna "Memória" do Gerenciador) e tempo de CPU de
  todos os processos em ~6 ms. `psutil.process_iter` levou ~800 ms aqui, por isso não serve.
- **Agrupar por programa**: soma os processos de mesmo executável ("msedge.exe" ×20 = Edge), como a
  aba Processos do Gerenciador. Nome falado: tabela curta de conhecidos; o resto vira o nome do
  executável sem ".exe". Ollama/llama vira "meu cérebro"; o próprio processo vira "eu".
  Fora da lista: System, Idle, Registry, Memory Compression, Secure System.
- **Vigia**: linha de fundo a cada 2 s guarda as últimas 30 amostras (1 min) de processador total
  (contador `\Processor Information(_Total)\% Processor Utility`, o mesmo do Gerenciador, limitado a
  100; sem ele, `GetSystemTimes`), uso da placa (`\GPU Engine(*)\Utilization Percentage`, o motor mais
  ocupado, como o Gerenciador) e o tempo de CPU por processo (para saber quem gasta o processador).
- **Retrato** (sob pedido): RAM (`psutil.virtual_memory`), discos fixos (`psutil.disk_usage`),
  processos, placa (memória dedicada usada `\GPU Adapter Memory(*)\Dedicated Usage` e total do
  registro, já usado em `jogo.py`), áudio (saída padrão e mudo, `pc.esta_mudo`), Ollama (`/api/ps`:
  modelo carregado, quanto ocupa e quanto está na placa). Cada parte que falhar vira `None`.
- **Regras do "lento"** (constantes no topo do módulo):
  - memória acima de 90%;
  - processador acima de 85% em pelo menos 4 das últimas 5 amostras (~10 s; a transcrição da própria
    pergunta pesa só ~1 amostra);
  - disco do Windows com menos de 10 GB livres;
  - memória da placa acima de 95%;
  - para cada causa, o programa que mais pesa nela (o próprio cérebro entra, com honestidade).
  - Nada disso: diz os números e sugere perguntar de novo na hora em que estiver lento.
- **Pronto para jogar**: memória abaixo de 80%, processador (média das últimas 5) abaixo de 50%,
  pelo menos 2 GB livres na placa e disco do Windows não cheio. Se o cérebro estiver na placa, diz
  quanto ocupa e lembra do "modo jogo".
- **Números falados**: "83 por cento", "1,5 giga", "12 gigas", "800 megas".
- **Segurança**: a ação `computador` é só leitura: livre por qualquer origem.

## Ajustes da medição e da revisão
- O processador falado é a mediana dos últimos ~10 s, e "quem mais usa" é a média da janela (abaixo de 1% não
  conta): a última amostra costuma ser a transcrição da própria pergunta.
- Processos da própria Morrigan (lançador do .venv, painel, corvo, WebView2 do painel) contam como "eu";
  o WebView2 de outros programas conta para o dono (Teams etc.).
- Ollama: escolhe o modelo dela no /api/ps; "todo na placa" vem do Ollama, e o Windows só desmente
  quando não mostra quase nada (o Ollama listou um modelo cujo processo já tinha saído). Resposta estranha
  (versão antiga) não vira "Ollama fora do ar".
- Disco: aviso no resumo só com menos de 10% e menos de 20 GB livres; causa de lentidão só com menos de 10 GB.
- Placa com usado maior que o total (placas diferentes) fica de fora; "pronto para jogar" exige
  processador e memória lidos.
- Pergunta nova: "quanto espaço livre tem no disco?" (alvo disco). O cérebro sabe da ação e de não inventar números.

## Abordagens consideradas
1. **Vigia de fundo + retrato sob pedido (escolhida)**: responde na hora (<300 ms) e sabe dizer
   "por alguns segundos".
2. Só sob pedido, duas leituras com 1 s de intervalo: simples, mas estoura os 300 ms e não sabe se o
   pico já vinha de antes.
3. `psutil` puro: ~800 ms por leitura de processos neste PC; inviável.

## Critérios de pronto
(a) números batem com o Gerenciador (±5%) parado, com navegador pesado e com jogo;
(b) retrato < 300 ms; (c) nada vai para a internet (teste); (d) temperatura: diz que não sabe.

## Fica com o construtor
Texto exato das frases, a tabela de nomes conhecidos, o formato do `Retrato`.
