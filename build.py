#!/usr/bin/env python3
import subprocess, sys
cmd=[sys.executable,"-m","PyInstaller","--noconfirm","--onefile","--windowed","--name","puppy-stock","--collect-all","stockcore","puppy_stock.py"]
print("Running:"," ".join(cmd)); raise SystemExit(subprocess.call(cmd))
