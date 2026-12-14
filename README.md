# HarborFlow – Kundenprojekt 03 (`HF-V1`)

Exception Management für Transportaufträge (Kunden `NORD`, `ELBE`, `HANSA`). Eigenständiges Produkt-Repo, entwickelt mit der Software Factory von **Team 3 (PepeGroup)**, Termine 9–12.

- `data/` – Kundendaten (`harborflow_orders.csv`, `carrier_events.jsonl`, `invalid_events.jsonl`) und Referenz `public_expected_HF_V1.json`, **unverändert** (Prüfsummen in `data/SHA256SUMS.json`).
- `docs/` – Kundenbriefing, API-Vertrag v1.0 (`API_CONTRACT.md`), Kunden-Issue (`issue_hf01.md`, 5 Klärungsfragen & Annahmen) und Architektur-ADR (`ADR_001_vertical_slice.md`).
- `app/` – FastAPI-Anwendung (`app/main.py`), Geschäftsregeln `HF-V1` & CSV/JSONL-Loader (`app/service.py`) sowie Batch-Import-CLI (`app/importer.py`).
- `tests/` – Unabhängige Vertrags-, Abnahme- und Negativtests (`tests/test_hf_v1.py`).

Das Produkt läuft offline und deterministisch, **ohne LLM und ohne Software Factory**.

## 1. Installation & Tests (ohne Factory)

```bash
python -m pip install -r requirements.txt
python -m pytest -v
```

## 2. Lokaler Start & CSV/JSONL-Import (Vertical Slice)

```bash
# 1) API starten (Port frei wählbar)
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000

# 2) In zweitem Terminal: CSV-Aufträge & JSONL-Ereignisse importieren
python -m app.importer --base-url http://127.0.0.1:8000

# 3) Status, Ausnahmen & Health abfragen
curl -s http://127.0.0.1:8000/health
curl -s "http://127.0.0.1:8000/api/v1/orders?customer_id=NORD"
curl -s "http://127.0.0.1:8000/api/v1/exceptions?customer_id=NORD"
```

## 3. Originaldaten-Integrität prüfen (`SHA256SUMS.json`)

```bash
python -c "import json,hashlib,pathlib;s=json.load(open('data/SHA256SUMS.json'));print(all(hashlib.sha256(pathlib.Path('data',f).read_bytes()).hexdigest()==v['sha256'] for f,v in s.items()))"
```

## 4. Sicherheitsgrenze / Datentrennung (`Isolation Statement`)

`customer_id`-Filter und kundenbezogene Verbundschlüssel `(customer_id, order_id)` bzw. `(customer_id, event_id)` stellen im Lehrprojekt die **logische Datentrennung** sicher (Fremdkunden-Ereignisse werden deterministisch als `unknown_order` abgewiesen). Da keine Authentifizierung oder Identity-Provider existiert, stellt dies **keine produktive Zugriffskontrolle (Authorization)** dar; vor einem realen Produktivbetrieb wären authentifizierte Identitäten und mandantenfähige Autorisierung zwingend erforderlich.
