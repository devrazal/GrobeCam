"""
GrobeCam — Async Model Downloader
Downloads AI models in the background to prevent UI freezing on startup.
"""

import os
import urllib.request
from PyQt6.QtCore import QThread, pyqtSignal

from utils.paths import get_models_dir
from core.segmenter import _MODEL_URL_MULTI, _MODEL_FILE_MULTI
from core.rvm_segmenter import _RVM_URL, _RVM_FILENAME

class ModelDownloader(QThread):
    progress_updated = pyqtSignal(str)
    download_complete = pyqtSignal(bool)

    def run(self):
        models_dir = get_models_dir()
        success = True

        # Check MediaPipe
        mp_path = os.path.join(models_dir, _MODEL_FILE_MULTI)
        if not os.path.isfile(mp_path):
            self.progress_updated.emit("Downloading MediaPipe model (~3MB)...")
            try:
                urllib.request.urlretrieve(_MODEL_URL_MULTI, mp_path)
            except Exception as e:
                print(f"Failed to download MediaPipe: {e}")
                success = False

        # Check RVM
        rvm_path = os.path.join(models_dir, _RVM_FILENAME)
        if not os.path.isfile(rvm_path):
            self.progress_updated.emit("Downloading RVM ResNet50 model (~100MB)... This may take a minute.")
            try:
                urllib.request.urlretrieve(_RVM_URL, rvm_path)
            except Exception as e:
                print(f"Failed to download RVM: {e}")
                success = False

        self.progress_updated.emit("Models ready.")
        self.download_complete.emit(success)
