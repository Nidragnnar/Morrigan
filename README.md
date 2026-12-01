# Morrigan

Assistente de voz em português do Brasil que roda **inteira no seu PC com Windows**.
Você fala, ela abre programas, mexe no volume, cria lembretes, responde perguntas e conversa,
sem mandar o que você diz para nenhuma empresa.

> "Morrigan, abre o Chrome." · "Morrigan, me lembra amanhã às 9 de pagar a conta." ·
> "Morrigan, quantos dias faltam para o Natal?" · "Morrigan, traduz isso para o inglês."

Versão atual: **0.3.0**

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
| Personalização | memória ("lembra que eu prefiro café sem açúcar"), rotinas ("modo trabalho"), comandos seus |
| Conversa | qualquer outra pergunta vai para um modelo de linguagem local (Ollama) |
| Conforto | "Bom dia" com resumo do dia, "não me perturbe", "repete", "fala mais devagar", diagnóstico |

A lista completa de frases está no **[GUIA.md](GUIA.md)**.

## Privacidade

Ficam no seu PC: o reconhecimento de fala (Whisper), a voz (Piper ou Kokoro), o cérebro (Ollama),
a memória, os lembretes e o registro.

Vai para a internet **só quando você pede**:

| Pedido | Para onde vai | O que vai |
|---|---|---|
| Pesquisa, YouTube, Spotify | o navegador abre o site | o termo pesquisado |
| Clima | Open-Meteo | o nome da cidade |
| Cotações e conversão de moeda | AwesomeAPI | o par de moedas |
| Notícias | RSS do g1 | nada além do pedido do feed |

## Requisitos

- Windows 10 (1809) ou 11
- Microfone (o do fone serve)
- ~8 GB livres em disco
- Placa de vídeo ajuda muito no cérebro; sem ela funciona, porém mais devagar

## Instalação

### Para usar (sem programar)

1. Baixe o projeto (**Code → Download ZIP** ou o `Morrigan.zip` que alguém te mandou) e descompacte
   numa pasta fixa, por exemplo `Documentos\Morrigan`.
2. Dois cliques em **`instalar.bat`**. Ele instala tudo sozinho: o uv (que já traz o Python),
   o Ollama, o Visual C++ da Microsoft (se faltar; o Windows pede permissão), as vozes, o modelo
   certo para a sua placa de vídeo e o reconhecimento de fala.
   No fim, cria um atalho **Morrigan** na área de trabalho.
   Testado num Windows 11 limpo (Windows Sandbox, sem placa de vídeo): ~16 minutos.
3. Responda as perguntas (voz feminina ou masculina, placa de vídeo, cidade).

O passo a passo para leigos está no **[LEIA-ME.txt](LEIA-ME.txt)**.

### Para desenvolver

```powershell
uv sync                      # cria .venv com Python 3.13 e as dependências
ollama pull qwen3:8b         # cérebro (precisa do Ollama instalado)
```

As vozes ficam em `vozes\` (não vão para o git). O `ferramentas\instalar.ps1` mostra de onde baixar cada uma.

```powershell
.venv\Scripts\python.exe -m morrigan     # com janela de console
.\iniciar-sem-janela.bat                 # só com o ícone perto do relógio
```

## Como usar

- **Chamar:** fale "Morrigan, ..." de uma vez, ou "Morrigan", espere o bipe e fale o pedido,
  ou aperte **Ctrl+Alt+M**.
- **Calar:** Ctrl+Alt+M enquanto ela fala.
- **Bipes:** subindo = ouvindo · descendo = entendi · três bipes = timer ou lembrete.
- **Ícone M** perto do relógio: a cor mostra o estado (azul esperando, verde ouvindo, amarelo pensando,
  roxo falando). O menu tem próximos lembretes, configuração, guia, registro, iniciar com o Windows,
  reiniciar e sair.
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

`config.local.toml`, `lembretes.json`, `memoria.json` e `morrigan.log` (até 1 MB + 3 antigos).

## Como funciona

```
microfone ──► Cortador ──► Whisper ──► palavra "Morrigan"? ──► interpretar()
 (30 ms)      (volume)     (texto)                              │  regras fixas: rápidas e exatas
                                                                ▼
                                             não entendeu? ──► Cérebro (Ollama, resposta em JSON)
                                                                │
                                                                ▼
                                       Executor ──► ação no Windows + frase ──► Voz (Piper/Kokoro)
```

| Módulo | Papel |
|---|---|
| `app.py` | laço principal: escuta, atalho, bandeja, avisos, "não me perturbe" |
| `ouvido.py` | microfone (reabre sozinho se o fone cair), corte das falas, Whisper |
| `comandos.py` | interpreta a frase em um `Comando` (sem efeitos colaterais) |
| `executor.py` | executa o `Comando` e devolve a frase falada |
| `cerebro.py` | conversa e frases livres pelo Ollama |
| `voz.py` | Piper, Kokoro ou voz do Windows; fala frase a frase, pode ser interrompida |
| `pc.py` | Windows: programas, janelas, volume, mídia, teclas, área de transferência |
| `agenda.py` | timers e lembretes salvos em JSON |
| `memoria.py` | fatos que o usuário pediu para guardar |
| `calc.py`, `conversao.py` | contas e conversões exatas |
| `clima.py`, `info.py`, `musica.py` | clima, cotações, notícias, mídia tocando |
| `bandeja.py` | ícone, menu e notificações |
| `config.py` | leitura de `config.toml` + `config.local.toml` |

## Desenvolvimento

```powershell
.venv\Scripts\python.exe -m pytest -q        # 282 testes, ~3 s, sem microfone nem som
```

Roteiros de teste com o PC de verdade (em `ferramentas\`):

| Roteiro | O que faz |
|---|---|
| `teste_acoes.py` | volume, mudo, abrir/fechar o Bloco de Notas (restaura o volume no fim) |
| `teste_janelas.py` | trazer para a frente, maximizar, minimizar, fechar (não digita nada) |
| `teste_extras.py` | clima, print, ícone, iniciar com o Windows, interromper a fala |
| `teste_voz.py` | ponta a ponta sem microfone: a voz fala, o ouvido entende |
| `testar_minha_voz.bat` | teste guiado com a **sua** voz: 21 frases, mede ativação, comando certo e tempo (não executa nada) |
| `analisar_pausas.py` | usa as gravações do teste acima para sugerir o `silencio_fim` ideal para a sua voz |
| `teste_ouvido.py` | compara modelos do Whisper (tempo e acerto) |
| `teste_cerebro.py` | compara modelos do Ollama nas mesmas frases |
| `amostras_voz.py` | gera a mesma frase em cada voz, para comparar ouvindo |
| `medir_inicio.py` | tempo de cada parte da inicialização |
| `empacotar.ps1` | gera `dist\Morrigan.zip` para amigos, sem dados pessoais |
| `sandbox\testar_na_sandbox.ps1` | instala o pacote num Windows limpo (Windows Sandbox, sem GPU nem Python) e faz uma checagem de 9 etapas |

### Desempenho medido

No PC de desenvolvimento (Ryzen 5 5600G, Radeon RX 7600 8 GB, 16 GB de RAM):

| Etapa | Tempo |
|---|---|
| Do clique até "Morrigan pronta" | ~3,5 s |
| Reconhecimento de fala (Whisper `small`, no processador) | ~1,5–2 s por pedido |
| Cérebro (`qwen3:8b`, na placa de vídeo) | ~1,2 s por resposta |
| Comandos por regra fixa (abrir, volume, timer...) | instantâneo, sem o cérebro |

Em outro PC os números mudam; sem placa de vídeo o cérebro fica bem mais lento.

## Limitações conhecidas

- O Whisper não usa placas AMD no Windows (roda no processador).
- O modelo local às vezes inventa fatos em conversas livres.
- "Lê isso" e "traduz isso" guardam e devolvem só **texto** da área de transferência; uma imagem copiada se perde.
- "Muda para..." traz a primeira janela que achar quando o programa tem várias.
- Feito e testado só no Windows 11.

## Créditos

[faster-whisper](https://github.com/SYSTRAN/faster-whisper) (MIT) · [Piper](https://github.com/OHF-Voice/piper1-gpl) (GPL-3.0) e a voz `pt_BR-faber-medium` ·
[Kokoro](https://huggingface.co/hexgrad/Kokoro-82M) via [kokoro-onnx](https://github.com/thewh1teagle/kokoro-onnx) ·
[Ollama](https://ollama.com) e [Qwen3](https://huggingface.co/Qwen) · [pystray](https://github.com/moses-palmer/pystray) (LGPL-3.0) ·
[pycaw](https://github.com/AndreMiras/pycaw), [keyboard](https://github.com/boppreh/keyboard), [sounddevice](https://github.com/spatialaudio/python-sounddevice) (MIT) ·
[Open-Meteo](https://open-meteo.com), [AwesomeAPI](https://docs.awesomeapi.com.br) e o RSS do [g1](https://g1.globo.com).

## Licença

Ainda não definida. Atenção ao escolher: a Morrigan depende da **piper-tts, que é GPL-3.0**,
então a licença escolhida precisa ser compatível com a GPL-3.0 para distribuir o conjunto.
