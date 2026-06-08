# Ivkova Slava Agent Guide

This repository turns the ELTeC Level2 TEI edition of Stevan Sremac's `Ivkova slava` into a Codex-friendly working pack.

## First Files To Read

1. `data/index/work-overview.md` for counts and orientation.
2. `data/reader/segments.cyr.jsonl` for grounded text answers.
3. `data/linguistic/entities.jsonl` for NER mentions.
4. `data/nel/entity-registry.json` for local entity grouping.
5. `data/nel/entity-segments.json` for "find all segments where entity X appears".
6. `data/geo/locations-review.tsv` and `data/geo/map-points.json` for map tasks.
7. `data/sentiment/srbsentiwordnet_a7.csv` for SerbianSentiWordNET A7 synset sentiment scores.
8. `data/morphology/token-morphology.jsonl`, `data/morphology/unitex-candidates.jsonl`, and `data/morphology/review-audit.jsonl` for Unitex morphology.

## Grounding Rules

- Treat `source/SRP18950_StevanS_IvakovaSlava-L2.xml` as the source of truth.
- Cite evidence with segment IDs such as `SRP18950_C1_S003`; include page references when available.
- Distinguish facts in the text from interpretation.
- Treat NEL and map links as suggestions unless their status is `confirmed`.
- Treat `confirmed_reference_point` geo rows as real locations with representative map coordinates, useful for display but less precise than point locations.
- Treat `rejected` geo rows as annotation noise or non-geographic usage; do not put them on the map.
- Do not rerun optional NEL during a live demo unless the user explicitly asks for it.
- For character/entity segment lookup, use `entity-segments.json`; do not approximate with wildcard text search unless explicitly requested.
- Treat `data/sentiment/srbsentiwordnet_a7.csv` as an external sentiment lexicon, not as textual evidence from `Ivkova slava`.
- Treat Unitex morphology as a candidate layer. Use `selected` for the reviewed reading, but report `selection_method`, `confidence`, and `review_reason` for low-confidence or fallback rows.
- Treat `reviewed_fallback` as checked evidence that no usable Unitex candidate was available, not as Unitex morphology.
- Do not rerun Unitex morphology during a live demo unless the user explicitly asks for regeneration.

## Serbian Text And PowerShell

- Do not warn the user every time PowerShell displays Serbian text as mojibake. That is expected console rendering noise, not automatically a file error.
- Do not use PowerShell table output or normal console previews as evidence for Serbian text correctness.
- Read Serbian text-bearing files with Python UTF-8, JSON parsing, or CSV/TSV parsing.
- When writing quick PowerShell inline Python checks, avoid direct Cyrillic/Latin Serbian literals in the here-string; use Unicode escapes such as `"\u0418\u0432\u043a\u043e"` and `"\u0110ur\u0111ev-dan"`.
- Before reporting an encoding problem, verify the file content itself contains `\ufffd` or unexpected `?` replacement characters.

## Build Commands

Use `uv run ...` if `uv` is installed. If it is not installed, use the current Python or a local `.venv`; do not install `uv` without asking.

```powershell
python scripts\build_l2_pack.py
python scripts\build_nel_registry.py
python scripts\build_geo_index.py
python scripts\build_sentiment_scores.py
python scripts\build_unitex_morphology.py run
python -m pytest
```

Safe UTF-8 inspection pattern:

```powershell
$env:PYTHONIOENCODING='utf-8'
@'
import json
from pathlib import Path
rows = [json.loads(line) for line in Path("data/reader/segments.cyr.jsonl").read_text(encoding="utf-8").splitlines()]
needle = "\u0418\u0432\u043a\u043e"
print([row["id"] for row in rows if needle in row["text"]][:5])
'@ | python -
```

Optional NEL:

```powershell
python scripts\run_sr_nel_all.py --limit 5
```

This optional command requires the `te-sla/sr_nel_all` spaCy model to be installed in the local environment.

Unitex morphology:

```powershell
python scripts\build_unitex_morphology.py run
python scripts\build_unitex_morphology.py review-batches
python scripts\build_unitex_morphology.py apply --require-complete
```

The `run` command requires the local Unitex setup under `C:\Users\sasa5\OneDrive\Documents\Unitex`. Use `apply --require-complete` to rebuild tracked `data/morphology/` outputs from an existing `morphology_annotations.json`.
