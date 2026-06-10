@echo off
echo ============================================
echo   GrobeCam — PyInstaller Build Script
echo ============================================
echo.

echo [1/3] Installing PyInstaller...
pip install pyinstaller

echo.
echo [2/3] Generating app icon...
python generate_default_bg.py

echo.
echo [3/3] Building GrobeCam.exe...
pyinstaller ^
    --onefile ^
    --windowed ^
    --name "GrobeCam" ^
    --add-data "backgrounds;backgrounds" ^
    --add-data "assets;assets" ^
    --hidden-import "mediapipe" ^
    --hidden-import "cv2" ^
    --hidden-import "PyQt6" ^
    --hidden-import "pyvirtualcam" ^
    --hidden-import "psutil" ^
    main.py

echo.
echo ============================================
echo   Build complete!
echo   Find GrobeCam.exe in the dist/ folder.
echo ============================================
pause
