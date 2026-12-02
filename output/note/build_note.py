"""
build_note.py: build main.pdf (tectonic) and main.docx (build_docx.py, a two-column Word layout
that mirrors the PDF) from main.tex.

Run (from output/note):  ../../.venv/bin/python build_note.py
"""
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
subprocess.run(["tectonic", "main.tex"], cwd=HERE, check=True)
subprocess.run([sys.executable, "build_docx.py"], cwd=HERE, check=True)
print("built main.pdf and main.docx")
