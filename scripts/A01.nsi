Unicode true
!include "MUI2.nsh"
Name "A01"
OutFile "${OUTPUT}"
InstallDir "$LOCALAPPDATA\Programs\Yordamchi"
RequestExecutionLevel user
SetCompressor /SOLID zlib
BrandingText "A01 ${VERSION}"
VIProductVersion "${VERSION}.0"
VIAddVersionKey "ProductName" "A01"
VIAddVersionKey "FileDescription" "A01 Desktop Setup"
VIAddVersionKey "FileVersion" "${VERSION}"
VIAddVersionKey "LegalCopyright" "Komiljon Xamidjonov"

!define MUI_ICON "..\src\personal_agent\desktop\a01-app.ico"
!define MUI_UNICON "..\src\personal_agent\desktop\a01-app.ico"
!define MUI_WELCOMEPAGE_TITLE "A01’ni o‘rnatish"
!define MUI_WELCOMEPAGE_TEXT "O‘rnatishdan keyin A01’ni oching. Ilova ovoz va hisoblarni ulash bo‘yicha yo‘l ko‘rsatadi."
!define MUI_FINISHPAGE_TITLE "A01 o‘rnatildi"
!define MUI_FINISHPAGE_TEXT "A01’ni oching. Birinchi ishga tushirish uchun internet kerak."
!define MUI_FINISHPAGE_RUN "$INSTDIR\A01.exe"
!define MUI_FINISHPAGE_RUN_TEXT "A01’ni ochish"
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
  Delete "$SMPROGRAMS\AgentOS.lnk"
  CreateShortcut "$SMPROGRAMS\A01.lnk" "$INSTDIR\A01.exe" "" "$INSTDIR\src\personal_agent\desktop\a01-app.ico"
  System::Call 'shell32::SHChangeNotify(i 0x2000, i 5, w "$INSTDIR\A01.exe", p 0)'
  System::Call 'shell32::SHChangeNotify(i 0x2000, i 5, w "$INSTDIR\src\personal_agent\desktop\a01-app.ico", p 0)'
  System::Call 'shell32::SHChangeNotify(i 0x2000, i 5, w "$SMPROGRAMS\A01.lnk", p 0)'
  WriteUninstaller "$INSTDIR\Uninstall.exe"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\Yordamchi" "DisplayName" "A01"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\Yordamchi" "DisplayVersion" "${VERSION}"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\Yordamchi" "DisplayIcon" "$INSTDIR\A01.exe"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\Yordamchi" "UninstallString" '"$INSTDIR\Uninstall.exe"'
  WriteRegDWORD HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\Yordamchi" "NoModify" 1
SectionEnd

Section "Uninstall"
  SetShellVarContext current
  Delete "$SMPROGRAMS\A01.lnk"
  DeleteRegKey HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\Yordamchi"
  Delete "$INSTDIR\Dockerfile"
  Delete "$INSTDIR\LICENSE"
  Delete "$INSTDIR\README.md"
  Delete "$INSTDIR\pyproject.toml"
  Delete "$INSTDIR\uv.lock"
  Delete "$INSTDIR\A01.exe"
  RMDir /r "$INSTDIR\src"
  RMDir /r "$INSTDIR\docs"
  RMDir /r "$INSTDIR\scripts"
  Delete "$INSTDIR\Uninstall.exe"
  RMDir "$INSTDIR"
SectionEnd
