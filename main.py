"""Top-level launcher (and the PyInstaller entry script).

Run in development with:  python main.py
"""
from app.main import main

if __name__ == "__main__":
    raise SystemExit(main())
