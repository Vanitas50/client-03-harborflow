# ADR-001: HarborFlow Vertical Slice (`HF-V1`) & Factory-Anbindung

**Datum:** 2026-12-14 · **Status:** Beschlossen (Termin 9) · **Team:** PepeGroup (Team 3)

## Kontext
Für den dritten Kunden **HarborFlow** (`client-03`) soll ein fachlich korrekter Vertical Slice (`HF-V1`) entstehen, ohne die bestehende Software Factory zu kopieren und ohne `client-01-website` (Nordwerk) oder `client-02-quotation` (HansePack) zu verändern.

## Entscheidung
1. **Zentrale Factory-Wiederverwendung (kein Fork):**  
   `client-03` wird ausschließlich über einen Konfigurationseintrag in `src/projects.py` (`checkout_dir="client-03-harborflow"`, `default_input_files=("app/main.py",)`, `default_test_targets=("tests/test_hf_v1.py",)`) an die bestehende 8-Rollen-LangGraph-Pipeline angebunden. Der Isolations-Guard `assert_target_belongs_to_project()` schützt `client-01` und `client-02` deterministisch.
2. **Modulare Produkt-Architektur im Produkt-Repo `client-03-harborflow`:**
   - `app/service.py`: Fachkern `HarborFlowStore` (In-Memory-Bestand für Termin 9) mit strikter Validierung, Verbundschlüsseln `(customer_id, order_id)` und `(customer_id, order_id, event_id)`, UTC-Sortierung nach `event_time`, `PLANNED`-Fallback, `HF-V1`-Ausnahmelogik (`30..89 min` → `warning`/`request_update`, `>= 90 min` → `critical`/`notify_customer`, Terminalstatus `DELIVERED`/`CANCELLED` unterdrückt Ausnahmen) sowie Audit-Protokoll (`decisions`).
   - `app/main.py`: Schlanke FastAPI-Schicht gemäß `docs/API_CONTRACT.md` (`/health`, `/api/v1/import/orders`, `/api/v1/import/events`, `/api/v1/orders`, `/api/v1/exceptions`, `/api/v1/decisions`, `/api/v1/audit`).
   - `tests/test_hf_v1.py`: Unabhängige Vertrags- und Akzeptanztests gegen `data/public_expected_HF_V1.json` und `data/SHA256SUMS.json`.
3. **Datenwege:**
   - `data/harborflow_orders.csv` → Batch-JSON-Import `POST /api/v1/import/orders` → Auftragsbestand (sortiert nach `order_id`).
   - `data/carrier_events.jsonl` → Batch-JSON-Import `POST /api/v1/import/events` → Ereignisbestand (idempotent, sortiert nach `event_time`).
   - `data/invalid_events.jsonl` → Einzel-Record-Zurückweisung (`HTTP 200` + `rejected`-Liste, keine Teil-Schreibvorgänge).

## Konsequenzen
- **Positiv:** Vollständige Wiederverwendung der Factory inkl. Qualitätsgate, Tracing & Cost-Ledger; saubere Trennung zwischen Fachkern (`service.py`) und HTTP-Vertrag (`main.py`) erleichtert spätere Persistenz (T10) und `HF-V2` (T11).
- **Grenzen (Termin 9):** Keine dauerhafte Datenbank, keine Browser-UI, keine Authentifizierung (Datentrennung statt Zugriffskontrolle).
