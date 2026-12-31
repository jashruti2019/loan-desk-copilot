"""Deploy step: copy the dev sample files the app reads into backend/samples.

The deployed backend only contains the backend/ folder, but the samples live in
data/dev. Only application.json and the two PDFs are copied: the app never reads
expected answers, so they are not deployed. Run from backend/: python copy_samples.py
"""

import shutil
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCE, TARGET = HERE.parent / "data" / "dev", HERE / "samples"
KEEP = {"application.json", "salary_slip.pdf", "bank_statement.pdf"}

for folder in sorted(p for p in SOURCE.iterdir() if p.is_dir()):
    (TARGET / folder.name).mkdir(parents=True, exist_ok=True)
    for name in KEEP:
        shutil.copy2(folder / name, TARGET / folder.name / name)
print(f"copied {len(list(TARGET.iterdir()))} samples to {TARGET}")
