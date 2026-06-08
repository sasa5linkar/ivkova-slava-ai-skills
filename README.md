# Ivkova Slava AI Skills

Demo repository for using Codex skills and prepared linguistic data with Stevan Sremac's **Ivkova slava**.

The main source is the ELTeC Level2 TEI/XML file:
`https://github.com/COST-ELTeC/ELTeC-srp/blob/master/level2/SRP18950_StevanS_IvakovaSlava-L2.xml`

Level2 already contains tokenization, sentences, POS tags, lemmas and NER-like `rs type` annotations. This repo extracts those layers into small files that agents can read quickly during a lecture.

## Contents

- `source/` original Level2 XML.
- `scripts/` build scripts for reader, linguistic, NEL and geo layers.
- `data/reader/` Markdown and JSONL reader segments.
- `data/linguistic/` tokens, sentences and entity mentions.
- `data/morphology/` Unitex morphology candidates, reviewed selected readings, and audit decisions aligned to tokens.
- `data/nel/` local entity registry and optional Wikidata suggestions.
- `data/nel/entity-segments.json` lookup from canonical entity IDs to segment IDs.
- `data/geo/` map points, location review table and literary spaces.
- `data/sentiment/` SerbianSentiWordNET A7 synset-level sentiment table.
- `data/stats/` lemma, POS, entity and collocation frequencies.
- `skills/` Codex skills for analysis, linguistics, NER/NEL, map work, character chat, teaching and verification.
- `prompts/` short demo prompts for projection.

## Build

`uv` was not available in the checked environment, so the repo is designed to work with plain Python 3.11.

```powershell
python scripts\build_l2_pack.py
python scripts\build_nel_registry.py
python scripts\build_geo_index.py
python scripts\build_sentiment_scores.py
python scripts\build_unitex_morphology.py run
python -m pytest
```

`scripts\build_unitex_morphology.py run` requires the local Unitex setup in
`C:\Users\sasa5\OneDrive\Documents\Unitex`. For demos, use the committed
`data/morphology/` files; do not rerun Unitex live unless the user explicitly
asks for regeneration.

## Encoding Note

On Windows, PowerShell may render Serbian Cyrillic/Latin output incorrectly. Treat that as console noise unless a UTF-8 file check proves replacement characters are present.

Use Python UTF-8 reads for inspection:

```powershell
$env:PYTHONIOENCODING='utf-8'
@'
from pathlib import Path
text = Path("data/reader/ivkova-slava.cyr.md").read_text(encoding="utf-8")
print("\u0418\u0432\u043a\u043e" in text)
'@ | python -
```

## Reference Notes

The skill layout follows the public Codex skill pattern: a concise `SKILL.md`, optional resources, and progressive disclosure. Similar public literary-agent examples use short role instructions plus prepared corpora rather than asking the model to ingest a whole book live. This repo uses those patterns as references, but the skills and data design are specific to `Ivkova slava` and ELTeC Level2 Serbian annotations.

Optional NEL can use `te-sla/sr_nel_all`, a spaCy Serbian NEL model with Wikidata IDs. Its output is treated as reviewable suggestions, not as source truth.
