# Kunden-Issue `HF-01`: HarborFlow Vertical Slice (`HF-V1`) & Klärungsfragen

**Kunde:** HarborFlow (`client-03`, Repo `Vanitas50/client-03-harborflow`)  
**Termin:** Termin 9 (`session-09`) · **Regelversion:** `HF-V1`  
**Quellen:** `docs/HarborFlow_Kundenbriefing_de.md`, `docs/API_CONTRACT.md`, `data/DATA_DICTIONARY.md`, `data/public_expected_HF_V1.json`

---

## 1. Fachliche Klärungsfragen an den Kunden (max. 5)

1. **Verhalten bei identischen vs. widersprüchlichen Event-Duplikaten:**  
   Zählt ein erneut eingespieltes Ereignis mit identischem `(customer_id, order_id, event_id)` und identischem Inhalt als `duplicates` (idempotent), während ein abweichender Inhalt unter derselben `event_id` als `rejected` mit Code `duplicate_conflict` zurückgewiesen wird?
2. **Behandlung von `eta = null` bei späteren Ereignissen:**  
   Wenn das zeitlich neueste Ereignis eines Auftrags `eta: null` liefert, bleibt dann die zuvor gültige `latest_eta` (bzw. `planned_delivery_at`) erhalten oder wird `latest_eta` auf `null` gesetzt?
3. **Verzögerungsgrenzen bei Express vs. Standard unter `HF-V1`:**  
   Gelten unter `HF-V1` für `standard` und `express` einheitlich die Schwellen `>= 30 min` (`warning` / `request_update`) und `>= 90 min` (`critical` / `notify_customer`), wie in `public_expected_HF_V1.json` abgebildet?
4. **Fehlercode bei Fremdkunden-Verweis in `invalid_events.jsonl`:**  
   Wird ein Ereignis, dessen `order_id` zwar bei einem anderen Kunden existiert, aber nicht bei `customer_id` des Ereignisses, als `unknown_order` zurückgewiesen (strikt kundenbezogener Schlüssel `(customer_id, order_id)`)?
5. **Persistenz-Umfang für Termin 9:**  
   Genügt für den Vertical Slice in Termin 9 ein sauber gekapselter In-Memory-Store (mit deterministischem Reset pro Lauf), bevor in Termin 10 dauerhafte Persistenz und die Browser-UI ergänzt werden?

---

## 2. Explizite Annahmen (keine heimlichen Zusatzregeln)

- **A-01 (Zeitstempel & Zeitzone):** Alle Zeitstempel werden strikt als UTC (`YYYY-MM-DDTHH:MM:SSZ`) geparst; keine lokale Serverzeit.
- **A-02 (Reihenfolge):** Der aktuelle Auftragszustand (`current_status`, `latest_eta`) richtet sich ausschließlich nach der größten `event_time`, niemals nach der Importreihenfolge. Ohne Ereignis gilt `current_status = "PLANNED"` und `latest_eta = planned_delivery_at`.
- **A-03 (Terminalstatus):** Aufträge im Zustand `DELIVERED` oder `CANCELLED` erzeugen unter `HF-V1` keine Ausnahme (`exceptions`), selbst wenn die historische Verspätung `>= 30 min` war.
- **A-04 (Sicherheitsgrenze):** `customer_id`-Filter und Verbundschlüssel `(customer_id, order_id)` gewährleisten **Datentrennung**, ersetzen aber keine produktive Authentifizierung/Autorisierung.
- **A-05 (Referenz-Priorität):** Maßgeblich für alle Erwartungswerte sind `docs/API_CONTRACT.md` und `data/public_expected_HF_V1.json`; Originaldaten unter `data/` bleiben unverändert (`data/SHA256SUMS.json`).
