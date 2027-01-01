; Konektron SE - programa de instalação para Windows (Inno Setup 6).
; Gerado por scripts\build_installer.ps1. Instala só para o usuário atual, sem pedir administrador.

#ifndef AppVersion
  #error Rode scripts\build_installer.ps1 (ele informa a versão).
#endif
#ifndef AppName
  #define AppName "Konektron SE"
#endif
#ifndef AppGuid
  #define AppGuid "5E0B7C1E-6B0B-4A57-9C1D-2F6A3D7E8B41"
#endif
#ifndef OutputName
  #define OutputName "KonektronSE-Setup-" + AppVersion
#endif
#define AppExe "KonektronSE.exe"
#define AppUserModelID "Konektron.KonektronSE.Desktop.1"

[Setup]
AppId={{{#AppGuid}}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher=Konektron
VersionInfoVersion={#AppVersion}
DefaultDirName={autopf}\{#AppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
OutputDir=..\dist
OutputBaseFilename={#OutputName}
SetupIconFile=..\src\konektron\assets\konektron.ico
UninstallDisplayIcon={app}\{#AppExe}
UninstallDisplayName={#AppName}
WizardStyle=modern
Compression=lzma2/max
SolidCompression=yes
CloseApplications=yes
ChangesAssociations=yes

[Languages]
Name: "ptbr"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"

[Tasks]
Name: "desktopicon"; Description: "Criar um atalho na Área de Trabalho"; GroupDescription: "Atalhos:"
Name: "openwith"; Description: "Mostrar o {#AppName} em ""Abrir com"" nos arquivos .drawio"; GroupDescription: "Arquivos:"

[InstallDelete]
; Ao atualizar, remove as bibliotecas da versão anterior.
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "..\dist\KonektronSE\*"; DestDir: "{app}"; Excludes: ".env"; Flags: ignoreversion recursesubdirs createallsubdirs
; A configuração do usuário nunca é sobrescrita ao atualizar.
Source: "..\.env.example"; DestDir: "{app}"; DestName: ".env"; Flags: onlyifdoesntexist
Source: "..\samples\exemplo_konektron.drawio"; DestDir: "{app}\exemplos"; Flags: ignoreversion
Source: "..\samples\exemplo_circuitos.drawio"; DestDir: "{app}\exemplos"; Flags: ignoreversion
Source: "..\samples\pacote_jardim.xml"; DestDir: "{app}\exemplos"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\{#AppName}"; Filename: "{app}\{#AppExe}"; AppUserModelID: "{#AppUserModelID}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; AppUserModelID: "{#AppUserModelID}"; Tasks: desktopicon

[Registry]
Root: HKA; Subkey: "Software\Classes\Applications\{#AppExe}"; ValueType: string; ValueName: "FriendlyAppName"; ValueData: "{#AppName}"; Flags: uninsdeletekey; Tasks: openwith
Root: HKA; Subkey: "Software\Classes\Applications\{#AppExe}\shell\open\command"; ValueType: string; ValueData: """{app}\{#AppExe}"" ""%1"""; Tasks: openwith
Root: HKA; Subkey: "Software\Classes\Applications\{#AppExe}\SupportedTypes"; ValueType: string; ValueName: ".drawio"; ValueData: ""; Tasks: openwith
Root: HKA; Subkey: "Software\Classes\.drawio\OpenWithList\{#AppExe}"; ValueType: none; Flags: uninsdeletekey; Tasks: openwith

[Run]
Filename: "{app}\{#AppExe}"; Description: "Abrir o {#AppName}"; Flags: nowait postinstall skipifsilent
