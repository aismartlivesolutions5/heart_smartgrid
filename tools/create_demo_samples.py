from pathlib import Path
import numpy as np
import pandas as pd

SOURCE_X = Path("ptbxl_multilabel_prepared_exact_locked/X.npy")
SOURCE_Y = Path("ptbxl_multilabel_prepared_exact_locked/y_multilabel.csv")

OUT_DIR = Path("data/sample")
OUT_DIR.mkdir(parents=True, exist_ok=True)

if not SOURCE_X.exists():
    raise FileNotFoundError(f"Missing source ECG tensor file: {SOURCE_X}")

if not SOURCE_Y.exists():
    raise FileNotFoundError(f"Missing source label file: {SOURCE_Y}")

X = np.load(SOURCE_X)
y = pd.read_csv(SOURCE_Y)

demo_count = min(20, len(X), len(y))

demo_X = X[:demo_count]
demo_y = y.iloc[:demo_count].copy()

np.save(OUT_DIR / "demo_X.npy", demo_X)
demo_y.to_csv(OUT_DIR / "demo_labels.csv", index=False)

print("Created:", OUT_DIR / "demo_X.npy", demo_X.shape)
print("Created:", OUT_DIR / "demo_labels.csv", demo_y.shape)