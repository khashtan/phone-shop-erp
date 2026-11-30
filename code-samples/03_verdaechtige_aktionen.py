"""
Auszug 3 — „Verdächtige Aktionen“: Kontrollregeln mit Stufen gegen Missbrauch durch Mitarbeiter

Problem
    Mitarbeiter dürfen im Alltag vieles (stornieren, Preise ändern, Reparaturen herausgeben), der Inhaber ist
    aber nicht im Laden. Typische Betrugsmuster sind schwer zu sehen: Ein Beleg von gestern wird „storniert“ und
    das Bargeld kommt aus der heutigen Kasse (die IMEI auf dem Beleg kennt jeder, der ihn gesehen hat); der
    Preis wird gesenkt, damit die „Rabatt“-Spur in der Abrechnung fehlt; eine Reparatur geht ohne Zahlung raus.

Lösung
    Der Audit-Service sammelt NUR LESEND aus vorhandenen Daten (schreibt nichts Neues) Ereignisse nach Regeln.
    Jede Regel liefert Ereignisse mit einer Stufe: hoch (rot, sieht nach Diebstahl / Änderung der Historie aus),
    mittel (prüfenswert), niedrig (zur Kenntnis). `level_of` bestimmt die Stufe aus der Basisstufe der Art und
    dem Betrag; eine Regel darf die Stufe selbst festlegen (`lvl=`), wenn der Kontext eindeutig ist. Ab einer
    einstellbaren Stufe geht ein Ereignis zusätzlich per Telegram an den Inhaber. Aktionen des Inhabers selbst
    werden bei den meisten Regeln nicht gemeldet.

Gezeigt werden: die Stufen-Logik (`BASE_LEVEL`, `level_of`), die Hilfsfunktion `cancel_cash_uah` (wie viel
Bargeld bei einer Stornierung wirklich aus der Kasse ging) und drei Regeln: Storno eines Belegs von einem
früheren Tag mit Bargeldrückgabe, Preissenkung durch Nicht-Inhaber, kostenlos herausgegebene Reparatur.

Auszug — allein nicht lauffähig (es fehlen Datenbank-Schicht, Service-Basisklasse und weitere ~40 Regeln).
Meldungstexte der Oberfläche sind Ukrainisch und unverändert.
Original: core/shop_erp/services/audit.py  (Konstanten, level_sum, level_of, cancel_cash_uah und Teile von
AuditService.events)
"""
from __future__ import annotations

# Stufen: rot — sieht nach Diebstahl / Änderung der Historie aus, orange — ansehen, grau — zur Kenntnis (Routine,
# nur auf Wunsch sichtbar)
LEVELS = {"high": "🔴 Дуже підозріло", "medium": "🟠 Варто перевірити", "low": "⚪ Для відома"}
BASE_LEVEL = {                                   # Basisstufe je Art des Ereignisses (Auszug)
    "pay_edit": "high", "shortage": "high", "safe_out": "high", "repair_free": "high", "repair_price": "high",
    "sale_cancel": "medium", "sale_return": "medium", "discount": "medium", "write_off": "medium",
    "cash_out": "medium", "price_cut": "medium", "edit": "low", "gift_use": "low", "gift_cancel": "high",
}
TRADEIN_MEDIUM_UAH = 30_000   # Trade-in eines Mitarbeiters: bis zu dieser Schätzung — zur Kenntnis, ab hier — prüfenswert,
TRADEIN_HIGH_UAH = 60_000     # … ab hier — sehr verdächtig (Entscheidung des Inhabers: ein Signal, keine Meldungsflut)
BIG_UAH = 20_000              # „prüfenswert“ mit so einem Betrag — schon rot
SMALL_UAH = 300               # … und mit einem kleinen Betrag — nur zur Kenntnis


def level_sum(r: dict) -> float | None:
    """Betrag des Ereignisses für die Stufe und die Meldeschwelle, ₴: der Hrywnja-Betrag der Zeile oder das
    Hrywnja-Äquivalent der Währung (Entnahme $ / €) — der größere von beiden. So versteckt sich ein Fehlbetrag
    von 1000 € bei der Schichtübergabe nicht hinter „+5 ₴“ in Hrywnja. None — es gibt keinen Betrag."""
    known = [abs(v) for v in (r.get("amount"), r.get("level_amount")) if v is not None]
    return max(known) if known else None


def level_of(r: dict) -> str:
    # Betrag in Dollar (Entnahme $) — für die Stufe das Hrywnja-Äquivalent (sonst würden 5000 $ nie rot)
    known = level_sum(r)
    kind, amount = r["kind"], known or 0
    if kind == "tradein_gap":                      # der Betrag ist hier die Spanne (Marge), kein Verlust: eine kleine Marge ist das Signal
        return "medium"
    if kind == "below_cost":                       # Telefon mit Verlust — immer rot; Zubehör — nach der Höhe des Verlusts
        return "high" if r.get("device") else "low" if amount < SMALL_UAH else "medium" if amount < 2000 else "high"
    if kind == "gift":                              # ein Kabel als Beigabe ist üblich; ein teures „Geschenk“ nicht
        return "low" if amount < 500 else "medium" if amount < 1500 else "high"
    if kind == "tradein_in":                       # normale Arbeit — zur Kenntnis; teure Schätzung — zum Inhaber
        return "low" if amount < TRADEIN_MEDIUM_UAH else "medium" if amount < TRADEIN_HIGH_UAH else "high"
    level = BASE_LEVEL.get(kind, "medium")
    if level == "medium" and amount >= BIG_UAH:
        return "high"
    if level == "medium" and known is not None and amount < SMALL_UAH:
        return "low"
    return level


def cancel_cash_uah(db, sale_id: int) -> float:
    """Wie viel Bargeld bei der Stornierung des Belegs aus der Kasse ging, ₴ ($ / € — in Hrywnja zum Kurs des
    Belegs): der Teil, der nicht auf Karte / Konto / in die Schuld geht (so rechnet cancel_refund), und das Geld
    für ein bar bezahltes Paket (eigene Kassenoperation «np_order»). Karte, Einzelunternehmer-Konto, Trade-in,
    Anzahlung und Gutschein berühren die Kasse nicht."""
    from .cash import CASHLESS_METHODS, cancel_refund
    sale = db.one("SELECT total_uah FROM sales WHERE id = ?", (sale_id,))
    if not sale:
        return 0.0
    paid = {r["method"]: r["s"] or 0 for r in db.all(
        "SELECT method, SUM(amount_uah) AS s FROM payments WHERE sale_id = ? GROUP BY method", (sale_id,))}
    refunded = db.scalar("SELECT IFNULL(SUM(total_uah), 0) FROM sale_returns WHERE sale_id = ?", (sale_id,), 0)
    due = sale["total_uah"] - refunded - sum(paid.get(m, 0) for m in ("trade_in", "deposit", "gift"))
    back = cancel_refund(db, sale_id)
    cash = max(due - sum(back.get(m, 0) for m in CASHLESS_METHODS), 0.0)
    np_cash = db.scalar("SELECT IFNULL(SUM(c.amount), 0) FROM cash_operations c JOIN np_orders o ON o.id = c.doc_id "
                        "WHERE c.doc_kind = 'np_order' AND c.kind = 'withdrawal' AND c.currency = 'UAH' AND o.sale_id = ?",
                        (sale_id,), 0)
    return money(cash + np_cash)


class AuditService(Service):  # (Auszug)

    def events(self, date_from: str, date_to: str, store_id=None, kind=None, user_id=None, level: str = "", kinds=None):
        self.require_owner("перегляду підозрілих дій")           # nur der Inhaber sieht die Auswertung
        period = (date_from, date_to)
        out: list[dict] = []

        def add(k, at, store, who, text, amount=None, ref="", lvl=None, **extra):
            """lvl — die Stufe legt die Prüfung selbst fest (z. B. einen Beleg von gestern hat ein Nicht-Inhaber
            storniert — immer rot)."""
            row = {"kind": k, "icon": KINDS[k][0], "kind_name": KINDS[k][1], "created_at": at,
                   "store_id": store, "who": who or "—", "text": text, "amount": amount, "ref": ref, **extra}
            row["level"] = lvl or level_of(row)
            row["level_uah"] = level_sum(row)        # Betrag für die Meldeschwelle (₴ oder Hrywnja-Äquivalent von $ / €)
            out.append(row)

        want = (lambda k: kind in (None, "", k) and (kinds is None or k in kinds))
        owners = {r["id"] for r in self.db.all("SELECT id FROM users WHERE role = 'owner'")}
        ...                                      # Hilfsfunktionen who(...) usw.

        # --- Regel 1: Storno eines Belegs von einem früheren Tag mit Bargeld aus der heutigen Kasse ----------------
        if want("sale_cancel"):
            # Beleg eines früheren Tages, mit Geld bezahlt (nicht Schuld / Paket), storniert von einem Nicht-Inhaber —
            # das Geld kommt aus der heutigen Kasse: So kann eine „Rückgabe“ einen Diebstahl aus der Kasse decken.
            # Gezählt wird nur Bargeld (Karte / Einzelunternehmer-Konto gehen dorthin zurück, die Kasse bleibt
            # unberührt) und ein bar bezahltes Paket. Hat ein Nicht-Inhaber ein bereits VERSANDTES Paket storniert,
            # kann das Telefon beim Kunden bleiben — ebenfalls rot
            for r in self.db.all("SELECT s.*, (SELECT o.sent_at FROM np_orders o WHERE o.sale_id = s.id "
                                 "AND o.sent_at IS NOT NULL ORDER BY o.id DESC LIMIT 1) AS np_sent "
                                 "FROM sales s WHERE s.status = 'cancelled' AND s.cancelled_at BETWEEN ? AND ?", period):
                staff = r["cancelled_by"] not in owners
                past = staff and r["created_at"][:10] < r["cancelled_at"][:10]      # Beleg ist älter als der Storno-Tag
                cash = cancel_cash_uah(self.db, r["id"]) if past else 0.0
                late = past and cash > 0.004
                # Paket kam zurück (Nova Poshta → «Повернулась», Telefone gescannt) — normaler Storno, nicht rot
                came_back = (r["cancel_reason"] or "").startswith("Нова Пошта:")
                sent = staff and bool(r["np_sent"]) and not came_back
                add("sale_cancel", r["cancelled_at"], r["store_id"], who(r["cancelled_by"]),
                    f"Чек №{r['id']} від {r['created_at'][:16]}"
                    + (f" · ⚠️ чек минулого дня, готівкою з каси {fmt_uah(cash, 0)}" if late else "")
                    + (f" · {r['cancel_reason']}" if r["cancel_reason"] else ""),
                    -r["total_uah"], f"sale:{r['id']}", lvl="high" if late or sent else None)

        # --- Regel 2: Preissenkung durch einen Nicht-Inhaber ---------------------------------------------------------
        if want("price_cut"):
            # ein Nicht-Inhaber hat den Preis eines Zubehörs im Katalog gesenkt (dann ist auch der „Rabatt“ im Beleg
            # schon vom gesenkten Preis) oder den Preis einer Kundenreparatur für die Herausgabe (der dem Kunden
            # genannte Preis ist sonst nirgends zu sehen)
            for r in self.db.all("SELECT * FROM audit_log WHERE action IN ('catalog_price', 'crepair_price', 'device_price') "
                                 "AND created_at BETWEEN ? AND ?", period):
                d = journal_data(r["details"])
                if not d or r["user_id"] in owners or not (d.get("old") or 0) > (d.get("new") or 0) + 0.004:
                    continue                         # Inhaber oder keine Senkung — keine Auffälligkeit
                if r["action"] == "crepair_price" and (d.get("new") or 0) < 0.005 and not_repaired(d.get("ref") or ""):
                    continue                         # Service hat nicht repariert: den Preis 0 verlangt das Programm selbst
                cut = money(d["old"] - d["new"])
                add("price_cut", r["created_at"], d.get("store_id"), who(r["user_id"]) or r["username"], d["text"],
                    -cut, d.get("ref") or "", lvl="high" if cut >= BIG_UAH else "medium")

        # --- Regel 3: Reparatur kostenlos herausgegeben ------------------------------------------------------------------
        if want("repair_free"):
            from .service_center import repeat_of
            # ohne Beleg an den Kunden herausgegeben: Garantie auf ein von uns verkauftes Telefon oder der Service hat
            # nicht repariert — zur Kenntnis; wiederholte Reparatur derselben IMEI — prüfenswert; sonst hätte der
            # Kunde zahlen müssen — rot
            for r in self.db.all("SELECT c.*, o.status AS order_status FROM client_repairs c LEFT JOIN repair_orders o "
                                 "ON o.id = c.order_id WHERE c.stage = 'issued' AND c.sale_id IS NULL "
                                 "AND c.issued_at BETWEEN ? AND ?", period):
                text, lvl = f"Ремонт клієнта №{r['id']}: {r['model']} — видано без чека", None
                sold = self._store_warranty(r["imei"], r["created_at"])
                prev = None if sold or r["order_status"] == "cancelled" else \
                    repeat_of(self.db, r["imei"], r["created_at"], exclude_client_repair=r["id"])
                if sold:
                    text, lvl = text + f" · гарантія магазину (продано чеком №{sold['id']} від {sold['created_at'][:10]})", "low"
                elif r["order_status"] == "cancelled":
                    text, lvl = text + f" · сервіс не ремонтував (ремонт №{r['order_id']} скасовано)", "low"
                elif prev:
                    text, lvl = text + f" · повторний ремонт (гарантія ремонту №{prev['id']})", "medium"
                add("repair_free", r["issued_at"], r["store_id"], who(r["issued_by"]), text, ref=f"crepair:{r['id']}", lvl=lvl)
        ...
        return out
