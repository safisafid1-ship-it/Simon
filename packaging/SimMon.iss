; Inno Setup 6 — مثبّت SimMon.   بناء: iscc /DAppVersion=1.0.0 /DDistDir=dist\SimMon packaging\SimMon.iss
#ifndef AppVersion
  #define AppVersion "1.0.0"
#endif
#ifndef DistDir
  #define DistDir "..\dist\SimMon"
#endif

[Setup]
AppId={{e2e070b6-2d5b-4395-bb8f-0fa0badcc69c}
AppName=SimMon
AppVersion={#AppVersion}
AppPublisher=SimMon
DefaultDirName={autopf}\SimMon
DefaultGroupName=SimMon
OutputBaseFilename=SimMon_Setup
Compression=lzma2
SolidCompression=yes
; تثبيت لكل مستخدم افتراضياً (بلا صلاحيات مدير)، مع خيار "لكل المستخدمين"
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
ArchitecturesInstallIn64BitMode=x64compatible
UninstallDisplayIcon={app}\SimMon.exe
CloseApplications=yes
#ifexist "simmon.ico"
SetupIconFile=simmon.ico
#endif

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
; ملفات البرنامج فقط. البيانات والإعدادات تُنشأ في %LOCALAPPDATA%\SimMon عند أول تشغيل ولا يلمسها المثبّت.
Source: "{#DistDir}\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion

[Icons]
Name: "{group}\SimMon"; Filename: "{app}\SimMon.exe"
Name: "{group}\SimMon - مجلد الإعدادات والبيانات"; Filename: "{localappdata}\SimMon"
Name: "{group}\Uninstall SimMon"; Filename: "{uninstallexe}"
Name: "{autodesktop}\SimMon"; Filename: "{app}\SimMon.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\SimMon.exe"; Description: "تشغيل SimMon الآن"; Flags: nowait postinstall skipifsilent

[Code]
procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  if (CurUninstallStep = usPostUninstall) and (not UninstallSilent) then
    if MsgBox('هل تريد حذف بيانات SimMon أيضاً (قاعدة البيانات والإعدادات والسجلات)?' + #13#10 +
              'اختر "لا" للاحتفاظ بها عند إعادة التثبيت.', mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES then
      DelTree(ExpandConstant('{localappdata}\SimMon'), True, True, True);
end;
