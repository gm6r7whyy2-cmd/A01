Unicode true
!include "MUI2.nsh"
Name "AgentOS"
OutFile "${OUTPUT}"
InstallDir "$LOCALAPPDATA\Programs\Yordamchi"
RequestExecutionLevel user
SetCompressor /SOLID zlib
BrandingText "AgentOS ${VERSION}"
VIProductVersion "${VERSION}.0"
VIAddVersionKey "ProductName" "Yordamchi"
VIAddVersionKey "FileDescription" "AgentOS Desktop Setup"
VIAddVersionKey "FileVersion" "${VERSION}"
VIAddVersionKey "LegalCopyright" "Komiljon Xamidjonov"

!define MUI_ICON "..\src\hermes_personal_agent\desktop\app.ico"
!define MUI_UNICON "..\src\hermes_personal_agent\desktop\app.ico"
!define MUI_WELCOMEPAGE_TITLE "AgentOS’ni o‘rnatish"
!define MUI_WELCOMEPAGE_TEXT "O‘rnatishdan keyin AgentOS’ni oching. Ilova ovoz va hisoblarni ulash bo‘yicha yo‘l ko‘rsatadi."
!define MUI_FINISHPAGE_TITLE "AgentOS o‘rnatildi"
!define MUI_FINISHPAGE_TEXT "AgentOS’ni oching. Birinchi ishga tushirish uchun internet kerak."
!define MUI_FINISHPAGE_RUN "$INSTDIR\Yordamchi.exe"
!define MUI_FINISHPAGE_RUN_TEXT "AgentOS’ni ochish"
!define MUI_ABORTWARNING

!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "English"

Section
  SetShellVarContext current
  SetOutPath "$INSTDIR"
  File /r "${PAYLOAD}\*"
  Delete "$SMPROGRAMS\Yordamchi.lnk"
  CreateShortcut "$SMPROGRAMS\AgentOS.lnk" "$INSTDIR\Yordamchi.exe"
  WriteUninstaller "$INSTDIR\Uninstall.exe"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\Yordamchi" "DisplayName" "AgentOS"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\Yordamchi" "DisplayVersion" "${VERSION}"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\Yordamchi" "DisplayIcon" "$INSTDIR\Yordamchi.exe"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\Yordamchi" "UninstallString" '"$INSTDIR\Uninstall.exe"'
  WriteRegDWORD HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\Yordamchi" "NoModify" 1
SectionEnd

Section "Uninstall"
  SetShellVarContext current
  Delete "$SMPROGRAMS\AgentOS.lnk"
  DeleteRegKey HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\Yordamchi"
  Delete "$INSTDIR\Dockerfile"
  Delete "$INSTDIR\LICENSE"
  Delete "$INSTDIR\README.md"
  Delete "$INSTDIR\pyproject.toml"
  Delete "$INSTDIR\uv.lock"
  Delete "$INSTDIR\Yordamchi.exe"
  RMDir /r "$INSTDIR\src"
  RMDir /r "$INSTDIR\docs"
  RMDir /r "$INSTDIR\scripts"
  Delete "$INSTDIR\Uninstall.exe"
  RMDir "$INSTDIR"
SectionEnd
