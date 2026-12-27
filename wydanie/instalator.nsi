; Installer for one user: no administrator rights. Data, results and strategies live in
; %LOCALAPPDATA%\TesterStrategii and are never touched, neither by an update nor by removal.
; makensis -DWERSJA=1.0.0 -DPROGRAM=<folder with the built program> -DWYNIK=<installer.exe> wydanie/instalator.nsi
Unicode true
!include "MUI2.nsh"
!include "FileFunc.nsh"

!define NAZWA "Tester strategii"
!define KLUCZ "Software\Microsoft\Windows\CurrentVersion\Uninstall\TesterStrategii"

Name "${NAZWA}"
OutFile "${WYNIK}"
InstallDir "$LOCALAPPDATA\Programs\TesterStrategii"
RequestExecutionLevel user
SetCompressor /SOLID lzma
ManifestDPIAware true
VIProductVersion "${WERSJA}.0"
VIAddVersionKey /LANG=1045 "ProductName" "${NAZWA}"
VIAddVersionKey /LANG=1045 "FileDescription" "Instalator programu ${NAZWA}"
VIAddVersionKey /LANG=1045 "FileVersion" "${WERSJA}"
VIAddVersionKey /LANG=1045 "ProductVersion" "${WERSJA}"
VIAddVersionKey /LANG=1045 "LegalCopyright" ""

!define MUI_ICON "ikona.ico"
!define MUI_UNICON "ikona.ico"
!define MUI_WELCOMEPAGE_TITLE "${NAZWA} ${WERSJA}"
!define MUI_WELCOMEPAGE_TEXT "Program zainstaluje się tylko dla Ciebie, bez uprawnień administratora.$\r$\n$\r$\nJeśli masz już wcześniejszą wersję, zostanie zastąpiona. Pobrane ceny, wyniki, strategie i licznik prób zostają bez zmian.$\r$\n$\r$\nJeśli program właśnie liczy test, poczekaj na jego koniec."
!define MUI_FINISHPAGE_RUN "$INSTDIR\TesterStrategii.exe"
!define MUI_FINISHPAGE_RUN_TEXT "Uruchom teraz"
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!define MUI_UNCONFIRMPAGE_TEXT_TOP "Program zostanie usunięty. Pobrane ceny, wyniki, strategie i licznik prób zostają w folderze $LOCALAPPDATA\TesterStrategii."
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "Polish"

; Windows keeps the files of a running program locked, so it has to be closed first.
!macro ZAMKNIJ
  IfFileExists "$INSTDIR\TesterStrategii.exe" 0 +4
    DetailPrint "Zamykam działający program"
    nsExec::Exec '"$INSTDIR\TesterStrategii.exe" zamknij'
    Pop $0
!macroend

!macro USUN_PROGRAM
  ClearErrors
  RMDir /r "$INSTDIR\_internal"
  Delete "$INSTDIR\TesterStrategii.exe"
!macroend

Section
  !insertmacro ZAMKNIJ
  !insertmacro USUN_PROGRAM
  IfFileExists "$INSTDIR\TesterStrategii.exe" 0 wolne
    IfSilent +2
    MessageBox MB_OK|MB_ICONEXCLAMATION "Program nadal działa. Zamknij go przyciskiem na dole strony i uruchom instalator jeszcze raz."
    SetErrorLevel 2
    Abort "Program nadal działa."
  wolne:
  SetOutPath "$INSTDIR"
  File /r "${PROGRAM}/*"
  WriteUninstaller "$INSTDIR\Odinstaluj.exe"
  CreateShortcut "$SMPROGRAMS\${NAZWA}.lnk" "$INSTDIR\TesterStrategii.exe"
  CreateShortcut "$DESKTOP\${NAZWA}.lnk" "$INSTDIR\TesterStrategii.exe"
  WriteRegStr HKCU "${KLUCZ}" "DisplayName" "${NAZWA}"
  WriteRegStr HKCU "${KLUCZ}" "DisplayVersion" "${WERSJA}"
  WriteRegStr HKCU "${KLUCZ}" "Publisher" "StrategyTester"
  WriteRegStr HKCU "${KLUCZ}" "DisplayIcon" "$INSTDIR\TesterStrategii.exe"
  WriteRegStr HKCU "${KLUCZ}" "InstallLocation" "$INSTDIR"
  WriteRegStr HKCU "${KLUCZ}" "UninstallString" '"$INSTDIR\Odinstaluj.exe"'
  WriteRegStr HKCU "${KLUCZ}" "QuietUninstallString" '"$INSTDIR\Odinstaluj.exe" /S'
  WriteRegDWORD HKCU "${KLUCZ}" "NoModify" 1
  WriteRegDWORD HKCU "${KLUCZ}" "NoRepair" 1
  ${GetSize} "$INSTDIR" "/S=0K" $0 $1 $2
  WriteRegDWORD HKCU "${KLUCZ}" "EstimatedSize" $0
SectionEnd

Section "Uninstall"
  !insertmacro ZAMKNIJ
  !insertmacro USUN_PROGRAM
  Delete "$INSTDIR\Odinstaluj.exe"
  RMDir "$INSTDIR"
  Delete "$SMPROGRAMS\${NAZWA}.lnk"
  Delete "$DESKTOP\${NAZWA}.lnk"
  DeleteRegKey HKCU "${KLUCZ}"
SectionEnd
