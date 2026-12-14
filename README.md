# HarborFlow – Kundenprojekt 03 (HF-V1)

Exception Management für Transportaufträge. Eigenständiges Produkt-Repo, entwickelt mit der Software Factory von Team 3 (PepeGroup), Termine 9–12.

- `data/` – Kundendaten und Referenz `public_expected_HF_V1.json`, **unverändert** (Prüfsummen in `data/SHA256SUMS.json`).
- `docs/` – Kundenbriefing, API-Vertrag v1.0.
- `app/` – HTTP-API (FastAPI) und Geschäftsregeln HF-V1.
- `tests/` – eigene Abnahme- und Negativtests (pytest).

Das Produkt läuft offline und deterministisch, ohne LLM und ohne Factory.

## Daten prüfen

```bash
python3 -c "import json,hashlib,pathlib;s=json.load(open('data/SHA256SUMS.json'));print(all(hashlib.sha256(pathlib.Path('data',f).read_bytes()).hexdigest()==v['sha256'] for f,v in s.items()))"
```
