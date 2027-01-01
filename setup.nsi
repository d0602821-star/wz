Unicode True
!include "MUI2.nsh"
!include "x64.nsh"
Name "WZ Panel 0.4.0 beta 1"
OutFile "..\WZPanel-Setup.exe"
InstallDir "$PROGRAMFILES64\WZ Panel"
RequestExecutionLevel admin
!define MUI_ABORTWARNING
!insertmacro MUI_PAGE_WELCOME
!include "WinVer.nsh"
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "Russian"
Function .onInit
  ${IfNot} ${RunningX64}
  ${OrIfNot} ${AtLeastWin10}
    MessageBox MB_ICONSTOP "Windows 10/11 x64 required"
    Abort
  ${EndIf}
FunctionEnd
Section
  SetRegView 64
  SetShellVarContext all
  ReadRegStr $0 HKLM "SYSTEM\CurrentControlSet\Services\ViGEmBus" "ImagePath"
  StrCmp $0 "" 0 ready
  InitPluginsDir
  File "/oname=$PLUGINSDIR\bus.msi" "${DRIVER}"
  ExecWait 'msiexec.exe /i "$PLUGINSDIR\bus.msi" /passive /norestart' $1
  StrCmp $1 0 ready
  StrCmp $1 3010 reboot
  MessageBox MB_ICONSTOP "ViGEmBus: $1"
  Abort
  reboot:
  SetRebootFlag true
  ready:
  SetOutPath "$INSTDIR"
  File /r "..\dist\WZPanel\*"
  WriteUninstaller "$INSTDIR\Uninstall.exe"
  CreateShortcut "$SMPROGRAMS\WZ Panel.lnk" "$INSTDIR\WZPanel.exe"
  CreateShortcut "$DESKTOP\WZ Panel.lnk" "$INSTDIR\WZPanel.exe"
  WriteRegStr HKLM "Software\Microsoft\Windows\CurrentVersion\Uninstall\WZPanel" "DisplayVersion" "0.4.0-beta.1"
  WriteRegStr HKLM "Software\Microsoft\Windows\CurrentVersion\Uninstall\WZPanel" "DisplayName" "WZ Panel"
  WriteRegStr HKLM "Software\Microsoft\Windows\CurrentVersion\Uninstall\WZPanel" "UninstallString" '"$INSTDIR\Uninstall.exe"'
SectionEnd
Section "Uninstall"
  SetRegView 64
  SetShellVarContext all
  Delete "$SMPROGRAMS\WZ Panel.lnk"
  Delete "$DESKTOP\WZ Panel.lnk"
  Delete "$INSTDIR\WZPanel.exe"
  Delete "$INSTDIR\Uninstall.exe"
  RMDir /r "$INSTDIR\_internal"
  RMDir "$INSTDIR"
  DeleteRegKey HKLM "Software\Microsoft\Windows\CurrentVersion\Uninstall\WZPanel"
SectionEnd
