# Sentiment Resources

`srbsentiwordnet_a7.csv` is the A7 SerbianSentiWordNET synset-level sentiment table copied from:

`E:\Github\SerbianSentiWordNET\resources\srbsentiwordnet_a7.csv`

Schema:

- `ID`: synset ID, e.g. `ENG30-03574555-n`
- `POS`: positive sentiment score
- `NEG`: negative sentiment score
- `Lemme`: comma-separated Serbian lemmas
- `Definicija`: Serbian definition or usage text
- `Vrsta`: WordNet part of speech code

Use this as an external lexicon for clause/sentence sentiment experiments. It is not evidence from the text of `Ivkova slava`; cite text evidence from `data/reader/segments.cyr.jsonl`.

Generated scoring files:

- `lemma-sentiment-a7.csv`: one row per normalized lemma literal. Scores are averaged across all A7 rows where the lemma appears.
- `sentence-sentiment.jsonl`: sentence-level scores with matched lemma details.
- `sentence-sentiment.tsv`: spreadsheet-friendly sentence scores.
- `segment-sentiment.jsonl`: reader-segment scores aggregated from sentence matches.
- `segment-sentiment.tsv`: spreadsheet-friendly segment scores.
- `sentiment-summary.json`: counts and method metadata.

Build:

```powershell
python scripts\build_sentiment_scores.py
```

Method: Cyrillic token lemmas from `data/linguistic/tokens.jsonl` are transliterated to Serbian Latin before matching against A7 `Lemme` literals. Sentence scores are token-weighted averages over matched lemmas.
