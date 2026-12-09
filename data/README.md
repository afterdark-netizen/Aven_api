# AVEN training data

This folder contains training text used for AVEN model experiments.

## Before adding material

- Use text you wrote yourself, public-domain material, or material whose licence explicitly permits this use.
- Keep a source record for every external collection: title, author/owner, source URL, licence, retrieval date, and any attribution requirements.
- Do not include private messages, personal records, credentials, confidential business documents, or data collected without permission.
- Do not assume that publicly viewable text is automatically licensed for model training.
- Remove personal information and review samples for quality, duplication, spam, and unsafe instructions.
- Keep large datasets out of Git. Store them in private, access-controlled storage and record a checksum.

## Audit a corpus

From the repository root:

```bash
python -m aven_engine.audit_data --data data/your_corpus.txt
```

The audit reports size, approximate word count, non-empty lines, unique characters, repeated lines, unexpected control characters, and a SHA-256 checksum. It cannot determine copyright status, factual accuracy, or whether content is safe. A human must review source permissions and content.

The starter file `aven_seed.txt` is a small educational experiment, not a sufficient general-purpose training corpus.
