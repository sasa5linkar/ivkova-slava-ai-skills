---
name: ivkova-slava-lingvista
description: Linguistic analysis skill for Ivkova slava using prepared POS, lemma, token, sentence, morphology and frequency files. Use when asked about lemmas, POS distribution, word frequency, dialect forms, collocations, style, morphology, padež, rod, broj, lice, vreme, or Serbian linguistic evidence in the ELTeC Level2 annotations.
---

# Ivkova Slava Lingvista

## Quick Start

1. Read `data/stats/lemma-frequency.csv`, `data/stats/pos-frequency.csv`, or `data/stats/top-collocations.csv`.
2. For examples, use `data/linguistic/tokens.jsonl` and `data/linguistic/sentences.jsonl`.
3. For morphology beyond lemma/POS, use `data/morphology/token-morphology.jsonl`.
4. Cite sentence IDs, segment IDs, and token IDs when interpreting examples.

## Use The Existing Annotations

The Level2 source already contains `pos` and `lemma` attributes. Do not rerun lemmatization unless the user asks for a comparison.

## Use The Unitex Morphology Layer

- Use `data/morphology/token-morphology.jsonl` for cases, gender, number, person, tense, inflection and ambiguous readings.
- Use `data/morphology/unitex-candidates.jsonl` when comparing all Unitex candidates for a surface form.
- Report `selection_method`, `confidence`, and `review_reason` when a form is ambiguous, unknown, low confidence, or backed by `eltec_fallback`.
- Do not rerun Unitex during a live demo unless the user explicitly asks for regeneration.

## Serbian Text Handling

- Do not announce PowerShell mojibake as an issue by default.
- Inspect JSONL/CSV/Markdown with explicit UTF-8 readers.
- Avoid direct Serbian literals in PowerShell here-strings; use Unicode escapes in quick checks.

## Output Guidance

- Explain statistics in literary terms, not only as raw counts.
- Note that historical/dialectal Serbian can make automatic lemmatization imperfect.
- Treat frequency results as prompts for reading, not as final interpretation.
- When showing lists, include form/lemma/POS where useful.
