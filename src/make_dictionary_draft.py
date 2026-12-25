from pathlib import Path
import pandas as pd

PROJECT_DIR = Path(__file__).resolve().parent.parent
SRC = PROJECT_DIR / "data" / "processed" / "configuration_metrics.csv"
OUT = PROJECT_DIR / "docs" / "data_dictionary_draft.csv"
OUT.parent.mkdir(exist_ok=True)

df = pd.read_csv(SRC)

rows = []
for col in df.columns:
    s = df[col]
    rows.append({
        "column": col,
        "dtype": str(s.dtype),
        "non_null": int(s.notna().sum()),
        "missing": int(s.isna().sum()),
        "unique_values": int(s.nunique(dropna=True)),
        "example": s.dropna().iloc[0] if s.notna().any() else "",
        "min": s.min() if pd.api.types.is_numeric_dtype(s) else "",
        "max": s.max() if pd.api.types.is_numeric_dtype(s) else "",
        "meaning": "",
        "unit_or_allowed_values": "",
    })

pd.DataFrame(rows).to_csv(OUT, index=False)
print(f"{len(df)} rows, {len(df.columns)} columns -> {OUT}")
print(f"Duplicate configuration keys: "
      f"{df.duplicated(['client','game_id','configuration_id']).sum()}")