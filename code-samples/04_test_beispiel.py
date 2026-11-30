"""
Auszug 4 — Szenario-Tests für eine Geldregel (Stornierung einer Lieferung und der Einstandspreis)

Problem
    Die Regel aus 01_durchschnittspreis_storno.py hat viele Randfälle: derselbe Artikel in mehreren Zeilen, Reihenfolge
    der Stornierungen, Rundung, Versandkosten, Verkauf nach der Lieferung, Nullbestand, alte Datensätze ohne
    „Durchschnitt davor“. Jeder Fall war ein echter oder bei der Prüfung gefundener Fehler und ist als kurzes
    Szenario festgehalten: Wareneingänge und Verkäufe über dieselbe Service-Schicht wie im Betrieb, dann
    Stornierung, dann exakte Prüfung des Einstandspreises und des Bestands.

Warum interessant
    Die Tests laufen gegen eine echte In-Memory-SQLite-Datenbank (`Database(":memory:")`) mit dem vollständigen
    Schema und den Migrationen — keine Mocks. Die Erwartungswerte sind von Hand nachgerechnet und im Kommentar
    begründet. Das Projekt hat 1 245 solcher Tests (Fachlogik, API, Rechte, mehrtägige Szenarien).

Auszug — allein nicht lauffähig (setzt das private Repository mit core/shop_erp voraus).
Original: tests/test_receipt_cost_cancel.py (Auszug) und tests/test_fix_final.py (letzter Test);
Texte in ukrainischer Sprache (Artikelnamen, Stornogründe) sind Testdaten und unverändert.
"""
import sys
import unittest
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "core"), str(Path(__file__).resolve().parents[1] / "web")]

from shop_erp.db import Database  # noqa: E402
from shop_erp.services import GoodsLine, PaymentLine, Services, authenticate  # noqa: E402


class ReceiptCostCancelTest(unittest.TestCase):

    def setUp(self):
        self.db = Database(":memory:")
        self.o = Services(self.db, authenticate(self.db, "admin", "admin"))     # Inhaber mit allen Rechten
        self.o.settings.set_rate(41.25, "manual")
        self.shop = self.o.stores.list_stores()[0]["id"]

    def tearDown(self):
        self.db.close()

    def item(self, name="Чохол"):
        return self.o.catalog.save_item(None, name, "goods", None, 1000)

    def cost(self, item):
        return self.db.scalar("SELECT cost_uah FROM catalog_items WHERE id = ?", (item,))

    def receive(self, *lines):
        return self.o.catalog.receive_doc(self.shop, list(lines))

    def sell(self, item, qty=1):
        self.o.sales.checkout(self.shop, [], [PaymentLine("card", 1000 * qty)], [], 41.25,
                              goods=[GoodsLine(item, qty, 1000)])

    def with_shipping(self, lines, shipping):
        order = self.o.supplier_orders.save(None, {"kind": "accessories", "store_id": self.shop, "supplier": "S",
                                                   "currency": "UAH", "lines": [{"name": "x", "qty": 1, "price": 1}]})
        with self.db.transaction():
            doc = self.receive(*lines)
            self.o.supplier_orders.mark_received(order, "goods_receipt", doc, shipping)
        return doc

    def test_same_item_on_two_lines_is_reversed_as_a_whole(self):
        it = self.item()
        self.receive((it, 10, 100))
        doc = self.receive((it, 5, 300), (it, 5, 300))          # Excel mit doppelter Zeile
        self.assertEqual(self.cost(it), 200)                    # (10*100 + 10*300) / 20
        self.o.catalog.cancel_receipt(doc, "двічі")
        self.assertEqual((self.cost(it), self.o.catalog.qty(it, self.shop)), (100, 10))

    def test_cancel_later_then_earlier_receipt(self):
        it = self.item()
        self.receive((it, 10, 100))
        a = self.receive((it, 10, 300))
        b = self.receive((it, 10, 500))
        self.o.catalog.cancel_receipt(b, "помилка")
        self.assertEqual(self.cost(it), 200)
        self.o.catalog.cancel_receipt(a, "теж помилка")         # Storno von B ist kein Verkauf: A wird sauber herausgenommen
        self.assertEqual(self.cost(it), 100)

    def test_rounded_average_is_restored_exactly(self):
        it = self.item()
        self.receive((it, 1, 100))
        doc = self.receive((it, 1000, 1))                       # Tippfehler bei der Menge
        self.assertEqual(self.cost(it), 1.1)                    # gerundeter Durchschnitt (1100 / 1001)
        self.o.catalog.cancel_receipt(doc, "одруківка")
        self.assertEqual(self.cost(it), 100)                    # exakt zurück, kein Rundungsrest

    def test_shipping_goes_out_with_the_receipt(self):
        it = self.item()
        self.receive((it, 1, 100))
        doc = self.with_shipping([(it, 2, 200)], 100)           # 2 Stk. à 200 + 100 Versand
        self.assertEqual(self.cost(it), 200)
        self.o.catalog.cancel_receipt(doc, "x")
        self.assertEqual(self.cost(it), 100)                    # der Versand verschwindet mit der Lieferung

    def test_sold_after_receipt_still_recomputes_and_later_receipt_too(self):
        it = self.item()
        self.receive((it, 2, 100))
        a = self.receive((it, 2, 300))
        self.sell(it)                                           # nach A verkauft — der Durchschnitt gilt trotzdem ohne A
        b = self.receive((it, 2, 500))
        self.o.catalog.cancel_receipt(a, "A")
        # ohne A eingekauft: 1200; das Verkaufte ist schon zu 200 gebucht — Rest 1000 auf 3 Stk.
        # (nicht 366,67: sonst wäre das Verkaufte doppelt gezählt)
        self.assertEqual(self.cost(it), 333.33)
        self.o.catalog.cancel_receipt(b, "B")                   # „Durchschnitt vor B“ ist veraltet — Wiedergabe ab der ersten
        self.assertEqual(self.cost(it), 100)

    def test_zero_stock_restores_cost_before_receipt(self):
        it = self.item()
        self.receive((it, 1, 100))
        self.sell(it)
        doc = self.receive((it, 2, 300))
        self.o.catalog.cancel_receipt(doc, "x")
        self.assertEqual(self.cost(it), 100)                    # ein später gefundener Artikel — nicht zum Preis der stornierten Lieferung

    def test_old_rows_without_cost_before_fall_back_to_the_old_formula(self):
        it = self.item()
        self.receive((it, 10, 100))
        doc = self.receive((it, 10, 300))
        self.db.execute("UPDATE item_moves SET cost_before = NULL")   # wie Zeilen vor Schema v77
        self.o.catalog.cancel_receipt(doc, "x")
        self.assertEqual(self.cost(it), 100)                    # Rückfallpfad: Bestandswert minus Lieferung


class FinalFixesTest(unittest.TestCase):
    """Aus tests/test_fix_final.py: Verkauf, Storno des Verkaufs und Storno der Lieferung nacheinander."""

    def setUp(self):
        self.db = Database(":memory:")
        self.o = Services(self.db, authenticate(self.db, "admin", "admin"))
        self.o.settings.set_rate(40.0, "manual")
        self.a = self.o.stores.list_stores()[0]["id"]

    def cost(self, it):
        return self.db.scalar("SELECT cost_uah FROM catalog_items WHERE id = ?", (it,))

    def test_cancel_receipt_after_sale_and_return_keeps_real_average(self):
        it = self.o.catalog.save_item(None, "Скло", "goods", None, 1000)
        first = self.o.catalog.receive_doc(self.a, [(it, 3, 500)])
        sid = self.o.sales.checkout(self.a, [], [PaymentLine("card", 3000)], [], 40.0, goods=[GoodsLine(it, 3, 1000)])
        self.o.catalog.receive_doc(self.a, [(it, 1, 500)])
        self.o.sales.cancel_sale(sid, "клієнт повернув")        # Retoure bringt die 3 Stk. zu 500 zurück
        self.o.catalog.cancel_receipt(first, "накладна не та")
        self.assertEqual(self.o.catalog.qty(it, self.a), 1)
        self.assertAlmostEqual(self.cost(it), 500.0)            # alle Einkäufe à 500 — nicht 0


if __name__ == "__main__":
    unittest.main()
