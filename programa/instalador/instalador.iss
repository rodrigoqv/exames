; Instalador do Windows (Inno Setup) - Transcricao de exames
#define Versao "1.0"

[Setup]
AppId={{6F1C2B7A-4E2D-4B9A-9C51-7A1D2E3F4B60}
AppName=Transcrição de exames
AppVersion={#Versao}
AppPublisher=Rodrigo de la Quintana Vidaurre
DefaultDirName={autopf}\Transcricao de Exames
DefaultGroupName=Transcrição de exames
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
DisableProgramGroupPage=yes
OutputDir=..\saida
OutputBaseFilename=Instalar Transcricao de Exames
SetupIconFile=icone.ico
UninstallDisplayIcon={app}\Transcricao de Exames.exe
UninstallDisplayName=Transcrição de exames
Compression=lzma2/ultra64
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible

[Languages]
Name: "pt"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"

[Tasks]
Name: "desktopicon"; Description: "Criar atalho na área de trabalho"; GroupDescription: "Atalhos:"

[Files]
Source: "..\dist\Transcricao de Exames\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\Transcrição de exames"; Filename: "{app}\Transcricao de Exames.exe"
Name: "{group}\Desinstalar Transcrição de exames"; Filename: "{uninstallexe}"
Name: "{autodesktop}\Transcrição de exames"; Filename: "{app}\Transcricao de Exames.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\Transcricao de Exames.exe"; Description: "Abrir o programa agora"; Flags: nowait postinstall skipifsilent
