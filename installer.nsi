!include "MUI2.nsh"

; --------------------------------
; General Settings

Name "GrobeCam"
OutFile "dist\GrobeCam_Setup.exe"
InstallDir "$PROGRAMFILES64\GrobeCam"
InstallDirRegKey HKLM "Software\GrobeCam" "Install_Dir"

RequestExecutionLevel admin

; --------------------------------
; UI Settings

!define MUI_ABORTWARNING
!define MUI_ICON "${NSISDIR}\Contrib\Graphics\Icons\modern-install.ico"
!define MUI_UNICON "${NSISDIR}\Contrib\Graphics\Icons\modern-uninstall.ico"

; Pages
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH

!insertmacro MUI_UNPAGE_WELCOME
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_UNPAGE_FINISH

; Languages
!insertmacro MUI_LANGUAGE "English"

; --------------------------------
; Installer Sections

Section "GrobeCam (required)" SecCore

  SetOutPath "$INSTDIR"
  
  ; Include all files from the PyInstaller dist directory
  File /r "dist\GrobeCam\*.*"
  
  ; Write the installation path into the registry
  WriteRegStr HKLM "SOFTWARE\GrobeCam" "Install_Dir" "$INSTDIR"
  
  ; Write the uninstall keys for Windows
  WriteRegStr HKLM "Software\Microsoft\Windows\CurrentVersion\Uninstall\GrobeCam" "DisplayName" "GrobeCam AI Background Remover"
  WriteRegStr HKLM "Software\Microsoft\Windows\CurrentVersion\Uninstall\GrobeCam" "UninstallString" '"$INSTDIR\uninstall.exe"'
  WriteRegDWORD HKLM "Software\Microsoft\Windows\CurrentVersion\Uninstall\GrobeCam" "NoModify" 1
  WriteRegDWORD HKLM "Software\Microsoft\Windows\CurrentVersion\Uninstall\GrobeCam" "NoRepair" 1
  WriteUninstaller "$INSTDIR\uninstall.exe"

  ; Start Menu Shortcuts
  CreateDirectory "$SMPROGRAMS\GrobeCam"
  CreateShortcut "$SMPROGRAMS\GrobeCam\GrobeCam.lnk" "$INSTDIR\GrobeCam.exe" "" "$INSTDIR\GrobeCam.exe" 0
  CreateShortcut "$SMPROGRAMS\GrobeCam\Uninstall GrobeCam.lnk" "$INSTDIR\uninstall.exe" "" "$INSTDIR\uninstall.exe" 0
  
  ; Desktop Shortcut
  CreateShortcut "$DESKTOP\GrobeCam.lnk" "$INSTDIR\GrobeCam.exe" "" "$INSTDIR\GrobeCam.exe" 0
  
SectionEnd

; --------------------------------
; Uninstaller Section

Section "Uninstall"

  ; Remove registry keys
  DeleteRegKey HKLM "Software\Microsoft\Windows\CurrentVersion\Uninstall\GrobeCam"
  DeleteRegKey HKLM "SOFTWARE\GrobeCam"

  ; Remove shortcuts
  Delete "$SMPROGRAMS\GrobeCam\*.*"
  RMDir "$SMPROGRAMS\GrobeCam"
  Delete "$DESKTOP\GrobeCam.lnk"

  ; Remove installation directory recursively
  RMDir /r "$INSTDIR"

SectionEnd
