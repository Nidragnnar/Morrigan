import pytest

from morrigan.comandos import Comando, remover_ativacao
from morrigan.roteador import interpretar
from morrigan.config import Config


PALAVRAS = Config().palavras_ativacao + ["morrigã", "morigan"]


@pytest.mark.parametrize("frase, esperado", [
    ("Abre o Chrome", Comando("abrir", "Chrome")),
    ("abrir o bloco de notas", Comando("abrir", "bloco de notas")),
    ("inicia o Steam pra mim", Comando("abrir", "Steam")),
    ("Pode abrir o Discord, por favor?", Comando("abrir", "Discord")),
    ("abre a pasta de downloads", Comando("pasta", "Downloads")),
    ("abre documentos", Comando("pasta", "Documents")),
    ("fecha o Chrome", Comando("fechar", "Chrome")),
    ("fechar a calculadora", Comando("fechar", "calculadora")),
    ("aumenta o volume", Comando("volume_subir", valor=10)),
    ("aumenta o volume em 20", Comando("volume_subir", valor=20)),
    ("abaixa o volume", Comando("volume_descer", valor=10)),
    ("diminui o volume em cinco", Comando("volume_descer", valor=5)),
    ("volume em 30%", Comando("volume_definir", valor=30)),
    ("coloca o volume em cinquenta", Comando("volume_definir", valor=50)),
    ("tira o som", Comando("mudo")),
    ("mutar", Comando("mudo")),
    ("volta o som", Comando("som")),
    ("pausa a música", Comando("midia_pausar")),
    ("continua", Comando("midia_pausar")),
    ("próxima música", Comando("midia_proxima")),
    ("pula essa", Comando("midia_proxima")),
    ("música anterior", Comando("midia_anterior")),
    ("Que horas são?", Comando("hora")),
    ("que dia é hoje", Comando("data")),
    ("pesquisa receita de bolo de cenoura", Comando("pesquisar", "receita de bolo de cenoura")),
    ("procura no google preço da RX 7600", Comando("pesquisar", "preço da RX 7600")),
    ("toca lofi no YouTube", Comando("youtube", "lofi")),
    ("pesquisa trailer do Hollow Knight no youtube", Comando("youtube", "trailer do Hollow Knight")),
    ("Presquisa no YouTube.", Comando("youtube", "")),
    ("pesquisa no youtube por receita de pão", Comando("youtube", "receita de pão")),
    ("pesquisar", Comando("pesquisar")),
    ("abre o YouTube", Comando("abrir", "YouTube")),
    ("timer de 5 minutos", Comando("timer", "", 300)),
    ("time de 5 minutos.", Comando("timer", "", 300)),
    ("põe um cronômetro de 30 segundos", Comando("timer", "", 30)),
    ("marca uma hora e meia", Comando("timer", "", 5400)),
    ("me lembra daqui a 10 minutos de tirar o bolo do forno", Comando("lembrete", "tirar o bolo do forno", 600)),
    ("Me avisa em meia hora pra ligar pro João.", Comando("lembrete", "ligar pro João.", 1800)),
    ("me lembra em 2 horas que a reunião começa", Comando("lembrete", "a reunião começa", 7200)),
    ("quanto falta?", Comando("timer_restante")),
    ("cancela o timer", Comando("timer_cancelar", "timers")),
    ("cancela todos os lembretes", Comando("timer_cancelar", "todos")),
    ("cancela o lembrete de pagar a conta", Comando("timer_cancelar", "pagar a conta")),
    ("cancela o lembrete", Comando("timer_cancelar", "proximo")),
    ("quais são meus lembretes?", Comando("lembretes_listar")),
    ("o que eu tenho agendado", Comando("lembretes_listar")),
    ("digita: Olá, tudo bem? Já chego aí.", Comando("digitar", "Olá, tudo bem? Já chego aí.")),
    ("escreve Bom dia, pessoal!", Comando("digitar", "Bom dia, pessoal!")),
    ("tira um print", Comando("print")),
    ("bate uma foto da tela", Comando("print")),
    ("como está o tempo?", Comando("clima", "hoje")),
    ("vai chover amanhã?", Comando("clima", "amanha")),
    ("qual a previsão do tempo", Comando("clima", "hoje")),
    ("bloqueia o computador", Comando("bloquear")),
    ("desliga o PC", Comando("desligar")),
    ("reinicia o computador", Comando("reiniciar")),
    ("cancelar desligamento", Comando("cancelar_desligar")),
    ("minimiza tudo", Comando("area_de_trabalho")),
    ("tchau Morrigan", Comando("encerrar")),
])
def test_interpretar(frase, esperado):
    assert interpretar(frase) == esperado


A = "agendar"


@pytest.mark.parametrize("frase, esperado", [
    ("me lembra amanhã às 9 de pagar a conta", Comando(A, "pagar a conta", hora="9:00", dia="amanha")),
    ("Me lembra às 15h30 de ligar pro João", Comando(A, "ligar pro João", hora="15:30")),
    ("me lembra hoje às 10 da noite de tirar o lixo", Comando(A, "tirar o lixo", hora="22:00", dia="hoje", periodo="noite")),
    ("me lembra de comprar pão na sexta às 18 horas", Comando(A, "comprar pão", hora="18:00", dia="sexta")),
    ("todo dia às 22h me lembra de tomar o remédio", Comando(A, "tomar o remédio", hora="22:00", repetir="diario")),
    ("me lembra todo dia às 8 e meia de alongar", Comando(A, "alongar", hora="8:30", repetir="diario")),
    ("toda segunda às 8 me lembra da reunião", Comando(A, "reunião", hora="8:00", dia="segunda", repetir="semanal")),
    ("me acorda amanhã às 7", Comando(A, "", hora="7:00", dia="amanha")),
    ("coloca um alarme para as 6 e 15 da manhã", Comando(A, "", hora="6:15", periodo="manha")),
    ("me lembra ao meio-dia de almoçar", Comando(A, "almoçar", hora="12:00", periodo="fixo")),
    ("me lembra às 3 da tarde de buscar o carro", Comando(A, "buscar o carro", hora="15:00", periodo="tarde")),
    ("me lembra às 15 30 de ligar", Comando(A, "ligar", hora="15:30")),
])
def test_agendar(frase, esperado):
    assert interpretar(frase) == esperado


@pytest.mark.parametrize("frase, esperado", [
    ("que música é essa?", Comando("tocando")),
    ("o que está tocando?", Comando("tocando")),
    ("qual o nome dessa música", Comando("tocando")),
    ("quem canta essa?", Comando("tocando")),
    ("toca Linkin Park no Spotify", Comando("spotify", "Linkin Park")),
    ("coloca música para estudar no Spotify", Comando("spotify", "música para estudar")),
    ("pausa a música", Comando("midia_pausar")),
    ("toca lofi no YouTube", Comando("youtube", "lofi")),
])
def test_musica_frases(frase, esperado):
    assert interpretar(frase) == esperado


@pytest.mark.parametrize("frase, esperado", [
    ("Bom dia, Morrigan!", Comando("resumo")),
    ("boa noite", Comando("resumo")),
    ("o que eu tenho pra hoje?", Comando("resumo")),
    ("resumo do dia", Comando("resumo")),
    ("como vai ser meu dia", Comando("resumo")),
    ("bom dia, abre o Chrome", Comando("abrir", "Chrome")),  # saudação + pedido: cumpre o pedido
])
def test_resumo_frases(frase, esperado):
    assert interpretar(frase) == esperado


@pytest.mark.parametrize("frase, esperado", [
    ("muda para o Chrome", Comando("focar", "Chrome")),
    ("vai pro Discord", Comando("focar", "Discord")),
    ("volta para o VS Code", Comando("focar", "VS Code")),
    ("maximiza", Comando("janela", "maximizar")),
    ("maximiza essa janela", Comando("janela", "maximizar")),
    ("minimiza essa janela", Comando("janela", "minimizar")),
    ("fecha essa janela", Comando("janela", "fechar")),
    ("fecha isso", Comando("janela", "fechar")),
    ("troca de janela", Comando("alternar_janela")),
    ("minimiza tudo", Comando("area_de_trabalho")),
    ("fecha o Chrome", Comando("fechar", "Chrome")),
    ("volta o som", Comando("som")),
])
def test_janelas_frases(frase, esperado):
    assert interpretar(frase) == esperado


@pytest.mark.parametrize("frase, esperado", [
    ("quanto está o dólar?", Comando("cotacao", "USD")),
    ("qual a cotação do euro", Comando("cotacao", "EUR")),
    ("preço do bitcoin", Comando("cotacao", "BTC")),
    ("cotação", Comando("cotacao")),
    ("quais as notícias de hoje?", Comando("noticias")),
    ("me fala as manchetes", Comando("noticias")),
    ("pesquisa notícias do Corinthians", Comando("pesquisar", "notícias do Corinthians")),
])
def test_info_frases(frase, esperado):
    assert interpretar(frase) == esperado


@pytest.mark.parametrize("frase, esperado", [
    ("repete", Comando("repetir")),
    ("pode repetir?", Comando("repetir")),
    ("o que você disse?", Comando("repetir")),
    ("fala mais devagar", Comando("voz_ajuste", "devagar")),
    ("fale mais rápido", Comando("voz_ajuste", "rapido")),
    ("fala mais baixo", Comando("voz_ajuste", "baixo")),
    ("fala mais alto, por favor", Comando("voz_ajuste", "alto")),
    ("deixa sua voz mais baixinho", Comando("voz_ajuste", "baixo")),
    ("aumenta o volume", Comando("volume_subir", valor=10)),  # volume do PC continua igual
    ("mais alto", Comando("volume_subir", valor=10)),
    ("faz um diagnóstico", Comando("diagnostico")),
    ("reinicia", Comando("reiniciar_morrigan")),
    ("reinicia a Morrigan", Comando("reiniciar_morrigan")),
    ("reinicia o computador", Comando("reiniciar")),
])
def test_sobre_a_morrigan(frase, esperado):
    assert interpretar(frase) == esperado


@pytest.mark.parametrize("frase, esperado", [
    ("aperta enter", Comando("tecla", "enter")),
    ("Aperte a tecla Esc.", Comando("tecla", "esc")),
    ("copia", Comando("tecla", "ctrl+c")),
    ("cola", Comando("tecla", "ctrl+v")),
    ("desfaz", Comando("tecla", "ctrl+z")),
    ("salva", Comando("tecla", "ctrl+s")),
    ("seleciona tudo", Comando("tecla", "ctrl+a")),
    ("nova aba", Comando("tecla", "ctrl+t")),
    ("fecha essa aba", Comando("tecla", "ctrl+w")),
    ("atualiza a página", Comando("tecla", "f5")),
    # Não confundir com outros comandos:
    ("fecha essa janela", Comando("janela", "fechar")),
    ("volta o som", Comando("som")),
    ("guarda que eu gosto de pizza", Comando("memorizar", "eu gosto de pizza")),
])
def test_teclas_faladas(frase, esperado):
    assert interpretar(frase) == esperado


@pytest.mark.parametrize("frase, esperado", [
    ("timer do arroz de 10 minutos", Comando("timer", "do arroz", 600)),
    ("timer de 15 minutos pro bolo", Comando("timer", "pro bolo", 900)),
    ("põe um timer da lasanha de 40 minutos", Comando("timer", "da lasanha", 2400)),
    ("soneca", Comando("soneca", valor=300)),
    ("mais 10 minutos", Comando("soneca", valor=600)),
    ("adia o alarme por 5 minutos", Comando("soneca", valor=300)),
    ("me lembra de novo em 15 minutos", Comando("soneca", valor=900)),
    ("mais alto", Comando("volume_subir", valor=10)),
    ("quantos dias faltam para o Natal?", Comando("datas", "dias", hora="12-25")),
    ("quantos dias faltam pro dia 15 de março", Comando("datas", "dias", hora="03-15")),
    ("que dia da semana cai 25 de dezembro", Comando("datas", "semana", hora="12-25")),
    ("não me perturbe", Comando("nao_perturbe", valor=3600)),
    ("não me perturbe por 2 horas", Comando("nao_perturbe", valor=7200)),
    ("fica quieta por 30 minutos", Comando("nao_perturbe", valor=1800)),
    ("pode voltar", Comando("nao_perturbe", valor=0)),
])
def test_rodada_soneca_datas(frase, esperado):
    assert interpretar(frase) == esperado


@pytest.mark.parametrize("frase, esperado", [
    ("lê isso", Comando("ler_selecao")),
    ("leia pra mim", Comando("ler_selecao")),
    ("lê o texto selecionado", Comando("ler_selecao")),
    ("traduz isso", Comando("traduzir", "")),
    ("traduz isso para o inglês", Comando("traduzir", "inglês")),
    ("traduza pro espanhol", Comando("traduzir", "espanhol")),
    ("resume isso", Comando("resumir")),
    ("faz um resumo disso", Comando("resumir")),
    ("converte 10 milhas em quilômetros", Comando("converter", "10.0|milhas|quilometros")),
    ("quantos centímetros tem 5 polegadas", Comando("converter", "5.0|polegadas|centimetros")),
    ("quanto é 100 dólares em reais", Comando("converter", "100.0|dolares|reais")),
    ("30 graus celsius em fahrenheit", Comando("converter", "30.0|graus celsius|fahrenheit")),
    ("converte 2,5 quilos em libras", Comando("converter", "2.5|quilos|libras")),
    ("converte 1.500 metros em quilômetros", Comando("converter", "1500.0|metros|quilometros")),
    ("quanto está o dólar?", Comando("cotacao", "USD")),  # cotação continua igual
    ("começa um pomodoro", Comando("pomodoro", valor=1500)),
    ("pomodoro de 50 minutos", Comando("pomodoro", valor=3000)),
    ("cancela o pomodoro", Comando("timer_cancelar", "pomodoro")),
])
def test_rodada_selecao_conversao_pomodoro(frase, esperado):
    assert interpretar(frase) == esperado


@pytest.mark.parametrize("frase", [
    "o time de futebol ganhou ontem",
    "qual a capital da França",
    "me conta uma piada",
    "como você está",
    "",
])
def test_vai_para_o_cerebro(frase):
    assert interpretar(frase) is None


@pytest.mark.parametrize("frase, chamou, resto", [
    ("Morrigan, abre o Chrome.", True, "abre o Chrome."),
    ("Oi Morrigan", True, ""),
    ("Ei, Morigan, que horas são?", True, "que horas são?"),
    ("Morrigã aumenta o volume", True, "aumenta o volume"),
    ("Morridão. Toca lofi no YouTube.", True, "Toca lofi no YouTube."),
    ("Morrigan, digita: Olá, tudo bem?", True, "digita: Olá, tudo bem?"),
    ("Mortadela é bom", False, "Mortadela é bom"),
    ("Morango com chocolate", False, "Morango com chocolate"),
    ("Moedas de ouro", False, "Moedas de ouro"),
    ("eu estava falando com o Morgan ontem", False, "eu estava falando com o Morgan ontem"),
    ("abre o chrome", False, "abre o chrome"),
])
def test_ativacao(frase, chamou, resto):
    assert remover_ativacao(frase, PALAVRAS) == (chamou, resto)
