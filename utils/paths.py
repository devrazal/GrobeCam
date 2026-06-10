"""
GrobeCam — Path Utilities
Ensures robust path resolution when running from a PyInstaller executable.
"""

import sys
import os

def get_app_dir() -> str:
    """
    Get the absolute path to the application directory.
    When running as a normal python script, this is the directory containing main.py.
    When running as a PyInstaller executable, this is the temporary _MEIPASS directory.
    """
    if getattr(sys, 'frozen', False) and hasattr(sys, '_MEIPASS'):
        return sys._MEIPASS
    
    # Fallback for normal python execution
    # This assumes utils/paths.py is exactly one level deep from the root
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

def get_models_dir() -> str:
    """Get the absolute path to the models directory."""
    d = os.path.join(get_app_dir(), "models")
    os.makedirs(d, exist_ok=True)
    return d
