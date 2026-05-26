---
name: ivkova-slava-mapa
description: Mapping and spatial reading skill for Ivkova slava. Use when asked to create a map of the work, identify locations, connect places with scenes and characters, build a narrative itinerary, produce map points or GeoJSON, or explain real geographic locations versus literary spaces.
---

# Ivkova Slava Mapa

## Quick Start

1. Read `data/geo/locations-review.tsv` for location candidates and statuses.
2. Read `data/geo/map-points.json` or `data/geo/map-points.geojson` for confirmed coordinates.
3. Read `data/geo/literary-spaces.json` for local spaces such as house, yard, church, street or tavern.
4. Use `data/reader/segments.cyr.jsonl` for scene evidence.

## Map Types

- Geographic map: only confirmed real-world locations with coordinates.
- Reference-point map: broader regions and rivers with representative coordinates, marked `confirmed_reference_point`.
- Literary space map: places inside the world of the work, even when they have no coordinates.
- Review map: remaining candidates, rejected false positives and ambiguous items that show why human checking matters.

## Output Rules

- Do not assign coordinates to local spaces without evidence.
- Include status for every location: `confirmed`, `confirmed_reference_point`, `local_space`, `needs_review`, or `rejected`.
- Use `resolved_label` when the ELTeC lemma is too vague, for example `Кула` -> `Ћеле-кула`.
- Explain that river/region coordinates are display reference points, not exact scene coordinates.
- For lecture demos, prefer a compact table plus a short narrative itinerary.
- Read `locations-review.tsv` as UTF-8-SIG; ignore PowerShell mojibake previews.
