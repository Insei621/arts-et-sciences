@echo off
rem Compile l'interface en un seul executable : hanzi.exe (a cote de entree\ et sortie\)
rem Necessite : python -m pip install pyinstaller pillow
cd /d "%~dp0"
python -m PyInstaller --noconfirm --onefile --console --name hanzi ^
  --workpath build --specpath build --distpath . ^
  --add-data "%~dp0interface.html;." ^
  --add-data "%~dp01_tri.py;." --add-data "%~dp02_cases.py;." --add-data "%~dp03_hanzi.py;." ^
  --add-data "%~dp04_grilles.py;." --add-data "%~dp05_etapes.py;." --add-data "%~dp06_oeuvre.py;." --add-data "%~dp0detourer.py;." ^
  interface.py
if errorlevel 1 (
  echo.
  echo ECHEC de la compilation.
) else (
  rmdir /s /q build
  echo.
  echo hanzi.exe pret.
)
pause
