; Installer for one user: no administrator rights. Data, results and strategies live in
; %LOCALAPPDATA%\TesterStrategii and are never touched, neither by an update nor by removal.
; Run by wydanie/instalator.py, which gives WERSJA, WERSJA_PLIKU, PLIKI and WYNIK.
Unicode true
!include "MUI2.nsh"
!include "FileFunc.nsh"

!define NAZWA "Tester strategii"
!define KLUCZ "Software\Microsoft\Windows\CurrentVersion\Uninstall\TesterStrategii"

Name "${NAZWA}"
OutFile "${WYNIK}"
InstallDir "$LOCALAPPDATA\Programs\TesterStrategii"
InstallDirRegKey HKCU "${KLUCZ}" "InstallLocation"
RequestExecutionLevel user
SetCompressor /SOLID lzma
ManifestDPIAware true
VIProductVersion "${WERSJA_PLIKU}"
VIAddVersionKey /LANG=1045 "ProductName" "${NAZWA}"
VIAddVersionKey /LANG=1045 "FileDescription" "Instalator programu ${NAZWA}"
VIAddVersionKey /LANG=1045 "FileVersion" "${WERSJA}"
VIAddVersionKey /LANG=1045 "ProductVersion" "${WERSJA}"
VIAddVersionKey /LANG=1045 "LegalCopyright" ""

!define MUI_ICON "ikona.ico"
!define MUI_UNICON "ikona.ico"
!define MUI_WELCOMEPAGE_TITLE "${NAZWA} ${WERSJA}"
!define MUI_WELCOMEPAGE_TEXT "Program zainstaluje się tylko dla Ciebie, bez uprawnień administratora.$\r$\n$\r$\nJeśli masz już wcześniejszą wersję, zostanie zastąpiona. Pobrane ceny, wyniki, strategie i licznik prób zostają bez zmian.$\r$\n$\r$\nJeśli program właśnie liczy test, poczekaj na jego koniec. Instalator nie przerywa liczenia."
!define MUI_FINISHPAGE_RUN "$INSTDIR\TesterStrategii.exe"
!define MUI_FINISHPAGE_RUN_TEXT "Uruchom teraz"
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!define MUI_UNCONFIRMPAGE_TEXT_TOP "Program zostanie usunięty. Pobrane ceny, wyniki, strategie, licznik prób i zaszyfrowany klucz EODHD zostają w folderze $LOCALAPPDATA\TesterStrategii. Klucz usuniesz wcześniej w programie, na ekranie Dane."
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "Polish"

; Windows does not let anyone delete the file of a running program. The .exe goes first: while it is
; locked nothing else has been touched, so the old version stays whole.
!macro USUN_PROGRAM
  IfFileExists "$INSTDIR\TesterStrategii.exe" 0 bez_programu
  DetailPrint "Zamykam działający program"
  nsExec::Exec '"$INSTDIR\TesterStrategii.exe" zamknij'
  Pop $0
  StrCmp $0 "1" zajety
  StrCpy $1 0
  kasuj:
    ClearErrors
    Delete "$INSTDIR\TesterStrategii.exe"
    IfErrors 0 bez_programu
    IntOp $1 $1 + 1
    IntCmp $1 20 zajety
    Sleep 500
    Goto kasuj
  zajety:
    SetErrorLevel 2
    MessageBox MB_OK|MB_ICONEXCLAMATION "Program jeszcze działa albo liczy test, więc nic nie zostało zmienione.$\r$\n$\r$\nPoczekaj na koniec testu, zamknij program przyciskiem na dole jego strony i zacznij jeszcze raz." /SD IDOK
    Abort "Program jeszcze działa. Nic nie zostało zmienione."
  bez_programu:
  StrCpy $1 0
  kasuj_reszte:
    RMDir /r "$INSTDIR\_internal"
    IfFileExists "$INSTDIR\_internal\*.*" 0 gotowe
    IntOp $1 $1 + 1
    IntCmp $1 20 reszta_zajeta
    Sleep 500
    Goto kasuj_reszte
  reszta_zajeta:
    SetErrorLevel 2
    MessageBox MB_OK|MB_ICONEXCLAMATION "Windows nie pozwolił usunąć starych plików programu z folderu $INSTDIR.$\r$\n$\r$\nUruchom komputer ponownie i zacznij jeszcze raz. Ceny, wyniki i strategie są nienaruszone." /SD IDOK
    Abort "Nie udało się usunąć starych plików programu."
  gotowe:
!macroend

; The program updates itself with „/S /URUCHOM” and is gone by now, so it has to come back: the new one,
; or after a failure the old one, which then tells the user about it.
!macro WROC
  IfSilent 0 bez_powrotu
  ${GetParameters} $0
  ClearErrors
  ${GetOptions} $0 "/URUCHOM" $1
  IfErrors bez_powrotu
  Exec '"$INSTDIR\TesterStrategii.exe"'
  bez_powrotu:
!macroend
Function .onInstSuccess
  !insertmacro WROC
FunctionEnd
Function .onInstFailed
  !insertmacro WROC
FunctionEnd

Section
  ; Someone who removed the icon from the desktop does not want it back with every update.
  ReadRegStr $2 HKCU "${KLUCZ}" "DisplayVersion"
  !insertmacro USUN_PROGRAM
  SetOutPath "$INSTDIR"
  ClearErrors
  File /r "${PLIKI}"
  IfErrors 0 skopiowane
    SetErrorLevel 2
    MessageBox MB_OK|MB_ICONEXCLAMATION "Nie udało się skopiować wszystkich plików programu. Sprawdź wolne miejsce na dysku i zacznij jeszcze raz." /SD IDOK
    Abort "Nie udało się skopiować plików."
  skopiowane:
  WriteUninstaller "$INSTDIR\Odinstaluj.exe"
  CreateShortcut "$SMPROGRAMS\${NAZWA}.lnk" "$INSTDIR\TesterStrategii.exe"
  StrCmp $2 "" 0 bez_ikony
    CreateShortcut "$DESKTOP\${NAZWA}.lnk" "$INSTDIR\TesterStrategii.exe"
  bez_ikony:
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
  !insertmacro USUN_PROGRAM
  Delete "$INSTDIR\Odinstaluj.exe"
  ; Only when empty: nothing that the user put there disappears.
  RMDir "$INSTDIR"
  Delete "$SMPROGRAMS\${NAZWA}.lnk"
  Delete "$DESKTOP\${NAZWA}.lnk"
  DeleteRegKey HKCU "${KLUCZ}"
SectionEnd
