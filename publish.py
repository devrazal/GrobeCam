import urllib.request
import json
import subprocess
import sys
import os

TOKEN = os.environ.get("GITHUB_TOKEN", "YOUR_TOKEN_HERE")
REPO_NAME = "GrobeCam"
USERNAME = "devrazal"
EXE_PATH = r"dist\GrobeCam\GrobeCam.exe"

headers = {
    "Authorization": f"token {TOKEN}",
    "Accept": "application/vnd.github.v3+json",
}

def create_repo():
    url = "https://api.github.com/user/repos"
    data = json.dumps({
        "name": REPO_NAME,
        "description": "AI Background Remover App built with Python, PyInstaller, and ONNX Runtime.",
        "private": False
    }).encode("utf-8")
    
    req = urllib.request.Request(url, data=data, headers=headers, method="POST")
    try:
        urllib.request.urlopen(req)
        print("Repository created successfully.")
    except urllib.error.HTTPError as e:
        if e.code == 422:
            print("Repository already exists.")
        else:
            print(f"Failed to create repo: {e.read().decode()}")
            sys.exit(1)

def git_push():
    print("Committing and pushing code...")
    subprocess.run(["git", "commit", "-am", "Configure updater endpoint"])
    subprocess.run(["git", "remote", "remove", "origin"], stderr=subprocess.DEVNULL)
    subprocess.run(["git", "remote", "add", "origin", f"https://{USERNAME}:{TOKEN}@github.com/{USERNAME}/{REPO_NAME}.git"])
    subprocess.run(["git", "push", "-u", "origin", "master"])

def build_exe():
    print("Rebuilding EXE with updated github paths...")
    subprocess.run([sys.executable, "build.py"], check=True)

def create_release():
    url = f"https://api.github.com/repos/{USERNAME}/{REPO_NAME}/releases"
    data = json.dumps({
        "tag_name": "v1.0.0",
        "name": "GrobeCam v1.0.0 Initial Release",
        "body": "First production-ready release of GrobeCam with Auto-Updating capabilities.",
        "draft": False,
        "prerelease": False
    }).encode("utf-8")
    
    req = urllib.request.Request(url, data=data, headers=headers, method="POST")
    try:
        response = urllib.request.urlopen(req)
        res_data = json.loads(response.read().decode())
        upload_url = res_data["upload_url"].split("{")[0]
        print("Release created successfully.")
        return upload_url
    except urllib.error.HTTPError as e:
        print(f"Failed to create release: {e.read().decode()}")
        sys.exit(1)

def upload_asset(upload_url):
    print("Uploading GrobeCam.exe to GitHub Releases... This might take a few minutes.")
    asset_url = f"{upload_url}?name=GrobeCam.exe"
    
    with open(EXE_PATH, "rb") as f:
        file_data = f.read()
        
    upload_headers = headers.copy()
    upload_headers["Content-Type"] = "application/octet-stream"
    
    req = urllib.request.Request(asset_url, data=file_data, headers=upload_headers, method="POST")
    try:
        urllib.request.urlopen(req)
        print("Asset uploaded successfully!")
    except urllib.error.HTTPError as e:
        print(f"Failed to upload asset: {e.read().decode()}")
        sys.exit(1)

if __name__ == "__main__":
    create_repo()
    git_push()
    build_exe()
    
    if not os.path.exists(EXE_PATH):
        print("Build failed. Exe not found.")
        sys.exit(1)
        
    upload_url = create_release()
    upload_asset(upload_url)
    
    print("\n--- PUBLISH COMPLETE ---")
    print(f"Your app is live at: https://github.com/{USERNAME}/{REPO_NAME}/releases")
