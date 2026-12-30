@echo off
setlocal
cd /d "%~dp0"
title No Cheating - Created by Sabir MGALLES
set "PY=%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
if not exist .build\Scripts\python.exe (
  py -3.12 -m venv .build 2>nul
  if not exist .build\Scripts\python.exe (
    if not exist "%PY%" winget install -e --id Python.Python.3.12 --scope user --accept-package-agreements --accept-source-agreements
    "%PY%" -m venv .build || goto fail
  )
)
.build\Scripts\python.exe -m pip install -r backend\requirements.txt scikit-learn==1.9.1 pyinstaller > build.log 2>&1 || goto fail
echo Building... (5-10 dqayeq)
.build\Scripts\python.exe -m PyInstaller --noconfirm --onefile --windowed --name NoCheating --paths . --add-data "frontend/dist;frontend/dist" --add-data "data_science/models;data_science/models" --collect-submodules uvicorn --collect-submodules sklearn --collect-submodules backend --collect-submodules ai_engine --collect-submodules data_science --collect-submodules simulation app.py >> build.log 2>&1 || goto fail
start /wait "" dist\NoCheating.exe --smoke || goto fail
copy /y dist\NoCheating.exe NoCheating.exe >nul
echo OK : NoCheating.exe jahez.
powershell -NoProfile -Command "$w=New-Object -ComObject WScript.Shell; $l=$w.CreateShortcut([Environment]::GetFolderPath('Desktop')+'\No Cheating.lnk'); $l.TargetPath='%~dp0NoCheating.exe'; $l.Save()"
start "" NoCheating.exe
pause
exit /b 0
:fail
echo ERREUR : ab3ath el fichier build.log
pause
exit /b 1
