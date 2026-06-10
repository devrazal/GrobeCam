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
        print("\nBuild complete! The executable is located in the 'dist/GrobeCam' directory.")
    except subprocess.CalledProcessError as e:
        print(f"\nBuild failed: {e}")
    except FileNotFoundError:
        print("\nError: pyinstaller not found. Did you run 'pip install -r requirements.txt'?")

if __name__ == "__main__":
    build()
