"""
Auszug 1 — Gleitender Durchschnittspreis bei Stornierung einer Lieferung

Problem
    Zubehör (Gläser, Hüllen, Kabel) wird als Mengenartikel geführt; der Einstandspreis ist ein gleitender
    Durchschnitt über alle Lieferungen (inkl. Versandkosten). Wird eine Lieferung storniert, NACHDEM von dem
    Artikel schon verkauft, zurückgegeben oder umgelagert wurde, darf der Durchschnitt nicht einfach
    „zurückgerechnet“ werden: Verkäufe haben ihren Einstandspreis bereits gebucht, Retouren kommen zum
    ursprünglichen Preis zurück, und ein Rundungsfehler würde sich bei jeder Stornierung aufsummieren.

Lösung
    `_avg_without` spielt die Bewegungen des Artikels ab der letzten gültigen Lieferung (mit gespeichertem
    „Durchschnitt davor“, `cost_before`) noch einmal ab — „als hätte es die Lieferung nie gegeben“. Parallel
    wird der Wert des Restbestands mit exakten Brüchen (`Fraction`) mitgeführt und als Plausibilitätsprüfung
    gegen den abgespielten Durchschnitt verwendet. Fehlt der Anker (alte Zeilen, Excel-Bewertung), gibt es
    einen Rückfall auf die einfache Formel „Bestandswert minus diese Lieferung minus ihre Versandkosten“.

Warum interessant
    Genaues Geld-Rechnen mit Randfällen (Retouren, Inventur, Umlagerung, zuvor stornierte Lieferungen), eine
    Plausibilitätsgrenze gegen Tippfehler und ein definierter Rückfallpfad — abgesichert durch Szenario-Tests
    (siehe 04_test_beispiel.py).

Auszug — allein nicht lauffähig (es fehlen Datenbank-Schicht, Hilfsfunktionen und die übrigen Services).
Original: core/shop_erp/services/catalog.py  (CatalogService.return_stock, ._avg_without und der
Aufrufer in .cancel_receipt; Meldungstexte der Oberfläche sind Ukrainisch und unverändert)
"""
from fractions import Fraction


class CatalogService:  # (Auszug)

    def return_stock(self, item_id: int, store_id: int, qty: int, cost_uah: float, ref_id: int | None = None,
                     note: str = "") -> int:
        """Rückgabe von Verkauftem in den Bestand (Storno eines Belegs, Teilretoure), in einer Transaktion:
        wie ein Wareneingang — die Stücke kommen zu dem Einstandspreis zurück, mit dem sie gegangen sind, und
        mischen sich in den Durchschnitt (sonst blieben 10 Stk. à 1000 nach dem Eingang von 1 Stk. à 100
        bei 100 stehen)."""
        cost = money(cost_uah or 0)
        old = self.db.scalar("SELECT cost_uah FROM catalog_items WHERE id = ?", (item_id,))
        if old is not None and qty > 0:
            total = int(self.db.scalar("SELECT IFNULL(SUM(qty), 0) FROM item_stock WHERE item_id = ?", (item_id,)) or 0)
            avg = money((old * total + cost * qty) / (total + qty))
            self.db.execute("UPDATE catalog_items SET cost_uah = ?, updated_at = ? WHERE id = ?", (avg, now_str(), item_id))
        return self.change_stock(item_id, store_id, qty, "sale_cancel", cost, ref_id=ref_id, note=note)

    def _avg_without(self, item: dict, its: list[dict], total: int, per_unit: Fraction) -> float:
        """Durchschnitt des Artikels, als hätte es die Lieferung (ihre Zeilen `its`) nie gegeben. Exakt per
        Wiedergabe: Ab der letzten gültigen Lieferung mit bekanntem „Durchschnitt davor“ (cost_before) wird die
        Bewegung des Artikels ohne diese Lieferung und ohne stornierte Lieferungen neu durchlaufen. Eingänge
        (mit Versand) und Retouren mischen den Durchschnitt, Verkauf / Abschreibung / Inventur / Umlagerung
        ändern nur die Menge. Parallel wird der Wert des Restbestands mit dem bereits gebuchten Einstandspreis
        des Verkauften geführt (damit Verkauftes nach der Lieferung nicht doppelt zählt) und verwendet, wenn
        er plausibel ist. Klappt das nicht (Zeilen vor v77, Bewertung aus Excel), gilt der Bestandswert: minus
        diese Lieferung und ihr Versand."""
        item_id, first = item["id"], its[0]["id"]
        mine = {ln["id"] for ln in its}
        left = total - sum(ln["qty"] for ln in its)
        anchor = self.db.one("SELECT id, cost_before FROM item_moves WHERE item_id = ? AND kind = 'receipt' AND qty > 0 "
                             "AND cancelled_at IS NULL AND cost_before IS NOT NULL AND id <= ? ORDER BY id DESC LIMIT 1",
                             (item_id, first))
        if anchor is not None:
            moves = self.db.all("SELECT * FROM item_moves WHERE item_id = ? AND id >= ? ORDER BY id", (item_id, anchor["id"]))
            dropped = {m["id"] for m in moves if m["kind"] == "receipt" and m["qty"] > 0 and m["cancelled_at"]}
            level = total - sum(m["qty"] for m in moves)          # Bestand im Netz vor der Anker-Lieferung
            avg, sold, ok = anchor["cost_before"], {}, True
            # Restwert: Verkauf / Abschreibung haben den Einstandspreis schon gebucht (zum damaligen Durchschnitt,
            # inkl. dieser Lieferung) — genau diesen nehmen wir heraus, eine Retoure bringt ihn zurück; sonst
            # würde Verkauftes nach der Lieferung doppelt zählen (im Verkauf und im Restbestand): zusammen
            # „Verkauftes + Rest“ = Einkäufe ohne diese Lieferung
            val = Fraction(str(avg)) * max(level, 0)
            for m in moves:
                q = m["qty"]
                if m["id"] in mine or m["id"] in dropped or (m["kind"] == "receipt" and m["reverse_of"] in dropped):
                    continue                                    # diese Lieferung und stornierte gab es „nie“
                add = None
                booked = Fraction(str(m["cost_uah"] or 0)) * q
                if m["kind"] == "receipt" and q > 0:
                    add = Fraction(str(m["cost_uah"])) * q + Fraction(str(m["ship_uah"] or 0))
                    val += add
                elif m["kind"] == "receipt" and m["cost_before"] is not None:
                    ok = False                                  # ältere Lieferung mit Neuberechnung storniert — nicht rekonstruierbar
                    break
                elif m["kind"] == "sale_cancel" and q > 0:      # Retoure — zu dem Einstandspreis, mit dem es ging
                    add = Fraction(str(sold.get(m["ref_id"], m["cost_uah"]))) * q
                    val += booked
                elif m["kind"] in ("sale", "write_off"):
                    if m["kind"] == "sale":                     # ohne die Lieferung gab es keinen Rest — wie im Verkauf gebucht
                        sold[m["ref_id"]] = avg if level > 0 else m["cost_uah"]
                    val += booked
                else:                                           # Inventur, Umlagerung — zum Durchschnitt ohne die Lieferung
                    val += Fraction(str(avg)) * q
                if add is not None:
                    base = max(level, 0)
                    avg = money(float((Fraction(str(avg)) * base + add) / (base + q)))
                level += q
            if ok and level == left:
                if left > 0:
                    by_value = money(float(val / left))
                    # Tausender-Tippfehler: Verkauftes hat schon mehr „aufgezehrt“, als da ist — dann der Durchschnitt
                    # wie ohne Lieferung
                    if avg <= 0 or avg / 2 <= by_value <= avg * 2:
                        return max(0.0, by_value)
                return max(0.0, avg)
        if left > 0:                                            # Rückfall: Bestandswert minus Lieferung minus Versand
            ship = sum((Fraction(str(ln["ship_uah"])) if ln["ship_uah"] else per_unit * ln["qty"]) for ln in its)
            value = (Fraction(str(item["cost_uah"])) * total
                     - sum(Fraction(str(ln["cost_uah"])) * ln["qty"] for ln in its) - ship)
            return max(0.0, money(float(value / left)))
        # nichts mehr übrig — Preis der letzten gültigen Lieferung (für einen später gefundenen Artikel)
        other = self.db.one("SELECT cost_uah, ship_uah, qty FROM item_moves WHERE item_id = ? AND kind = 'receipt' AND qty > 0 "
                            f"AND cancelled_at IS NULL AND id NOT IN ({','.join('?' * len(mine))}) ORDER BY id DESC LIMIT 1",
                            (item_id, *mine))
        return money(other["cost_uah"] + (other["ship_uah"] or 0) / other["qty"]) if other else item["cost_uah"]

    def cancel_receipt(self, doc_id: int, reason: str) -> dict:  # (Auszug — nur der Kern der Schleife)
        """Lieferung als Ganzes stornieren: Ware verlässt den Bestand (Einstandspreis wird neu berechnet), die
        Lieferantenschuld entfällt, sofort bezahltes Geld geht in dieselbe Kasse / denselben Tresor zurück."""
        ...
        with self.db.transaction():
            for item_id, its in by_item.items():       # derselbe Artikel in mehreren Zeilen — eine Stornierung pro Artikel
                item = self._goods(item_id)
                last = its[-1]["id"]
                total = int(self.db.scalar("SELECT IFNULL(SUM(qty), 0) FROM item_stock WHERE item_id = ?", (item_id,)) or 0)
                # der Durchschnitt gilt immer ohne diese Lieferung und ihren Versand, auch wenn danach schon verkauft wurde
                avg = self._avg_without(item, its, total, per_unit)
                reversed_from = item["cost_uah"]
                self.db.update("catalog_items", item_id, {"cost_uah": avg, "updated_at": now_str()})
                # die „Durchschnitte davor“ späterer Lieferungen sind jetzt veraltet
                self.db.execute("UPDATE item_moves SET cost_before = NULL WHERE item_id = ? AND id > ? "
                                "AND kind = 'receipt' AND qty > 0", (item_id, last))
                for ln in its:
                    back = self.change_stock(item_id, doc["store_id"], -ln["qty"], "receipt", ln["cost_uah"], note=text)
                    self.db.update("item_moves", back, {"reverse_of": ln["id"], "cost_before": reversed_from})
                    self.db.update("item_moves", ln["id"], {"cancelled_at": ts, "cancelled_by": self.user.id,
                                                            "cancel_reason": reason})
            ...
