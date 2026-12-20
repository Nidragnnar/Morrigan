; Instalador .exe da Morrigan (Inno Setup 6). Gere pelo ferramentas\gerar_exe.ps1.
; Copia o pacote (a mesma lista do zip, sem dados pessoais) e roda o instalar.ps1 escondido,
; com as respostas das janelas. Atualizar = rodar o .exe novo; desinstalar = "Aplicativos".

#ifndef Versao
  #error Gere pelo ferramentas\gerar_exe.ps1 (faltam Versao, Pacote e Icone)
#endif

[Setup]
AppId={{290D0699-93AF-4233-98D4-2A7004E32FC7}
AppName=Morrigan
AppVersion={#Versao}
AppVerName=Morrigan {#Versao}
AppPublisher=Nidragnnar
AppPublisherURL=https://github.com/Nidragnnar/Morrigan
DefaultDirName={localappdata}\Morrigan
DisableDirPage=yes
DisableProgramGroupPage=yes
UsePreviousAppDir=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0.17763
WizardStyle=modern
CloseApplications=no
SetupIconFile={#Icone}
UninstallDisplayIcon={app}\morrigan.ico
UninstallDisplayName=Morrigan
OutputDir={#SourcePath}..\dist
OutputBaseFilename=Morrigan-Setup-{#Versao}
Compression=lzma2
SolidCompression=yes

[Languages]
Name: "ptbr"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"

[Tasks]
Name: "atalho"; Description: "Criar atalho na área de trabalho"
Name: "iniciar"; Description: "Iniciar com o Windows"; Flags: unchecked

[Files]
Source: "{#Pacote}\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion
Source: "{#Pacote}\ferramentas\fechar_morrigan.ps1"; Flags: dontcopy

[InstallDelete]
; Atualização: as pastas do programa vêm inteiras de novo (nada de arquivo de versão velha). Não há dados nelas.
Type: filesandordirs; Name: "{app}\morrigan"
Type: filesandordirs; Name: "{app}\ferramentas"

[UninstallDelete]
; Só o que o programa baixou ou gerou; os dados ficam (a não ser que a pessoa peça).
Type: filesandordirs; Name: "{app}\.venv"
Type: filesandordirs; Name: "{app}\vozes"
Type: filesandordirs; Name: "{app}\.cache"
Type: filesandordirs; Name: "{app}\morrigan"
Type: filesandordirs; Name: "{app}\ferramentas"
Type: files; Name: "{app}\morrigan.ico"
Type: files; Name: "{app}\versao.json"
Type: files; Name: "{app}\primeiros_passos.json"
Type: files; Name: "{userprograms}\Morrigan.lnk"
; Cópia dos dados de voz que a Morrigan faz quando a pasta tem acento (o espeak-ng não abre)
Type: filesandordirs; Name: "{commonappdata}\Morrigan\espeak"
Type: dirifempty; Name: "{commonappdata}\Morrigan"

[Run]
Filename: "{app}\.venv\Scripts\pythonw.exe"; Parameters: "-m morrigan"; WorkingDir: "{app}"; Description: "Abrir a Morrigan agora"; Flags: postinstall nowait skipifsilent; Check: InstalouBem

[Code]
function SetTimer(hWnd, nIDEvent, uElapse, lpTimerFunc: LongWord): LongWord;
  external 'SetTimer@user32.dll stdcall';
function KillTimer(hWnd, nIDEvent: LongWord): BOOL;
  external 'KillTimer@user32.dll stdcall';
function GetTickCount: DWORD;
  external 'GetTickCount@kernel32.dll stdcall';

var
  PaginaJaUsava, PaginaVoz, PaginaPlaca: TInputOptionWizardPage;
  PaginaAntiga: TInputDirWizardPage;
  PaginaCidade: TInputQueryWizardPage;
  Barra: TNewProgressBar;
  BotaoCancelar: TNewButton;
  PidPs, CancelarApos: Integer;
  InicioRun: DWORD;
  Cancelado, CancelarPendente: Boolean;
  ArqStatus, Avisos, ErroTexto: String;
  PassoAtual: Integer;
  InicioPasso: DWORD;
  Rodou, Sucesso, ApagarDados, JaMarcouIniciar, Fim: Boolean;

{ ---------------------------------------------------------------- respostas já dadas }

{ Valor de 'chave' na [secao] de um TOML simples; '' se não houver (igual ao Ler-Pessoal do .ps1). }
function ValorToml(Arquivo, Secao, Chave: String): String;
var
  Linhas: TArrayOfString;
  I, P: Integer;
  L, Atual: String;
begin
  Result := '';
  if not LoadStringsFromFile(Arquivo, Linhas) then exit;
  Atual := '';
  for I := 0 to GetArrayLength(Linhas) - 1 do begin
    L := Trim(Linhas[I]);
    if (Length(L) > 1) and (L[1] = '[') and (L[Length(L)] = ']') then begin
      Atual := Trim(Copy(L, 2, Length(L) - 2));
      continue;
    end;
    P := Pos('=', L);
    if (Atual = Secao) and (P > 0) and (Trim(Copy(L, 1, P - 1)) = Chave) then begin
      L := Trim(Copy(L, P + 1, MaxInt));
      StringChangeEx(L, '"', '', True);
      Result := L;
      exit;
    end;
  end;
end;

function JaRespondido(Pasta: String): Boolean;
var
  Arq: String;
begin
  Arq := AddBackslash(Pasta) + 'config.local.toml';
  Result := (Pasta <> '') and (ValorToml(Arq, 'voz', 'motor') <> '') and (ValorToml(Arq, 'cerebro', 'modelo') <> '');
end;

function PastaAntiga: String;
begin
  if WizardSilent then
    Result := ExpandConstant('{param:ANTIGA|}')
  else if PaginaJaUsava.Values[1] then
    Result := PaginaAntiga.Values[0]
  else
    Result := '';
end;

{ Primeira vez = voz e cérebro ainda não escolhidos (nem na pasta nova, nem na antiga escolhida). }
function Primeira: Boolean;
begin
  Result := not JaRespondido(WizardDirValue) and not JaRespondido(PastaAntiga);
end;

{ Atalhos e caixas valem enquanto a instalação nunca terminou bem nesta conta: o atalho do Menu Iniciar
  só é criado no sucesso (e sai na desinstalação). Cobre a migração do zip, a primeira que parou nos
  downloads e reinstalar depois de desinstalar. }
function SemAtalhoNoMenu: Boolean;
begin
  Result := not FileExists(ExpandConstant('{userprograms}') + '\Morrigan.lnk');
end;

function InstalouBem: Boolean;
begin
  Result := Sucesso;
end;

{ ---------------------------------------------------------------- andamento do instalar.ps1 }

procedure AtualizarStatus;
var
  Linhas: TArrayOfString;
  I, P, N, Novo, Minutos: Integer;
  Campo, Resto, Texto: String;
begin
  if not LoadStringsFromFile(ArqStatus, Linhas) then exit;
  Avisos := '';
  Novo := PassoAtual;
  Texto := '';
  for I := 0 to GetArrayLength(Linhas) - 1 do begin
    P := Pos('|', Linhas[I]);
    if P = 0 then continue;
    Campo := Copy(Linhas[I], 1, P - 1);
    Resto := Copy(Linhas[I], P + 1, MaxInt);
    if Campo = 'pid' then
      PidPs := StrToIntDef(Resto, 0)
    else if Campo = 'aviso' then
      Avisos := Avisos + Resto + #13#10
    else if Campo = 'erro' then
      ErroTexto := Resto
    else if Campo = 'fim' then
      Fim := True
    else begin
      N := StrToIntDef(Campo, 0);
      if N > 0 then begin
        Novo := N;
        Texto := Copy(Resto, Pos('|', Resto) + 1, MaxInt);
      end;
    end;
  end;
  if Novo <> PassoAtual then begin
    PassoAtual := Novo;
    InicioPasso := GetTickCount;
  end;
  if PassoAtual = 0 then exit;
  WizardForm.StatusLabel.Caption := 'Passo ' + IntToStr(PassoAtual) + ' de 9: ' + Texto;
  WizardForm.ProgressGauge.Position := PassoAtual - 1;
  Minutos := (GetTickCount - InicioPasso) div 60000;
  if Minutos >= 1 then
    WizardForm.FilenameLabel.Caption := 'há ' + IntToStr(Minutos) + ' min — isto pode levar até 40 minutos'
  else
    WizardForm.FilenameLabel.Caption := '';
end;

{ ---------------------------------------------------------------- cancelar }

{ O instalar.ps1 já acabou (fim| ou erro| no status)? }
function Terminou: Boolean;
begin
  AtualizarStatus;
  Result := Fim or (ErroTexto <> '');
end;

{ Encerra o PowerShell e tudo o que ele abriu (uv, downloads, instaladores); rodar de novo continua }
procedure Cancelar(Perguntar: Boolean);
var
  Codigo: Integer;
begin
  if Cancelado or CancelarPendente then exit;
  if Perguntar and (MsgBox('Cancelar a instalação?' + #13#10#13#10 +
      'Rode o instalador de novo depois para continuar de onde parou.',
      mbConfirmation, MB_YESNO or MB_DEFBUTTON2) <> IDYES) then exit;
  { Com a pergunta aberta o PowerShell pode ter terminado: aí não há o que cancelar }
  if Terminou then exit;
  BotaoCancelar.Enabled := False;
  WizardForm.StatusLabel.Caption := 'Cancelando...';
  if PidPs = 0 then begin
    { Primeiros segundos: o PowerShell ainda não disse o número dele. Cancela assim que disser (LerStatus) }
    CancelarPendente := True;
    exit;
  end;
  Cancelado := True;
  Log('Cancelado no passo ' + IntToStr(PassoAtual));
  { O filtro evita derrubar outro programa que tenha ganhado o mesmo número de processo }
  Exec(ExpandConstant('{sys}\taskkill.exe'), '/FI "IMAGENAME eq powershell.exe" /PID ' + IntToStr(PidPs) + ' /T /F',
    '', SW_HIDE, ewNoWait, Codigo);
end;

procedure BotaoCancelarClick(Sender: TObject);
begin
  Cancelar(True);
end;

{ ---------------------------------------------------------------- páginas }

procedure InitializeWizard;
begin
  PaginaJaUsava := CreateInputOptionPage(wpWelcome, 'Já usava a Morrigan?',
    'Quem já usava pelo zip pode trazer as memórias, lembretes e ajustes.',
    'Escolha uma opção e clique em Avançar.', True, False);
  PaginaJaUsava.Add('É a primeira vez que instalo a Morrigan');
  PaginaJaUsava.Add('Já usava a Morrigan pelo zip (escolher a pasta antiga)');
  PaginaJaUsava.Values[0] := True;

  PaginaAntiga := CreateInputDirPage(PaginaJaUsava.ID, 'Pasta antiga da Morrigan',
    'Onde estava a Morrigan que você usava?',
    'Os seus dados serão copiados para a instalação nova. A pasta antiga não é apagada.',
    False, '');
  PaginaAntiga.Add('');

  PaginaVoz := CreateInputOptionPage(PaginaAntiga.ID, 'Voz', 'Qual voz você prefere para a Morrigan?',
    'Dá para trocar depois pelo painel.', True, False);
  PaginaVoz.Add('Feminina (mais natural, começa a falar um pouco depois)');
  PaginaVoz.Add('Masculina (a mais rápida)');
  PaginaVoz.Values[0] := True;

  PaginaPlaca := CreateInputOptionPage(PaginaVoz.ID, 'Placa de vídeo', 'Qual é a placa de vídeo do seu PC?',
    'Isso escolhe o tamanho do "cérebro" da Morrigan.', True, False);
  PaginaPlaca.Add('8 GB ou mais (ex.: RX 7600, RTX 3060/4060): mais esperto (5 GB + 2,5 GB de reserva)');
  PaginaPlaca.Add('4 a 6 GB (ex.: GTX 1650, RX 580): médio (2,5 GB)');
  PaginaPlaca.Add('Não sei / sem placa de vídeo: leve (1,4 GB)');
  PaginaPlaca.Values[2] := True;

  PaginaCidade := CreateInputQueryPage(PaginaPlaca.ID, 'Cidade',
    'Sua cidade, para a previsão do tempo', 'Pode deixar em branco.');
  PaginaCidade.Add('Cidade:', False);

  { Barra que se mexe enquanto os downloads longos rodam }
  Barra := TNewProgressBar.Create(WizardForm);
  Barra.Parent := WizardForm.InstallingPage;
  Barra.Left := WizardForm.ProgressGauge.Left;
  Barra.Width := WizardForm.ProgressGauge.Width;
  Barra.Top := WizardForm.ProgressGauge.Top + WizardForm.ProgressGauge.Height + ScaleY(16);
  Barra.Height := ScaleY(10);
  Barra.Style := npbstMarquee;
  Barra.Visible := False;

  { Cancelar enquanto o PowerShell roda (o Cancelar do próprio assistente fica desligado nessa hora) }
  BotaoCancelar := TNewButton.Create(WizardForm);
  BotaoCancelar.Parent := WizardForm.InstallingPage;
  BotaoCancelar.Caption := 'Cancelar';
  BotaoCancelar.Width := ScaleX(90);
  BotaoCancelar.Height := WizardForm.CancelButton.Height;
  BotaoCancelar.Left := Barra.Left + Barra.Width - BotaoCancelar.Width;
  BotaoCancelar.Top := Barra.Top + Barra.Height + ScaleY(16);
  BotaoCancelar.OnClick := @BotaoCancelarClick;
  BotaoCancelar.Visible := False;
end;

function ShouldSkipPage(PageID: Integer): Boolean;
begin
  Result := False;
  if PageID = PaginaJaUsava.ID then
    Result := JaRespondido(WizardDirValue)
  else if PageID = PaginaAntiga.ID then
    Result := JaRespondido(WizardDirValue) or not PaginaJaUsava.Values[1]
  else if (PageID = PaginaVoz.ID) or (PageID = PaginaPlaca.ID) or (PageID = PaginaCidade.ID) then
    Result := not Primeira
  else if (PageID = wpSelectTasks) then
    Result := not SemAtalhoNoMenu;
end;

function NextButtonClick(CurPageID: Integer): Boolean;
begin
  Result := True;
  if (CurPageID = PaginaAntiga.ID) and ((Trim(PaginaAntiga.Values[0]) = '') or
     not FileExists(AddBackslash(PaginaAntiga.Values[0]) + 'morrigan\__init__.py')) then begin
    MsgBox('Essa pasta não parece ser da Morrigan (falta a pasta "morrigan" lá dentro). Escolha a pasta onde você descompactou o zip.', mbError, MB_OK);
    Result := False;
  end;
end;

{ ---------------------------------------------------------------- fechar a Morrigan aberta }

{ Só a Morrigan que roda pela .venv destas pastas (separadas por "|"); a de outra pasta fica aberta.
  A pasta da instalação vai por último: nunca termina em barra, que escaparia a aspa. }
procedure FecharMorrigan(Script, Pastas: String);
var
  Codigo: Integer;
begin
  if FileExists(Script) then
    Exec(ExpandConstant('{sys}\WindowsPowerShell\v1.0\powershell.exe'),
      '-NoProfile -ExecutionPolicy Bypass -File "' + Script + '" -Pastas "' + Pastas + '"', '', SW_HIDE,
      ewWaitUntilTerminated, Codigo);
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
begin
  ExtractTemporaryFile('fechar_morrigan.ps1');
  if PastaAntiga <> '' then
    FecharMorrigan(ExpandConstant('{tmp}\fechar_morrigan.ps1'), PastaAntiga + '|' + ExpandConstant('{app}'))
  else
    FecharMorrigan(ExpandConstant('{tmp}\fechar_morrigan.ps1'), ExpandConstant('{app}'));
  Result := '';
end;

procedure LerStatus(Janela, Mensagem, Evento, Tempo: LongWord);
begin
  AtualizarStatus;
  if CancelarPendente and (PidPs <> 0) then begin
    CancelarPendente := False;
    Cancelar(False);
  end;
  { Só para a Sandbox: /CANCELARTESTE=segundos cancela sozinho }
  if (CancelarApos > 0) and (GetTickCount - InicioRun > CancelarApos) then Cancelar(False);
end;

{ Barra no fim escaparia a aspa que fecha o valor na linha do PowerShell }
function SemBarraFinal(S: String): String;
begin
  Result := Trim(S);
  while (Length(Result) > 0) and (Result[Length(Result)] = '\') do
    Result := Copy(Result, 1, Length(Result) - 1);
end;

{ Pasta para a linha de comando: a raiz (D:\) vira D:\. para não terminar em barra }
function ParaLinha(Pasta: String): String;
begin
  Result := RemoveBackslashUnlessRoot(Pasta);
  if (Length(Result) > 0) and (Result[Length(Result)] = '\') then Result := Result + '.';
end;

function SemAspas(S: String): String;
begin
  Result := S;
  StringChangeEx(Result, '"', '', True);
  StringChangeEx(Result, '%', '', True);
end;

procedure CriarAtalhos(Novo: Boolean);
var
  Py, App: String;
  Codigo: Integer;
begin
  App := ExpandConstant('{app}');
  Py := App + '\.venv\Scripts\pythonw.exe';
  CreateShellLink(ExpandConstant('{userprograms}\Morrigan.lnk'), 'Morrigan, assistente de voz', Py,
    '-m morrigan', App, App + '\morrigan.ico', 0, SW_SHOWNORMAL);
  if Novo and WizardIsTaskSelected('atalho') then
    CreateShellLink(ExpandConstant('{userdesktop}\Morrigan.lnk'), 'Morrigan, assistente de voz', Py,
      '-m morrigan', App, App + '\morrigan.ico', 0, SW_SHOWNORMAL);
  { O mesmo atalho que o menu do ícone usa, para os dois concordarem }
  if Novo and WizardIsTaskSelected('iniciar') then
    Exec(Py, '-c "from morrigan.bandeja import definir_inicio_com_windows; definir_inicio_com_windows(True)"',
      App, SW_HIDE, ewWaitUntilTerminated, Codigo);
end;

procedure RodarInstalador;
var
  Primeiro, Novo: Boolean;
  Params, Voz, Modelo, Cidade, Antiga, Registro: String;
  Codigo, Escolha: Integer;
  Timer: LongWord;
begin
  Primeiro := Primeira;
  Novo := SemAtalhoNoMenu;
  Antiga := PastaAntiga;
  ArqStatus := ExpandConstant('{tmp}\status.txt');
  Registro := ExpandConstant('{app}\instalacao.log');
  Params := '-NoProfile -ExecutionPolicy Bypass -File "' + ExpandConstant('{app}\ferramentas\instalar.ps1') +
    '" -SemPerguntas -SemAtalho -Status "' + ArqStatus + '"';
  if Primeiro then begin
    if WizardSilent then begin
      Voz := ExpandConstant('{param:VOZ|piper}');
      Modelo := ExpandConstant('{param:MODELO|qwen3:1.7b}');
      Cidade := ExpandConstant('{param:CIDADE|}');
    end else begin
      if PaginaVoz.Values[0] then Voz := 'kokoro' else Voz := 'piper';
      Escolha := PaginaPlaca.SelectedValueIndex;
      if Escolha = 0 then Modelo := 'qwen3:8b'
      else if Escolha = 1 then Modelo := 'qwen3:4b'
      else Modelo := 'qwen3:1.7b';
      Cidade := Trim(PaginaCidade.Values[0]);
    end;
    Params := Params + ' -Voz ' + Voz + ' -Modelo ' + Modelo;
    Cidade := SemBarraFinal(SemAspas(Cidade));
    if Cidade <> '' then Params := Params + ' -Cidade "' + Cidade + '"';
  end;
  if Antiga <> '' then Params := Params + ' -Antiga "' + ParaLinha(Antiga) + '"';
  if ExpandConstant('{param:SEMWEBVIEW2|0}') = '1' then Params := Params + ' -SemWebView2';

  WizardForm.ProgressGauge.Min := 0;
  WizardForm.ProgressGauge.Max := 9;
  WizardForm.ProgressGauge.Position := 0;
  WizardForm.StatusLabel.Caption := 'Preparando...';
  WizardForm.FilenameLabel.Caption := '';
  Barra.Visible := True;
  BotaoCancelar.Visible := True;
  PassoAtual := 0;
  PidPs := 0;
  CancelarPendente := False;
  Fim := False;
  { Só o nosso Cancelar enquanto o PowerShell roda (o do assistente ficaria lá, desligado) }
  WizardForm.CancelButton.Visible := False;
  CancelarApos := StrToIntDef(ExpandConstant('{param:CANCELARTESTE|0}'), 0) * 1000;
  InicioRun := GetTickCount;
  Log('instalar.ps1 ' + Params);
  { O Exec espera o PowerShell; o timer atualiza a tela enquanto isso }
  Timer := SetTimer(0, 0, 500, CreateCallback(@LerStatus));
  { Fica de fora: um % no nome da pasta do usuário do Windows seria lido pelo cmd como variável
    (raríssimo; trocar o cmd por outra forma perderia a saída do uv e do ollama no registro). }
  Rodou := Exec(ExpandConstant('{cmd}'), '/c ""' + ExpandConstant('{sys}\WindowsPowerShell\v1.0\powershell.exe') +
    '" ' + Params + ' > "' + Registro + '" 2>&1"', ExpandConstant('{app}'), SW_HIDE, ewWaitUntilTerminated, Codigo);
  KillTimer(0, Timer);
  WizardForm.CancelButton.Visible := True;
  Barra.Visible := False;
  BotaoCancelar.Visible := False;
  AtualizarStatus;
  { Morto pelo taskkill sai com 1: código 0 é porque terminou de verdade }
  Sucesso := Rodou and (Codigo = 0);
  if (Cancelado or CancelarPendente) and not Sucesso then
    ErroTexto := 'A instalação foi cancelada.';  { a página final já diz para rodar de novo }
  Log('instalar.ps1 terminou com o código ' + IntToStr(Codigo));
  if Sucesso then begin
    WizardForm.ProgressGauge.Position := 9;
    CriarAtalhos(Novo);
  end else begin
    if ErroTexto = '' then ErroTexto := 'O instalador parou no passo ' + IntToStr(PassoAtual) + ' de 9.';
    Log('Falhou: ' + ErroTexto);
    if not WizardSilent and not (Cancelado or CancelarPendente) then
      if MsgBox('Não consegui terminar a instalação.' + #13#10#13#10 + ErroTexto + #13#10#13#10 +
                'Feche, abra de novo e rode o instalador outra vez (ele continua de onde parou).' + #13#10#13#10 +
                'Abrir o registro da instalação?', mbError, MB_YESNO) = IDYES then
        ShellExec('', Registro, '', '', SW_SHOWNORMAL, ewNoWait, Codigo);
  end;
end;

procedure CurStepChanged(CurStep: TSetupStep);
begin
  if CurStep = ssPostInstall then RodarInstalador;
end;

procedure CurPageChanged(CurPageID: Integer);
begin
  { Quem já iniciava com o Windows (ex.: a Morrigan do zip) vem com a caixa marcada }
  if (CurPageID = wpSelectTasks) and not JaMarcouIniciar then begin
    JaMarcouIniciar := True;
    if FileExists(ExpandConstant('{userstartup}') + '\Morrigan.lnk') then WizardSelectTasks('iniciar');
  end;
  if CurPageID <> wpFinished then exit;
  if not Sucesso then begin
    WizardForm.FinishedHeadingLabel.Caption := 'A instalação não terminou';
    WizardForm.FinishedLabel.Caption := ErroTexto + #13#10#13#10 +
      'Rode o instalador de novo: ele continua de onde parou. O registro está em ' +
      ExpandConstant('{app}\instalacao.log') + '.';
  end else if Avisos <> '' then
    WizardForm.FinishedLabel.Caption := WizardForm.FinishedLabel.Caption + #13#10#13#10 + 'Atenção: ' + Avisos;
end;

{ Silencioso: código 1 quando o instalar.ps1 falhou (a Sandbox confere por aqui) }
function GetCustomSetupExitCode: Integer;
begin
  if Rodou and not Sucesso then Result := 1 else Result := 0;
end;

{ ---------------------------------------------------------------- desinstalação }

{ Texto entre aspas simples para o PowerShell }
function Ps(S: String): String;
begin
  Result := S;
  StringChangeEx(Result, '''', '''''', True);
  Result := '''' + Result + '''';
end;

{ Fecha a Morrigan desta pasta e tira os atalhos da área de trabalho e de Inicializar só se abrem esta
  Morrigan (podem ser de uma do zip). Roda depois do "Tem certeza?", com a pasta ferramentas ainda lá. }
procedure FecharETirarAtalhos;
var
  Codigo: Integer;
begin
  FecharMorrigan(ExpandConstant('{app}\ferramentas\fechar_morrigan.ps1'), ExpandConstant('{app}'));
  Exec(ExpandConstant('{sys}\WindowsPowerShell\v1.0\powershell.exe'),
    '-NoProfile -ExecutionPolicy Bypass -Command ". ' + Ps(ExpandConstant('{app}\ferramentas\instalar_funcoes.ps1')) +
    '; Limpar-AtalhosAntigos ' + Ps(ExpandConstant('{app}')) + ' @(' +
    Ps(ExpandConstant('{userdesktop}\Morrigan.lnk')) + ', ' + Ps(ExpandConstant('{userstartup}\Morrigan.lnk')) + ')"',
    '', SW_HIDE, ewWaitUntilTerminated, Codigo);
end;

procedure ApagarPadrao(Padrao: String);
begin
  DelTree(ExpandConstant('{app}\') + Padrao, False, True, False);
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  if CurUninstallStep = usUninstall then begin
    FecharETirarAtalhos;
    ApagarDados := (ExpandConstant('{param:APAGARDADOS|0}') = '1') or
      (not UninstallSilent and (MsgBox('Apagar também as suas memórias, lembretes, histórico e ajustes?' + #13#10#13#10 +
        'Se escolher Não, eles ficam na pasta ' + ExpandConstant('{app}') + ' para quando você instalar de novo.',
        mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES));
  end;
  if CurUninstallStep = usPostUninstall then begin
    if ApagarDados then begin
      ApagarPadrao('memoria.json*');
      ApagarPadrao('lembretes.json*');
      ApagarPadrao('historico.jsonl*');
      ApagarPadrao('conversa.json*');
      ApagarPadrao('corvo.json*');
      ApagarPadrao('voz_dono.json*');
      ApagarPadrao('painel.json');
      ApagarPadrao('config.local.toml');
      ApagarPadrao('*.log');
      ApagarPadrao('*.log.*');
      ApagarPadrao('*.tmp');
      ApagarPadrao('install-log*.txt');
      RemoveDir(ExpandConstant('{app}'));
    end;
    if not UninstallSilent then
      MsgBox('A Morrigan foi removida.' + #13#10#13#10 +
        'O Ollama (que roda o cérebro) continua instalado, porque outros programas podem usar. ' +
        'Para tirar: Configurações > Aplicativos > Ollama.', mbInformation, MB_OK);
  end;
end;
