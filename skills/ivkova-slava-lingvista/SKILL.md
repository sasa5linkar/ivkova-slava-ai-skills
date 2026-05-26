---
name: ivkova-slava-lingvista
description: Linguistic analysis skill for Ivkova slava using prepared POS, lemma, token, sentence and frequency files. Use when asked about lemmas, POS distribution, word frequency, dialect forms, collocations, style, or Serbian linguistic evidence in the ELTeC Level2 annotations.
---

# Ivkova Slava Lingvista

## Quick Start

1. Read `data/stats/lemma-frequency.csv`, `data/stats/pos-frequency.csv`, or `data/stats/top-collocations.csv`.
2. For examples, use `data/linguistic/tokens.jsonl` and `data/linguistic/sentences.jsonl`.
3. Cite sentence IDs and segment IDs when interpreting examples.

## Use The Existing Annotations

The Level2 source already contains `pos` and `lemma` attributes. Do not rerun lemmatization unless the user asks for a comparison.

## Serbian Text Handling

- Do not announce PowerShell mojibake as an issue by default.
- Inspect JSONL/CSV/Markdown with explicit UTF-8 readers.
- Avoid direct Serbian literals in PowerShell here-strings; use Unicode escapes in quick checks.

## Output Guidance

- Explain statistics in literary terms, not only as raw counts.
- Note that historical/dialectal Serbian can make automatic lemmatization imperfect.
- Treat frequency results as prompts for reading, not as final interpretation.
- When showing lists, include form/lemma/POS where useful.
