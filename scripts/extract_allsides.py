"""Extract the Allsides world's source tables into EC yaml, one file per table.

Writes everything in data/allsides/source_tables/ except README.md, which is
hand-written. Character tables are deliberately
not read; see data/allsides/source_tables/README.md for what is left out and why.

Usage: uv run --with openpyxl scripts/extract_allsides.py PATH/TO/stories/allsides data/allsides/source_tables

Components
----------
- how: How were the Allsides source tables turned into a world?
- how_parent: story_sim_allsides_tables
"""
import re, sys, math
from pathlib import Path
import pandas as pd, yaml

SRC = Path(sys.argv[1]) / "world"
OUT = Path(sys.argv[2]); OUT.mkdir(parents=True, exist_ok=True)

def slug(s):
    return re.sub(r"[^a-z0-9]+", "_", str(s).lower()).strip("_")

def isnan(v):
    return v is None or (isinstance(v, float) and math.isnan(v))

def num_text(v):
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return str(v)

def refval(quantity, v, units=None, method=None, notes=None):
    d = {"quantity": quantity, "text": num_text(v) if not isinstance(v, str) else v}
    if not isinstance(v, str):
        d["value"] = float(v)
    if units: d["units"] = units
    if method: d["method"] = method
    if notes: d["notes"] = notes
    return {"reference_value": d}

class Dumper(yaml.SafeDumper):
    def increase_indent(self, flow=False, indentless=False):
        return super().increase_indent(flow, False)

class Folded(str): pass
yaml.add_representer(Folded, lambda d, s: d.represent_scalar("tag:yaml.org,2002:str", s, style=">"), Dumper=Dumper)

def desc(name, text, obj=""):
    t = f"{name}: {text}" if not isnan(text) and str(text).strip() not in ("", "TBD") else f"{name} ({obj})."
    t = " ".join(str(t).split())
    return {"description": {"value": Folded(t) if len(t) > 60 else t}}

def write(fname, header, entities):
    body = yaml.dump(entities, Dumper=Dumper, sort_keys=False, allow_unicode=True, width=72, indent=4)
    # blank line between entities
    body = re.sub(r"\n(?=[a-z])", "\n\n", body)
    (OUT / fname).write_text(header + body)
    print(fname, len(entities))

def table(path, obj_type, prefix, extra_cols=(), skip_cols=(), units=None, archetype=None):
    df = pd.read_excel(path)
    ents = {}
    for _, r in df.iterrows():
        name = r["Name"]
        key = f"allsides_{prefix}_{slug(name)}"
        comps = [desc(name, r.get("Description"), obj_type), {"object": {"type": obj_type}}]
        if "Likelihood" in df and not isnan(r["Likelihood"]):
            comps.append({"likelihood": {"value": float(r["Likelihood"])}})
        if archetype:
            comps.append({"magic_archetype": {"value": archetype}})
        for c in df.columns:
            if c in ("Name", "Description", "Likelihood") or c in skip_cols or str(c).startswith("Unnamed"):
                continue
            v = r[c]
            if isnan(v):
                continue
            if isinstance(v, str):
                v = " ".join(v.split())
            comps.append(refval(c, v, units=(units or {}).get(c)))
        assert key not in ents, key
        ents[key] = comps
    return ents

def hdr(src, what):
    return (f"# Allsides reference table: {what}.\n"
            f"# Extracted from stories/allsides/world/{src} (zhafen/stories); see README.md.\n\n")

write("archetypes.yaml", hdr("magic/archetypes.xlsx", "magic archetypes"),
      table(SRC/"magic/archetypes.xlsx", "magic archetype", "archetype"))
spells = {}
for d in sorted((SRC/"magic").glob("*/spells.xlsx")):
    arch = d.parent.name
    spells.update(table(d, "spell", f"spell_{arch}", archetype=f"allsides_archetype_{slug(arch.replace('_',' '))}"))
write("spells.yaml", hdr("magic/*/spells.xlsx", "spells, per magic archetype"), spells)
write("creatures.yaml", hdr("creatures/creatures.xlsx", "creatures (species)"),
      table(SRC/"creatures/creatures.xlsx", "creature", "creature"))
write("events.yaml", hdr("events.xlsx", "event types (kinds of event that can happen)"),
      table(SRC/"events.xlsx", "event type", "event_type"))
write("historical_events.yaml", hdr("historical_events.xlsx", "historical events"),
      table(SRC/"historical_events.xlsx", "historical event", "historical_event",
            units={"Start": "years", "End": "years"}))
write("artifacts.yaml", hdr("artifacts/artifacts.xlsx", "magical artifacts"),
      table(SRC/"artifacts/artifacts.xlsx", "artifact", "artifact"))
write("secrets.yaml", hdr("secrets.xlsx", "world secrets"),
      table(SRC/"secrets.xlsx", "secret", "secret"))
write("languages.yaml", hdr("languages/languages.xlsx", "constructed languages (name-generator parameters)"),
      table(SRC/"languages/languages.xlsx", "language", "language", skip_cols=("Phonemes Dir",)))
nodes = table(SRC/"settings/nodes.xlsx", "node", "node")
zones = table(SRC/"settings/Lightblood/zones.xlsx", "zone", "zone")
for k, v in zones.items():
    v.insert(2, {"parent": "allsides_node_lightblood"})
nodes.update(zones)
write("settings.yaml", hdr("settings/nodes.xlsx and settings/Lightblood/zones.xlsx", "nodes and their zones"), nodes)

# magic.ipynb's characteristic energies (printed output) and physics.py's specific heats.
energies = [
    ("swinging a sword", "7.3e+03", "kinetic_energy(2 lb, 60 mph)"),
    ("person traveling at 60 mph", "5e+04", "kinetic_energy(70 kg, 60 mph)"),
    ("shooting a bullet", "4e+03", "kinetic_energy(0.007 kg, 1700 mph)"),
    ("rough estimate of energy to heat a body to 400 degrees", "1.1e+08",
     "thermal_energy(70 kg, 400 F) - thermal_energy(70 kg, 70 F)"),
    ("good estimate of energy to heat a body to 400 degrees", "1.3e+08",
     "temp_change_to_energy(70 kg, 400 F, 70 F, water)"),
    ("energy to create a bodys worth of mass", "6.3e+18", "mass_energy(70 kg)"),
]
ref = {}
for q, t, m in energies:
    ref[f"allsides_energy_{slug(q)}"] = [
        desc(q[0].upper()+q[1:], f"a characteristic energy of magic output, {t} J."),
        {"object": {"type": "characteristic energy"}},
        {"reference_value": {"quantity": q, "text": f"{t} J", "value": float(t), "units": "J",
                             "method": f"physics.{m}" + ("; kinetic_energy is m v^2 as written in physics.py (no factor 1/2)" if m.startswith("kinetic") else "")}},
    ]
for medium, c in (("air", 1.012), ("water", 4.1813)):
    ref[f"allsides_specific_heat_{medium}"] = [
        desc(f"Specific heat capacity of {medium}", f"{c} J/g/K, as used by physics.temp_change_to_energy."),
        {"object": {"type": "material constant"}},
        {"reference_value": {"quantity": f"specific heat capacity of {medium}", "text": str(c),
                             "value": c, "units": "J / g / K"}},
    ]
write("magic_reference_values.yaml",
      hdr("magic/magic.ipynb (printed output) and magic/physics.py", "characteristic magic energies and specific heats"), ref)
