"""
Auszug 2 — Idempotenz: Doppelklick und Wiederholung nach Verbindungsabbruch buchen nichts doppelt

Problem
    Im Laden ist das Netz nicht immer zuverlässig: Die Antwort geht verloren, der Verkäufer klickt noch einmal,
    der Browser wiederholt den Request, oder zwei Kassen-Tabs senden denselben Beleg. Ohne Schutz entstünde ein
    doppelter Verkauf, eine doppelte Lieferung, eine doppelte Kassenbewegung.

Lösung (zwei Ebenen)
    1. Der Browser erzeugt pro Vorgang einen `client_key` und sendet ihn bei jedem Wiederholungsversuch mit.
    2. Server: `op_seen` / `op_done` merken sich (Benutzer, Art des Vorgangs, Schlüssel) → Ergebnis des ersten
       Aufrufs; ein Wiederholungsversuch bekommt dieselbe Antwort statt einer zweiten Buchung. Ein
       „Fingerabdruck“ der Daten (`body_print`) fängt den Fall ab, dass derselbe Schlüssel mit anderen Daten
       kommt (dann HTTP 409 statt eines scheinbaren Erfolgs ohne Buchung).
    3. Für Verkäufe zusätzlich in der Datenbank: eindeutiger Index auf `sales.client_key`
       (CREATE UNIQUE INDEX idx_sales_client_key ON sales(client_key) WHERE client_key != ''), damit auch ein
       Neustart des Servers oder mehrere Prozesse keinen zweiten Verkauf zulassen.

Warum interessant
    Kleine, gut testbare Mechanik ohne externe Infrastruktur: Der Eintrag wird im selben Event-Loop-Schritt
    geprüft und geschrieben (kein `await` dazwischen) — so können auch zwei gleichzeitige identische Requests
    nicht beide durch. Einträge verfallen nach zwei Stunden.

Auszug — allein nicht lauffähig (Teil der Funktion create_app() in web/erp_web/server.py; Datenbank,
Sitzung und Schemas fehlen). Meldungstexte der Oberfläche sind Ukrainisch und unverändert.
Original: web/erp_web/server.py  (op_seen, op_done, body_print und die Routen goods-accept, return, checkout)
"""
import json
import time

from fastapi import HTTPException


def create_app(db):  # (Auszug — nur die für das Thema relevanten Teile)

    # Wiederholung eines Requests, der schon gebucht wurde (Antwort verloren, noch einmal geklickt): dieselbe
    # Antwort statt eines zweiten Eintrags. Prüfung und Eintrag laufen im Event-Loop ohne await dazwischen,
    # daher können auch zwei gleichzeitige identische Requests nicht doppelt buchen
    done_ops: dict[str, tuple[float, dict, tuple | None]] = {}

    def op_seen(svc: Services, kind: str, key: str, fp: tuple | None = None) -> dict | None:
        """Wiederholung desselben Requests (Antwort ging verloren) — Ergebnis des ersten. fp — Fingerabdruck der
        Request-Daten: derselbe Schlüssel mit anderem Betrag / Geschäftspartner ist kein „Erfolg“ ohne Buchung,
        sondern eine Ablehnung (der Bildschirm würde etwas anderes zeigen als gespeichert wurde)."""
        if not key:
            return None
        now = time.monotonic()
        for k in [k for k, (t, _r, _f) in done_ops.items() if now - t > 7200]:    # nach 2 Stunden vergessen
            done_ops.pop(k, None)
        hit = done_ops.get(f"{svc.user.id}:{kind}:{key}")
        if hit and fp is not None and hit[2] is not None and hit[2] != fp:
            raise HTTPException(409, "Цю операцію вже проведено з іншими даними — оновіть сторінку й перевірте, що записано.")
        return hit[1] if hit else None

    def op_done(svc: Services, kind: str, key: str, result: dict, fp: tuple | None = None) -> None:
        if key:
            done_ops[f"{svc.user.id}:{kind}:{key}"] = (time.monotonic(), result, fp)

    def body_print(body) -> tuple:
        """Fingerabdruck des ganzen Requests (ohne den Schlüssel) für op_seen: Dokument mit vielen Zeilen."""
        return (json.dumps(body.model_dump(exclude={"client_key"}), sort_keys=True, ensure_ascii=False, default=str),)

    # --- Route 1: Wareneingang (mehrstufig, in einer Transaktion) ------------------------------------------------
    @app.post("/api/catalog/accept")
    async def catalog_accept(body: AcceptGoodsIn, request: Request):
        svc = area(request, "purchases")
        require_supplier(body.supplier)
        fp = body_print(body)
        if (seen := op_seen(svc, "goods-accept", body.client_key, fp)) is not None:
            return seen                          # Antwort verloren — zweite Lieferung (Bestand, Schuld, Zahlung) entsteht nicht
        with db.transaction():
            res = svc.catalog.accept_goods(body.store_id, [ln.model_dump() for ln in body.lines], body.currency,
                                           svc.settings.current_rate(), body.supplier, body.on_credit, body.note)
            ...                                  # Lieferantenzahlung, Verknüpfung mit der Bestellung
        op_done(svc, "goods-accept", body.client_key, res, fp)
        return res

    # --- Route 2: Teilretoure (Schlüssel enthält die Beleg-Nummer) --------------------------------------------------
    @app.post("/api/sales/{sale_id}/return")
    async def partial_return(sale_id: int, body: PartialReturnIn, request: Request, code: str = ""):
        svc = session(request)
        key = f"{sale_id}:{body.client_key}" if body.client_key else ""
        if (seen := op_seen(svc, "return", key)) is not None:      # Antwort verloren, noch einmal geklickt — dieselbe Retoure
            return seen
        rid = svc.sales.partial_return(sale_id, [ReturnLine(x.kind, x.line_id, x.qty) for x in body.lines],
                                       body.refund_method, body.reason, code)
        op_done(svc, "return", key, {"id": rid})
        ...                                      # Storno-Fiskalbeleg, Warnung bei Barerstattung für einen früheren Tag
        return {"id": rid}

    # --- Route 3: Verkauf — zusätzlich durch einen eindeutigen Index in der Datenbank abgesichert --------------------
    @app.post("/api/sales/checkout")
    async def checkout(body: CheckoutIn, request: Request):
        svc = session(request)
        # derselbe Beleg ein zweites Mal (Verbindung weg, Kassen-Tab gewechselt) — Antwort des ersten, kein zweiter Verkauf
        sale_id = db.scalar("SELECT id FROM sales WHERE client_key = ?", (body.client_key,)) if body.client_key else None
        if sale_id is None:
            ...                                  # Prüfungen (Kurs, Fiskalregeln, Geschenkgutscheine)
            sale_id = svc.sales.checkout(body.store_id, ...)    # inkl. client_key=body.client_key
        sale = svc.sales.sale_details(sale_id)["sale"]
        ...                                      # Fiskalbeleg abwarten (nicht länger als FISCAL_WAIT)
        return {"id": sale_id, "change_uah": sale["change_uah"]}
