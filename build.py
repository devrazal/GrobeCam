"""
GrobeCam — PyInstaller Build Script
Run this script to compile the application into a standalone Windows executable.
"""

import os
import subprocess
import shutil

def clean_build():
    """Remove old build and dist directories."""
    for d in ["build", "dist"]:
        if os.path.exists(d):
            print(f"Cleaning {d}...")
            shutil.rmtree(d, ignore_errors=True)

def build():
    clean_build()
    
    import sys
    args = [
        sys.executable, "-m", "PyInstaller",
        "--name=GrobeCam",
        "--windowed",     # No console window
        "--noconfirm",    # Overwrite output
        "--clean",
        
        # Hidden imports for AI libraries
        "--hidden-import=mediapipe",
        "--hidden-import=onnxruntime",
        "--hidden-import=cv2",
        "--hidden-import=PIL",
        "--hidden-import=pyvirtualcam",
        "--hidden-import=psutil",
        
        # (Optional) Add an icon here if available
        # "--icon=assets/icon.ico",
        
        "main.py"
    ]
    
    print("Running PyInstaller...")
    print(" ".join(args))
    
    try:
        subprocess.run(args, check=True)
        print("\nPyInstaller build complete! The application folder is in 'dist/GrobeCam'.")
        
        # Now run NSIS to package the folder into a Setup.exe
        print("\nRunning NSIS to package the installer...")
        nsis_path = r"C:\Program Files (x86)\NSIS\makensis.exe"
        if not os.path.exists(nsis_path):
            nsis_path = "makensis" # fallback to PATH
            
        nsis_args = [nsis_path, "installer.nsi"]
        subprocess.run(nsis_args, check=True)
        print("\nSUCCESS! Installer built: dist/GrobeCam_Setup.exe")
        
    except subprocess.CalledProcessError as e:
        print(f"\nBuild failed: {e}")
    except FileNotFoundError as e:
        print("\nError: NSIS compiler (makensis) not found.")
        print("Please install NSIS from https://nsis.sourceforge.io/Download")

if __name__ == "__main__":
    build()
