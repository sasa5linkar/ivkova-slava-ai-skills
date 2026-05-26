---
name: ivkova-slava-ner-nel
description: Named entity and entity linking skill for Ivkova slava. Use when asked about NER mentions, people, roles, locations, organizations, events, name variants, local entity registry, Wikidata suggestions, NEL review, or the difference between ELTeC rs annotations and linked entities.
---

# Ivkova Slava NER NEL

## Quick Start

1. Use `data/linguistic/entities.jsonl` for raw ELTeC `rs type` mentions.
2. Use `data/nel/entity-registry.json` for grouped local entities and variants.
3. Use `data/nel/entity-segments.json` to answer "where is this entity mentioned" questions.
4. Use `data/nel/wikidata-links.jsonl` only if it exists; those links are suggestions.
5. Treat `data/geo/locations-review.tsv` as the review surface for location entities.

## Entity Policy

- NER means a mention was marked in the text.
- NEL means a mention is linked to a canonical entity or Wikidata QID.
- The Level2 file has NER-like `rs type` annotations but little explicit body-level Wikidata linking.
- `te-sla/sr_nel_all` output is optional and must be reviewed.

## Response Rules

- Report entity type, variants, counts and evidence.
- For segment lookup, use canonical registry IDs such as `pers-ивко`, not wildcard text search.
- Mark links as `confirmed`, `suggested`, `needs_review`, or `not_linked`.
- Do not present a suggested Wikidata QID as certain without review evidence.
- Do not preface routine answers with warnings about PowerShell encoding. Use UTF-8 file reads silently unless an actual file corruption is found.
