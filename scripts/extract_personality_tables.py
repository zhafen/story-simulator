"""Turn the 2018-2019 personality trait and quirk spreadsheets into EC yaml tables.

The spreadsheets were removed from the working tree but are still in this
repository's git history; they are read from there, so no file is needed.

Usage: uv run --with openpyxl scripts/extract_personality_tables.py [data/allsides]

Components
----------
- how: How did the personality trait and quirk spreadsheets become part of a world?
- how_parent: story_sim_allsides_scenario
"""
import io, re, subprocess, sys
from pathlib import Path
import pandas as pd, yaml

OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "data/allsides")
TABLES = [
    ("personality_traits.yaml", "c8d7c48", "story_simulator/data/character_traits.xlsx", "personality_trait"),
    ("quirks.yaml", "3b2609a", "story_simulator/data/character_quirks.xlsx", "quirk"),
]


def table(raw: bytes, kind: str) -> dict:
    """One entity per row: its wording, type, draw weight and every other number the sheet gives.

    Components
    ----------
    - how: How does a spreadsheet row become one entity?
    """
    out = {}
    for _, r in pd.read_excel(io.BytesIO(raw)).iterrows():
        name = str(r["Description"]).strip()
        key = f"allsides_{kind}_" + re.sub(r"[^a-z0-9]+", "_", name.lower().replace("'", "")).strip("_")
        if key in out:
            raise ValueError(f"two rows give the key {key}")
        rows = [{"description": {"value": name}}, {"object": {"type": kind}}]
        for col, v in r.items():
            if col == "Description" or str(col).startswith("Unnamed") or pd.isna(v):
                continue
            rows.append({"likelihood": {"value": float(v)}} if col == "Likelihood"
                        else {"reference_value": {"quantity": col, "text": f"{v:g}", "value": float(v)}})
        out[key] = rows
    return out


if __name__ == "__main__":
    for name, commit, path, kind in TABLES:
        rows = table(subprocess.run(["git", "show", f"{commit}:{path}"], check=True, capture_output=True).stdout, kind)
        head = f"# Allsides reference table: {kind.replace('_', ' ')}s.\n# Extracted from {path} at commit {commit}; see README.md.\n\n"
        (OUT / name).write_text(head + yaml.safe_dump(rows, sort_keys=False, allow_unicode=True))
        print(name, len(rows))
