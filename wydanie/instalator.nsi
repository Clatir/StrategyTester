; Installer for one user: no administrator rights. Data, results and strategies live in
; %LOCALAPPDATA%\TesterStrategii and are never touched, neither by an update nor by removal.
; Run by wydanie/instalator.py, which gives WERSJA, WERSJA_PLIKU, PLIKI, ILE_PLIKOW and WYNIK.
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

; „yes” when the program was running at the moment when the installer needed its files.
Var dzialal

; Asks the program to close and waits until it is gone. Windows does not let anyone write to the file of
; a running program, and that is how we know. A program that is counting refuses, and nothing is touched.
!macro ZAMKNIJ_PROGRAM
  IfFileExists "$INSTDIR\TesterStrategii.exe" 0 zamkniety
  DetailPrint "Zamykam działający program"
  StrCpy $1 0
  zamykaj:
    StrCpy $3 "wolny"
    ClearErrors
    FileOpen $0 "$INSTDIR\TesterStrategii.exe" a
    IfErrors zablokowany
    FileClose $0
    ; Asked at least once, because a copy from another folder may be using the same data.
    IntCmp $1 0 popros popros zamkniety
  zablokowany:
    StrCpy $3 "zablokowany"
    StrCpy $dzialal "tak"
  popros:
    nsExec::Exec '"$INSTDIR\TesterStrategii.exe" zamknij'
    Pop $0
    StrCmp $0 "1" zajety
    StrCmp $3 "wolny" zamkniety
    IntOp $1 $1 + 1
    IntCmp $1 15 zajety
    Sleep 500
    Goto zamykaj
  zajety:
    RMDir /r "$INSTDIR\_nowa"
    SetErrorLevel 2
    MessageBox MB_OK|MB_ICONEXCLAMATION "Program jeszcze działa albo liczy test, więc nic nie zostało zmienione.$\r$\n$\r$\nPoczekaj na koniec testu, zamknij program przyciskiem na dole jego strony i zacznij jeszcze raz." /SD IDOK
    Abort "Program jeszcze działa. Nic nie zostało zmienione."
  zamkniety:
!macroend
Function zamknijProgram
  !insertmacro ZAMKNIJ_PROGRAM
FunctionEnd
Function un.zamknijProgram
  !insertmacro ZAMKNIJ_PROGRAM
FunctionEnd

; Moves $4 to $5, both inside the program's folder. Antivirus programs hold new files for a moment, so it
; tries $6 times, twice a second. After that, also when there was nothing to move, the error flag is set.
Function przenies
  StrCpy $1 0
  przenos:
    ClearErrors
    Rename "$INSTDIR\$4" "$INSTDIR\$5"
    IfErrors 0 przeniesione
    IntOp $1 $1 + 1
    IntCmp $1 $6 odmowa
    Sleep 500
    Goto przenos
  odmowa:
    SetErrors
    Return
  przeniesione:
    ClearErrors
FunctionEnd

; An update started by the program: „/URUCHOM” means that it has closed itself and wants to come back, and
; „/AKTUALIZACJA” alone that it comes back only when the user has opened it again in the meantime.
; After a failure this is the old version, which then tells the user about it.
!macro WROC
  IfSilent 0 bez_powrotu
  IfFileExists "$INSTDIR\TesterStrategii.exe" 0 bez_powrotu
  ${GetParameters} $0
  ClearErrors
  ${GetOptions} $0 "/URUCHOM" $1
  IfErrors 0 wracaj
  ClearErrors
  ${GetOptions} $0 "/AKTUALIZACJA" $1
  IfErrors bez_powrotu
  StrCmp $dzialal "tak" 0 bez_powrotu
  wracaj:
    Exec '"$INSTDIR\TesterStrategii.exe"'
  bez_powrotu:
!macroend

; Two installers at once would unpack into the same folder and take away each other's files.
!macro JEDEN_NARAZ ODMOWA
  System::Call 'kernel32::CreateMutexW(p 0, i 0, w "TesterStrategii-Instalator") p .r1 ?e'
  Pop $0
  StrCmp $0 "183" 0 jedyny
    SetErrorLevel 2
    MessageBox MB_OK|MB_ICONEXCLAMATION "Instalacja programu już trwa, być może w tle. Poczekaj minutę i sprawdź numer wersji na dole strony programu." /SD IDOK
    ${ODMOWA}
    Abort
  jedyny:
!macroend
Function .onInit
  !insertmacro JEDEN_NARAZ "!insertmacro WROC"
FunctionEnd
Function un.onInit
  !insertmacro JEDEN_NARAZ ""
FunctionEnd

Function .onInstSuccess
  !insertmacro WROC
FunctionEnd
Function .onInstFailed
  ; The folder in which the installer stands cannot be removed.
  SetOutPath "$TEMP"
  RMDir /r "$INSTDIR\_nowa"
  !insertmacro WROC
FunctionEnd

; The new version is unpacked next to the old one. Whatever happens in that long minute, also a computer
; that is switched off, the old version still works.
Section
  ; Someone who removed the icon from the desktop does not want it back with every update.
  ReadRegStr $2 HKCU "${KLUCZ}" "DisplayVersion"
  ; A program that updates itself is just closing. When it is open later, the user has opened it again.
  ${GetParameters} $0
  ClearErrors
  ${GetOptions} $0 "/AKTUALIZACJA" $1
  IfErrors 0 bez_pytania
    Call zamknijProgram
  bez_pytania:
  RMDir /r "$INSTDIR\_nowa"
  SetOutPath "$INSTDIR\_nowa"
  ClearErrors
  File /r "${PLIKI}"
  IfErrors nierozpakowane
  ; The new version has to start on this very computer before the old one gives up its place. An antivirus
  ; program looks at files when they are used and can take one away, so they are counted after that.
  nsExec::Exec /TIMEOUT=300000 '"$INSTDIR\_nowa\TesterStrategii.exe" --version'
  Pop $0
  StrCmp $0 "0" 0 nierozpakowane
  ${GetSize} "$INSTDIR\_nowa" "/S=0K" $0 $1 $3
  IntCmp $1 ${ILE_PLIKOW} rozpakowane nierozpakowane rozpakowane
  nierozpakowane:
    SetErrorLevel 2
    MessageBox MB_OK|MB_ICONEXCLAMATION "Nowa wersja nie rozpakowała się w całości albo nie chce się uruchomić, więc nic nie zostało zmienione. Sprawdź wolne miejsce na dysku i to, czy program antywirusowy nie zabrał któregoś pliku. Potem zacznij jeszcze raz." /SD IDOK
    Abort "Nie udało się rozpakować plików."
  rozpakowane:
  SetOutPath "$INSTDIR"
  Call zamknijProgram

  ; Four renames, each of which can be taken back.
  RMDir /r "$INSTDIR\_stara"
  CreateDirectory "$INSTDIR\_stara"
  StrCpy $6 20
  IfFileExists "$INSTDIR\_internal\*.*" 0 bez_starych_bibliotek
    StrCpy $4 "_internal"
    StrCpy $5 "_stara\_internal"
    Call przenies
    IfErrors cofnij
  bez_starych_bibliotek:
  IfFileExists "$INSTDIR\TesterStrategii.exe" 0 bez_starego_programu
    StrCpy $4 "TesterStrategii.exe"
    StrCpy $5 "_stara\TesterStrategii.exe"
    Call przenies
    IfErrors cofnij
  bez_starego_programu:
  StrCpy $4 "_nowa\_internal"
  StrCpy $5 "_internal"
  Call przenies
  IfErrors cofnij
  StrCpy $4 "_nowa\TesterStrategii.exe"
  StrCpy $5 "TesterStrategii.exe"
  Call przenies
  IfErrors 0 podmienione

  cofnij:
    StrCpy $6 120
    ; Only when the old libraries have already been moved are the ones in their place the new ones.
    IfFileExists "$INSTDIR\_stara\_internal\*.*" 0 cofnij_program
      IfFileExists "$INSTDIR\_internal\*.*" 0 cofnij_biblioteki
        StrCpy $4 "_internal"
        StrCpy $5 "_nowa\_internal"
        Call przenies
      cofnij_biblioteki:
      StrCpy $4 "_stara\_internal"
      StrCpy $5 "_internal"
      Call przenies
      IfErrors niecofniete
    cofnij_program:
    IfFileExists "$INSTDIR\_stara\TesterStrategii.exe" 0 cofniete
      StrCpy $4 "_stara\TesterStrategii.exe"
      StrCpy $5 "TesterStrategii.exe"
      Call przenies
      IfErrors 0 cofniete
    niecofniete:
    SetErrorLevel 2
    MessageBox MB_OK|MB_ICONSTOP "Windows zablokował pliki programu w połowie podmiany w folderze $INSTDIR.$\r$\n$\r$\nUruchom komputer ponownie i zainstaluj program jeszcze raz. Ceny, wyniki i strategie są nienaruszone." /SD IDOK
    Abort "Program trzeba zainstalować jeszcze raz."
    cofniete:
    SetErrorLevel 2
    MessageBox MB_OK|MB_ICONEXCLAMATION "Windows nie pozwolił podmienić plików programu w folderze $INSTDIR. Poprzednia wersja została na miejscu.$\r$\n$\r$\nUruchom komputer ponownie i zacznij jeszcze raz. Ceny, wyniki i strategie są nienaruszone." /SD IDOK
    Abort "Nie udało się podmienić plików programu."

  podmienione:
  RMDir /r "$INSTDIR\_stara"
  RMDir /r "$INSTDIR\_nowa"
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
  Call un.zamknijProgram
  StrCpy $1 0
  usuwaj:
    ClearErrors
    Delete "$INSTDIR\TesterStrategii.exe"
    RMDir /r "$INSTDIR\_internal"
    RMDir /r "$INSTDIR\_stara"
    RMDir /r "$INSTDIR\_nowa"
    IfErrors 0 usuniete
    IntOp $1 $1 + 1
    IntCmp $1 20 nieusuniete
    Sleep 500
    Goto usuwaj
  nieusuniete:
    SetErrorLevel 2
    MessageBox MB_OK|MB_ICONEXCLAMATION "Windows nie pozwolił usunąć wszystkich plików programu z folderu $INSTDIR.$\r$\n$\r$\nUruchom komputer ponownie i zacznij jeszcze raz. Ceny, wyniki i strategie są nienaruszone." /SD IDOK
    Abort "Nie udało się usunąć plików programu."
  usuniete:
  Delete "$INSTDIR\Odinstaluj.exe"
  ; Only when empty: nothing that the user put there disappears.
  RMDir "$INSTDIR"
  Delete "$SMPROGRAMS\${NAZWA}.lnk"
  Delete "$DESKTOP\${NAZWA}.lnk"
  DeleteRegKey HKCU "${KLUCZ}"
SectionEnd
