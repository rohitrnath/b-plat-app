@echo off
setlocal EnableExtensions DisableDelayedExpansion
cd /d "%~dp0" || goto fail
title Plate - Local food analysis
set "PYTHONUTF8=1"
set "PYTHONNOUSERSITE=1"
set "PYTHONPATH="
set "PYTHONHOME="
set "NO_PROXY=localhost,127.0.0.1"
set "YOLO_OFFLINE=true"
set "ENV=.plate-env"
set "PY=.plate-env\Scripts\python.exe"
set "BASE=%LocalAppData%\Programs\Python\Python312\python.exe"
if not exist "bench\model.gguf" goto missing
if not exist "runtime\llama-server.exe" goto missing
echo [1/4] Checking Python 3.12 x64
if exist "%PY%" (
 "%PY%" -c "import sys;assert sys.version_info[:2]==(3,12) and sys.maxsize>2**32" >nul 2>&1
 if not errorlevel 1 goto libraries
)
py -3.12 -c "import sys;assert sys.maxsize>2**32" >nul 2>&1
if not errorlevel 1 (
 py -3.12 -m venv "%ENV%" || goto fail
 goto libraries
)

if exist "%BASE%" goto create
echo Installing bundled Python for this user. No system PATH changes.
powershell.exe -NoProfile -Command "$s=Get-AuthenticodeSignature 'runtime\python-3.12.10-amd64.exe'; if($s.Status -ne 'Valid' -or $s.SignerCertificate.Subject -notmatch 'Python Software Foundation'){exit 1}" || goto fail
start /wait "" "runtime\python-3.12.10-amd64.exe" /passive InstallAllUsers=0 PrependPath=0 Include_test=0 Include_launcher=0 Include_pip=1 TargetDir="%LocalAppData%\Programs\Python\Python312"
if not exist "%BASE%" goto fail
:create
"%BASE%" -m venv "%ENV%" || goto fail
:libraries
echo [2/4] Checking Microsoft Visual C++ libraries
"%PY%" -c "import ctypes;[ctypes.WinDLL(n+'.dll') for n in ['vcruntime140','vcruntime140_1','msvcp140']]" >nul 2>&1
if not errorlevel 1 goto deps
powershell.exe -NoProfile -Command "$s=Get-AuthenticodeSignature 'runtime\vc_redist.x64.exe'; if($s.Status -ne 'Valid' -or $s.SignerCertificate.Subject -notmatch 'Microsoft Corporation'){exit 1}" || goto fail
start /wait "" "runtime\vc_redist.x64.exe" /install /passive /norestart
if errorlevel 3010 goto restart
if errorlevel 1 goto fail
:deps
echo [3/4] Checking CPU dependencies
if exist "%ENV%\ready-v1" goto launch
echo First install needs internet for Python packages. All model weights are bundled.
"%PY%" -m pip install --disable-pip-version-check torch==2.8.0 torchvision==0.23.0 --index-url https://download.pytorch.org/whl/cpu || goto fail
"%PY%" -m pip install --disable-pip-version-check -r VisionHack\requirements-hybrid.txt pandas requests qrcode==8.2 || goto fail
"%PY%" -c "import torch,torchvision,ultralytics,cv2,qrcode,psutil,PIL;assert not torch.version.cuda" || goto fail
echo Installed>"%ENV%\ready-v1"
:launch
echo [4/4] Starting models. Keep this window open. Use Ctrl+C to stop.
echo Use a trusted private Wi-Fi network. Allow Windows Firewall only on private networks.
set "PLATE_PAIR=1"
set "PATH=%CD%\runtime;%PATH%"
set "TLS="
if exist "phone.pem" if exist "phone-key.pem" set "TLS=--cert ../phone.pem --key ../phone-key.pem"
"%PY%" bench\start_mobile.py --llama "%CD%\runtime\llama-server.exe" --host 0.0.0.0 %TLS%
if errorlevel 1 goto fail
exit /b 0
:missing
echo Extract the entire ZIP to a writable local folder first.
goto fail
:restart
echo Windows needs a restart after installing the runtime. Run this file again after reboot.
pause
exit /b 1
:fail
echo Plate could not start. See the error above. Check internet on first use and ports 8181 and 8787.
pause
exit /b 1
