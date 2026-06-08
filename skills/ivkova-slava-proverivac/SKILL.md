---
name: ivkova-slava-proverivac
description: Verification skill for Ivkova slava answers. Use when asked to check claims, citations, segment IDs, POS/lemma statistics, morphology, Unitex readings, NER/NEL links, map claims, unsupported interpretations, or hallucinations against the prepared ELTeC Level2 data pack.
---

# Ivkova Slava Proverivac

## Quick Start

1. Identify each claim in the answer.
2. Check text claims in `data/reader/segments.cyr.jsonl`.
3. Check linguistic claims in `data/linguistic/` and `data/stats/`.
4. Check morphology claims in `data/morphology/token-morphology.jsonl`.
5. Check entity claims in `data/nel/entity-registry.json`.
6. Check map claims in `data/geo/locations-review.tsv`.

## Labels

- `supported`: directly grounded in prepared data.
- `reasonable_interpretation`: plausible but interpretive.
- `needs_review`: depends on NEL, geo or annotation quality.
- `unsupported`: no evidence found in the pack.

## Output Rules

- Lead with issues before summary.
- Cite the file and segment/sentence/entity ID used for checking.
- Do not fix the answer silently; explain what should change.
- Treat PowerShell mojibake as a display artifact unless UTF-8 file inspection shows replacement characters.
- For morphology, distinguish ELTeC lemma/POS evidence, Unitex candidates, and the selected reading.
- Use `data/morphology/review-audit.jsonl` to check why a reading was accepted, disambiguated, or kept as fallback.
- Mark morphology as lower confidence when `selected.source=eltec_fallback`, `confidence=reviewed_low`, or the audit reason says no Unitex candidate was available.
