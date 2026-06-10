"""
GrobeCam — Auto-Updater
Queries GitHub for releases and hot-swaps the compiled executable.
"""

import sys
import os
import json
import urllib.request
import tempfile
import subprocess
from PyQt6.QtCore import QThread, pyqtSignal

# NOTE: The user has not provided their repository yet. 
# They must change this to their actual GitHub repository (e.g., "mjrts/GrobeCam")
GITHUB_REPO = "mjrts/GrobeCam"
CURRENT_VERSION = "v1.0.0"

class UpdateChecker(QThread):
    """Checks the GitHub API in the background for a new release."""
    update_available = pyqtSignal(str, str, str) # version, release_notes, download_url

    def run(self):
        # Do not check if running as a python script, only if frozen (compiled)
        if not getattr(sys, 'frozen', False):
            return

        api_url = f"https://api.github.com/repos/{GITHUB_REPO}/releases/latest"
        try:
            req = urllib.request.Request(api_url, headers={'User-Agent': 'GrobeCam-Updater'})
            with urllib.request.urlopen(req, timeout=5) as response:
                data = json.loads(response.read().decode())
                
                latest_version = data.get("tag_name", "")
                body = data.get("body", "No release notes provided.")
                
                # Check if there is an .exe asset
                assets = data.get("assets", [])
                download_url = None
                for asset in assets:
                    if asset.get("name", "").endswith(".exe"):
                        download_url = asset.get("browser_download_url")
                        break
                
                # If newer version and has an executable
                if latest_version and latest_version != CURRENT_VERSION and download_url:
                    self.update_available.emit(latest_version, body, download_url)

        except Exception as e:
            print(f"Update check failed: {e}")


def apply_update(download_url: str):
    """
    Downloads the new .exe, creates a batch script to overwrite the current app,
    and restarts it.
    """
    import urllib.request
    
    # 1. Download new executable to a temporary file
    temp_dir = tempfile.gettempdir()
    new_exe_path = os.path.join(temp_dir, "GrobeCam_Update.exe")
    
    print("Downloading update...")
    urllib.request.urlretrieve(download_url, new_exe_path)
    
    # 2. Get current executable path
    current_exe_path = sys.executable
    
    # 3. Create the hot-swap batch script
    # The script will:
    # - Wait 2 seconds (giving the app time to close)
    # - Move the downloaded .exe to overwrite the current .exe
    # - Launch the newly overwritten .exe
    # - Delete itself
    bat_path = os.path.join(temp_dir, "grobe_updater.bat")
    
    bat_content = f"""@echo off
timeout /t 2 /nobreak > NUL
move /Y "{new_exe_path}" "{current_exe_path}"
start "" "{current_exe_path}"
del "%~f0"
"""
    
    with open(bat_path, "w") as f:
        f.write(bat_content)
        
    # 4. Launch the batch script detached
    subprocess.Popen(
        ["cmd.exe", "/C", bat_path],
        creationflags=subprocess.CREATE_NO_WINDOW
    )
    
    # 5. Shut down current app
    import PyQt6.QtWidgets as QtWidgets
    app = QtWidgets.QApplication.instance()
    if app:
        app.quit()
    sys.exit(0)
