@echo off
echo Installing the three Python packages Shelfwright needs...
py -m pip install --upgrade flask mutagen waitress || pip install --upgrade flask mutagen waitress
echo.
echo Done. Now double-click Shelfwright.pyw
pause
