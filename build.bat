@echo off
setlocal

echo ========================================
echo   Build EXE - BioKiry
echo ========================================
echo.

set "PYTHON_EXE=python"
if exist ".venv\Scripts\python.exe" (
    set "PYTHON_EXE=.venv\Scripts\python.exe"
)

REM Check PyInstaller in the selected Python environment
echo [*] Installing/Updating build dependencies in selected Python...
%PYTHON_EXE% -m pip install -U pip
%PYTHON_EXE% -m pip install --prefer-binary pyinstaller opencv-python face-recognition pillow requests numpy

echo [*] Starting build...
echo.

%PYTHON_EXE% -m PyInstaller ^
    --clean ^
    --noconfirm ^
    --onefile ^
    --windowed ^
    --name "BioKiry" ^
    --icon=BioKirylogo.ico ^
    --add-data "client_config.py;." ^
    --collect-all cv2 ^
    --collect-all face_recognition_models ^
    --hidden-import=face_recognition ^
    --hidden-import=cv2.cv2 ^
    --hidden-import=cv2 ^
    --hidden-import=PIL ^
    --hidden-import=requests ^
    --hidden-import=numpy ^
    main.py

echo.
if exist dist\BioKiry.exe (
    echo [OK] Build completed!
    echo      File: dist\BioKiry.exe
) else (
    echo [ERROR] Build failed!
)

echo.
pause
endlocal
