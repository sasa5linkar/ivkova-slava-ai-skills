# Lecture Flow

1. Show `AGENTS.md` and explain that the agent has rules, not only a chat prompt.
2. Open `data/index/work-overview.md` and show the prepared counts.
3. Run an analysis prompt over `data/reader/segments.cyr.jsonl`.
4. Run a linguistics prompt over `data/stats/lemma-frequency.csv`.
5. Run an entity prompt over `data/nel/entity-registry.json`.
6. Run a map prompt over `data/geo/locations-review.tsv`.
7. End with the verifier prompt to show why evidence and review matter.

Keep optional NEL (`sr_nel_all`) out of the live path unless the audience specifically asks how Wikidata suggestions are produced.
