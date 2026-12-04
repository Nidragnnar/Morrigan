# Morrigan — Instalador `.exe` (Inno Setup)

Data: 2026-12-03 · Estado: revisado, aguardando sua aprovação

## Intenção

Seus amigos não programam. Hoje eles recebem um zip, descompactam, rodam o `instalar.bat` numa
tela de PowerShell, digitam as respostas, e para desinstalar apagam a pasta à mão. Na atualização
as perguntas voltam. O objetivo é que a Morrigan se instale como um programa comum: baixar
**um `.exe`**, clicar "Avançar", escolher em janelas, e depois achar a Morrigan no Menu Iniciar e
desinstalar por "Aplicativos" do Windows. Atualizar é rodar o `.exe` novo.

## Decidido por você

- **Opção A:** instalador `.exe` completo, feito com Inno Setup (escolhida em 03/12).
- **Downloads longos (Ollama ~2 GB, cérebro até 5 GB):** a página mostra a barra em movimento, o
  tempo decorrido ("há 12 min") e "isto pode levar até 40 minutos". Sem "1,2 de 5 GB" de verdade
  por enquanto: os downloads do `instalar.ps1` não mudam (escolhido em 03/12).

## Objetivos

1. **`Morrigan-Setup-<versão>.exe`** (~2 MB), em português do Brasil, com o ícone da Morrigan.
2. **Instala em `%LOCALAPPDATA%\Morrigan`**, sem pedir administrador (o Windows só pede, como hoje,
   para o Visual C++ se ele faltar).
3. **Perguntas em janelas**, só na primeira instalação:
   - voz: feminina (Kokoro) ou masculina (Piper);
   - placa de vídeo: 8 GB ou mais / 4 a 6 GB / não sei ou sem placa;
   - cidade (opcional);
   - caixas: "Criar atalho na área de trabalho" (marcada) e "Iniciar com o Windows" (desmarcada).
4. **Downloads com progresso legível:** uma página mostra o passo atual ("Baixando as vozes (175 MB)
   — passo 6 de 9") e a barra avança por passo. Nada de tela de PowerShell.
5. **Atualização:** rodar o `.exe` de uma versão nova na mesma conta fecha a Morrigan aberta, troca
   os arquivos do programa e **não pergunta de novo**; memórias, lembretes, histórico e ajustes ficam.
   No fim, abre a Morrigan.
6. **Desinstalar** por Configurações > Aplicativos > Morrigan:
   - fecha a Morrigan;
   - apaga o programa, a `.venv`, as vozes, o reconhecimento de fala e os atalhos;
   - pergunta: "Apagar também as suas memórias, lembretes, histórico e ajustes?" (padrão: **não**,
     ficam em `%LOCALAPPDATA%\Morrigan`, para reinstalar sem perder);
   - **não** desinstala o Ollama nem os modelos dele (outros programas podem usar); o fim da
     desinstalação diz como remover o Ollama pelo "Aplicativos" se quiser.
7. **Falhas visíveis e recuperáveis:** se um passo falhar, a página mostra a mesma frase de hoje
   ("Não consegui ... Feche, abra de novo e rode o instalador outra vez") e o botão para abrir o
   registro da instalação. Rodar o `.exe` de novo continua de onde parou (os passos já pulam o que
   está pronto).
8. **Release:** o `.exe` vira o arquivo principal da Release; o `Morrigan.zip` continua junto, para
   quem prefere ou programa.

## Fora do escopo

- **Assinatura de código.** O aviso azul "O Windows protegeu o computador" continua (certificado
  pago). O LEIA-ME e a página da Release explicam "Mais informações > Executar assim mesmo".
- Atualização automática pela própria Morrigan (item 5 da lista, outra etapa).
- Instalação para todos os usuários do PC / em Arquivos de Programas.
- Trocar o que os passos baixam ou instalam: o `.exe` reaproveita o `instalar.ps1`.

## Anti-objetivos (falhou mesmo funcionando, se...)

- a pessoa vê uma janela preta de PowerShell ou precisa digitar algo numa;
- a atualização apaga ou reinicia memórias, lembretes, histórico ou `config.local.toml`;
- a desinstalação apaga os dados sem a pessoa ter marcado;
- o instalador parece travado por minutos sem nada mudar na tela.

## Abordagens consideradas

- **A) Inno Setup chamando o `instalar.ps1` (escolhida).** O `.exe` copia os arquivos e roda o
  instalador de hoje escondido, com as respostas vindas das janelas. Reaproveita o que já foi testado
  na Sandbox; o Inno dá de graça páginas em pt-BR, desinstalador e registro em "Aplicativos".
- B) Melhorar o zip (`instalar.bat` sem perguntas na atualização + `desinstalar.bat`). Pequena, mas
  a experiência continua de console. Você preferiu a A.
- C) Instalador próprio em Python/pywebview. Precisa do Python antes de existir o Python
  (o `uv` traz o Python no passo 3); mais código para manter. Descartada.

## Como funciona (decidido aqui, sujeito à sua revisão)

- **Arquivo `ferramentas/morrigan.iss`** (script do Inno Setup 6) e **`ferramentas/gerar_exe.ps1`**,
  que roda o empacotamento de hoje e chama o `ISCC.exe` para gerar `dist\Morrigan-Setup-<versão>.exe`.
  A versão vem de `morrigan/__init__.py`.
- **Conteúdo:** os mesmos arquivos que vão no zip (mesma lista do `empacotar.ps1`, sem dados
  pessoais, cidade em branco).
- **`instalar.ps1` ganha parâmetros**, sem mudar o uso pelo `instalar.bat`:
  - `-Voz kokoro|piper`, `-Cidade "..."`, `-Modelo` (já existe) e `-SemPerguntas` (não usa
    `Read-Host`);
  - `-Status arquivo.txt`: a cada passo escreve uma linha (`6|9|Baixando as vozes (175 MB)`) que o
    Inno lê para a página de progresso;
  - **se `config.local.toml` já tem `[voz] motor` / `[cerebro] modelo`, não pergunta nem regrava**
    (vale também para o `instalar.bat`: resolve as perguntas repetidas do zip);
  - código de saída diferente de 0 quando um passo falha (já é assim pelo `throw`).
- **Página de progresso:** o Inno roda o PowerShell com a janela escondida e, enquanto ele roda,
  lê o arquivo de status a cada meio segundo para atualizar o texto e a barra.
- **Atualização:** o Inno usa o mesmo `AppId`; detecta a instalação anterior, pula as páginas de
  perguntas, fecha o `pythonw -m morrigan` (e o corvo e o painel) antes de copiar.
  Os arquivos de dados nunca estão na lista de arquivos do instalador, então não são tocados.
- **Atalhos:** Menu Iniciar "Morrigan" (`pythonw.exe -m morrigan`, ícone `morrigan.ico`), área de
  trabalho opcional; "Iniciar com o Windows" usa o mesmo atalho na pasta Inicializar que o menu do
  ícone já usa (`bandeja.definir_inicio_com_windows`), para os dois concordarem.
- **Desinstalação:** apaga os arquivos instalados, `.venv`, `vozes`, `.cache` e `morrigan.ico`; os
  arquivos de dados só com a caixa marcada.
- **Quem já tem a 0.4.x por zip:** o `.exe` não acha a pasta antiga sozinho. Uma página opcional
  "Já usava a Morrigan? Escolha a pasta antiga" copia `memoria.json`, `lembretes.json`,
  `historico.jsonl`, `conversa.json`, `corvo.json`, `painel.json` e `config.local.toml` para a pasta
  nova, sem apagar a antiga.
- **Gerar o `.exe` no seu PC** precisa do Inno Setup 6 (gratuito), instalado pelo
  `winget install JRSoftware.InnoSetup` com o seu ok.

## Decidido por mim depois da revisão (confira)

- **Atualização roda o `instalar.ps1` inteiro**, como hoje; cada passo já pula o que está pronto.
  Mudança: o passo 7 só roda `ollama pull` se o modelo ainda não aparece no `ollama list` (sem
  internet, a atualização não falha à toa). O Inno fecha a Morrigan antes de copiar, então o
  `uv sync` não esbarra em arquivo preso da `.venv`.
- **"Primeira instalação" = o `config.local.toml` ainda não tem `[voz] motor` e `[cerebro] modelo`**,
  não "não existe o AppId". Assim, se a primeira tentativa falhar no meio, a segunda pergunta de novo.
  E as respostas são gravadas **antes** dos downloads (não no fim do passo 7).
- **Atalhos só no sucesso:** Menu Iniciar, área de trabalho e Inicializar são criados no fim, pelo
  código do `.iss`, depois que o PowerShell termina com 0. O registro em "Aplicativos" fica mesmo
  se falhar (para a pessoa poder desinstalar).
- **Avisos que não param a instalação** (ex.: WebView2 não instalou) viram linhas `aviso|texto` no
  arquivo de status e aparecem na página final.
- **Migração do zip** copia também `vozes` e `.cache\whisper` (evita baixar 675 MB de novo). Se o
  `config.local.toml` copiado já tem as respostas, as páginas de perguntas somem. A Morrigan antiga
  aberta é fechada; o atalho da pasta Inicializar que apontava para a pasta antiga é trocado pelo
  novo (ou removido, se a caixa "Iniciar com o Windows" estiver desmarcada), para não abrirem duas.
- **Desinstalar mantém o `uv` e o Python que ele baixou**, pelo mesmo motivo do Ollama.

## Testes

- Teste automático do `instalar.ps1`: parâmetros novos, arquivo de status com 9 linhas, e "não
  pergunta quando o `config.local.toml` já tem as respostas".
- Teste que o `.iss` não lista nenhum arquivo de dados (lista branca do pacote, igual ao zip).
- **Sandbox**, três rodadas: instalação nova pelo `.exe` em modo silencioso (`/VERYSILENT` com as
  respostas por parâmetro), atualização do `.exe` por cima com os dados de teste
  (`atualizacao.py`), e desinstalação conferindo o que sobrou com e sem a caixa marcada.
- As janelas (aparência, textos, progresso) você confere clicando de verdade.

## Restrições

- As de sempre: pt-BR, comentários curtos, `ruff --select F`, `pytest`, autor Nidragnnar sem
  atribuição ao Claude, backup dos seus dados antes de testes que gravem, nada publicado sem o seu ok.

## Riscos

- **SmartScreen** pode ser mais desconfiado com um `.exe` novo e sem assinatura do que com um `.bat`
  ("aplicativo não reconhecido"). Mitigação: explicar no LEIA-ME e na Release.
- **Antivírus** às vezes acusam instaladores Inno sem assinatura. Se acontecer com algum amigo, o
  zip continua na Release.
