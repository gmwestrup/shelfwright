@echo off
rem Creates a "Shelfwright" shortcut on your Desktop with the app icon.
set "HERE=%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -Command "$s=(New-Object -ComObject WScript.Shell).CreateShortcut([Environment]::GetFolderPath('Desktop')+'\Shelfwright.lnk'); $s.TargetPath='%HERE%Shelfwright.pyw'; $s.WorkingDirectory='%HERE%'; $s.IconLocation='%HERE%Shelfwright.ico'; $s.Description='Shelfwright'; $s.Save()"
echo.
echo Done - look for "Shelfwright" on your Desktop.
pause
