# Architektur

```
Browser (Kasse, Werkstatt, Handy)
   │  ES-Module: Preact + htm, ohne Build-Schritt
   ▼
Caddy (HTTPS, Let's Encrypt)  ──►  FastAPI-Server (uvicorn, systemd)
                                     │  Authentifizierung, Rechte, CSRF, Rate-Limits
                                     │  Hintergrundaufgaben: Sicherungen, Tagesabschluss, Alarme, Kursabruf
                                     ▼
                              Service-Schicht (core/shop_erp/services)
                                     │  eine Klasse pro Fachbereich, Transaktionen, Validierung
                                     ▼
                                   SQLite (WAL) — Schema v85, Migrationen beim Start
```

## Schichten

**Datenbank (`core/shop_erp/db.py`).** SQLite im WAL-Modus. Das Schema wird beim Start auf die aktuelle Version
gebracht (85 Migrationsschritte); vor jeder Schemaänderung im Produktivbetrieb wird gesichert. Geldbeträge werden
gerundet gespeichert, kritische Berechnungen nutzen `Fraction`.

**Service-Schicht (`core/shop_erp/services/`).** Die gesamte Fachlogik — Verkauf, Lager, Werkstatt, Finanzen,
Fiskalisierung, Audit — liegt hier, unabhängig vom Web. Jeder Service bekommt die Datenbank und den angemeldeten
Benutzer; Rechte werden in der Service-Schicht geprüft, nicht nur in der Oberfläche. Mehrstufige Vorgänge laufen
in einer Transaktion. Dieselbe Schicht wird von Tests, vom Demo-Generator und vom Server verwendet.

**Web (`web/erp_web/`).** FastAPI mit Pydantic-Schemas (strenge Eingaben, unbekannte Felder werden abgelehnt).
Sitzungen per HttpOnly-Cookie, 2FA (TOTP), Passwortbestätigung (HTTP 428) für kritische Aktionen, Begrenzung
fehlgeschlagener Anmeldungen. Hintergrund-Ticks erledigen Sicherungen, automatischen Tagesabschluss um 20:30,
Wechselkurs-Abruf und Telegram-Alarme mit Wiederholung bei Zustellfehlern.

**Oberfläche (`web/erp_web/static/js/`).** Preact + htm als ES-Module, ohne Bundler: eine Seite pro Fachbereich,
gemeinsame Komponenten (Tabellen, Dialoge, Scanner-Eingabe, Entwürfe im lokalen Speicher mit Ablauf).

## Wichtige Entwurfsentscheidungen

- **Idempotenz:** Verkäufe, Kassenbewegungen, Lieferungen und Umlagerungen tragen einen Client-Schlüssel; ein
  wiederholter Request liefert das erste Ergebnis statt einer doppelten Buchung.
- **Geräte vs. Mengenartikel:** Telefone werden einzeln über IMEI geführt (Status-Automat: Lager, unterwegs,
  reserviert, in Reparatur, verkauft, abgeschrieben), Zubehör als Menge mit gleitendem Durchschnittspreis.
- **Mehrere Währungen:** Preise in USD oder UAH, Kassen in UAH / USD / EUR, Kurs mit Historie; Schulden in USD.
- **Kontrolle statt Misstrauen:** Mitarbeiter dürfen im Alltag viel, aber jede ungewöhnliche Aktion landet in den
  „Verdächtigen Aktionen“ (Regeln mit Schwellen und Stufen), wichtige sofort per Telegram beim Inhaber.
- **Offenes Sicherungsformat:** komprimiertes JSON mit Schema, Wörterbüchern und Anleitung — lesbar für jedes
  Programm; Wiederherstellung baut zuerst eine temporäre Datenbank, prüft Integrität und Fremdschlüssel und tauscht
  erst dann.

## Tests

`tests/` enthält 1 245 Tests: Fachlogik (In-Memory-Datenbank), API (FastAPI TestClient), Rechte und Sicherheit,
Szenarien über mehrere Tage (Kurse, Tagesabschluss, Stornos). Oberflächenänderungen werden zusätzlich mit
Playwright im Browser geprüft.
