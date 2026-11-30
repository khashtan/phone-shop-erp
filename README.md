# Phone Shop ERP — Kasse, Lager, Werkstatt und Finanzen für eine Handy-Kette

> **Fallstudie / Portfolio.** Anonymisierte Momentaufnahme eines Systems, das seit Oktober 2026 im täglichen
> Produktivbetrieb einer ukrainischen Kette läuft (zwei Shops für neue und gebrauchte iPhones, ein Servicecenter,
> ein Lager). Echte Kundendaten, Firmennamen, Server und Zugangsdaten wurden entfernt; die Demo-Datenbank des
> Projekts enthält ausschließlich **erfundene Testdaten**.
>
> 🇬🇧 English version: [README.en.md](README.en.md) · Projektbeschreibung: [docs/PROJEKTBESCHREIBUNG.md](docs/PROJEKTBESCHREIBUNG.md)

> 🤖 **Transparenz:** Code und Dokumentation wurden mit dem KI-Assistenten **Claude Code** (Anthropic) unter meiner
> Leitung erstellt — Anforderungen, Entscheidungen, Tests, Betrieb und Verantwortung liegen bei mir.
> Details: [Projektbeschreibung](docs/PROJEKTBESCHREIBUNG.md#meine-rolle).

Die Benutzeroberfläche des Produktivsystems ist auf **Ukrainisch** — der Sprache der Anwender. Zusätzlich gibt es
eine **deutsche Vorschau** der Oberfläche (Menüs, Meldungen, Belege, PDFs und Demo-Daten mit österreichischen Namen
und Wiener Adressen; übersetzt mit Claude Code, vereinzelt können Texte unübersetzt sein). Ukrainisch-spezifische Begriffe
bleiben im Original: ФОП (Einzelunternehmer), die Online-Registrierkasse *Checkbox*, Nova Poshta, Bankennamen
(Privat, mono) und die Währung Hrywnja (₴). Diese Dokumentation ist auf Deutsch; ein kleines Glossar steht unten.

## Was das System macht

| Bereich | Funktionen |
|---|---|
| **Kasse (POS)** | Verkauf per Scanner (IMEI / Barcode), Bar in UAH / USD / EUR mit Wechselgeld, Karte, Überweisung auf das Konto des Einzelunternehmers (ФОП), Ratenzahlung pro Bank mit Laufzeit und Gebühr, Trade-in des Altgeräts, Geschenkgutscheine, Anzahlungen / Reservierungen, Versand per Nachnahme (Nova Poshta), Teil- und Vollstorno, Schichtübergabe |
| **Fiskalisierung** | Anbindung an die ukrainische Online-Registrierkasse *Checkbox* (vergleichbar mit der RKSV-Pflicht in Österreich): Belege, Storno-Belege, Ein-/Auszahlungen, Z-Bericht, Wiederholung bei Ausfall, gesetzliche Bargeldgrenze pro Beleg |
| **Lager** | Geräte einzeln über IMEI / Seriennummer mit Prüfziffer und TAC-Datenbank (Modell passt zur IMEI?), Zubehör als Mengenartikel mit gleitendem Durchschnittspreis, Lieferungen mit Versandkosten im Einstandspreis, Umlagerung mit Annahme, Inventur, Excel-Import / -Export, Rechnungserkennung per Foto (KI) |
| **Werkstatt** | Reparaturaufträge von Laufkunden und aus den eigenen Shops, Techniker mit PIN / Ausweis am gemeinsamen PC, Ersatzteillager, Garantie und Nacharbeit, Preisliste mit Vererbung, Etiketten, Abrechnung von Händlerreparaturen („Buchungen“) als Schulden des Kunden |
| **Finanzen** | Kassen und Tresore je Filiale, Tagesabschluss mit Blindzählung, Geldwechsel, Inkasso, Bankkonten mit Abgleich (Gutschrift am Folgetag, Terminalgebühr), Lieferanten- und Kundenschulden, Gewinn- und Verlustrechnung, Gehälter (Fixum + Anteil am Gewinn bzw. pro Reparatur) |
| **Kontrolle** | „Verdächtige Aktionen“: Rabatte, Stornos vergangener Tage, Preissenkungen, Gratisreparaturen, Fehlbestände, Wechselverluste u. a. — mit Stufen (niedrig / mittel / hoch) und Telegram-Alarm an den Inhaber |
| **Sicherheit** | Rollen und fein granulare Rechte je Mitarbeiter und Filiale, 2FA (TOTP), Passwortbestätigung für kritische Inhaberaktionen, Sitzungen mit Ablauf, Brute-Force-Schutz, CSRF-Schutz, Audit-Log |
| **Betrieb** | Verlustfreie Sicherung als komprimiertes JSON (lesbar für jedes Programm), Stufen (50 letzte / stündlich / täglich ein Jahr), Spiegelung auf Google Drive, Wiederherstellung über eine temporäre Datenbank mit Integritätsprüfung, Watchdog, Deployment mit einem Befehl (systemd + Caddy mit TLS) |

## Zahlen

- ca. **34 000 Zeilen Python** (Fachlogik + Web-API), ca. **17 000 Zeilen JavaScript** (Oberfläche)
- **369 API-Endpunkte**, **37 Seiten**, Datenbankschema **Version 85** mit automatischen Migrationen
- **1 245 automatisierte Tests** (Unit-, API- und Szenario-Tests), zusätzlich Browser-Checks mit Playwright
- 367 Commits in rund sechs Wochen, laufend im Einsatz und weiterentwickelt nach Wünschen der Anwender

## Technik

- **Backend:** Python 3.12+, FastAPI, SQLite (WAL), eigene Service-Schicht mit Transaktionen; PDF (fpdf2), Excel (openpyxl)
- **Frontend:** Preact + htm **ohne Build-Schritt** (ES-Module direkt im Browser), responsiv bis 390 px, PWA-Icons
- **Integrationen:** Checkbox (Fiskalkasse), Nova Poshta, Telegram-Bot (Alarme), Google Drive (rclone), OpenAI (Rechnungsfotos)
- **Betrieb:** Linux-Server, systemd, Caddy (HTTPS), nächtliche Sicherungen, Watchdog
- **Qualität:** unittest, Playwright, mehrstufige Code-Reviews (siehe [Projektbeschreibung](docs/PROJEKTBESCHREIBUNG.md))

Architektur im Detail: [docs/ARCHITEKTUR.md](docs/ARCHITEKTUR.md)

## Screenshots

Deutsche Vorschau der Oberfläche (die ukrainischen Originale liegen in [docs/screenshots](docs/screenshots)):

| | |
|---|---|
| ![Kasse](docs/screenshots-de/01-pos.png) Kasse | ![Lager](docs/screenshots-de/02-stock.png) Lager |
| ![Reparaturen](docs/screenshots-de/03-repairs.png) Reparaturen | ![Auftrag](docs/screenshots-de/04-repair-card.png) Reparaturauftrag |
| ![Analyse](docs/screenshots-de/05-analytics.png) Analyse | ![GuV](docs/screenshots-de/06-finance-pnl.png) Gewinn und Verlust |
| ![Verdächtige Aktionen](docs/screenshots-de/07-suspicious.png) Verdächtige Aktionen | ![Kassenbewegungen](docs/screenshots-de/08-cash-flow.png) Kassenbewegungen |
| ![Mobil](docs/screenshots-de/09-mobile.png) Mobile Ansicht | ![Anmeldung](docs/screenshots-de/00-login.png) Anmeldung |

## Quellcode

Der vollständige Quellcode (inkl. 1 245 Tests und lauffähiger Demo mit Testdaten, deutsche und ukrainische Oberfläche) liegt in einem privaten Repository und wird auf Anfrage freigegeben — schreiben Sie mir einfach Ihren GitHub-Namen.

## Ausgewählte Code-Auszüge

Vier kurze, kommentierte Auszüge aus dem Projekt (Kommentare ins Deutsche übersetzt; die Auszüge sind nicht für sich lauffähig):

| Datei | Thema |
|---|---|
| [01_durchschnittspreis_storno.py](code-samples/01_durchschnittspreis_storno.py) | Gleitender Durchschnittspreis: Stornierung einer Lieferung, nachdem schon verkauft wurde — Wiedergabe „als hätte es die Lieferung nie gegeben“ |
| [02_idempotenz.py](code-samples/02_idempotenz.py) | Idempotenz: Doppelklick und Wiederholung nach Verbindungsabbruch erzeugen keine doppelte Buchung |
| [03_verdaechtige_aktionen.py](code-samples/03_verdaechtige_aktionen.py) | „Verdächtige Aktionen“: Kontrollregeln mit Stufen (Storno von gestern mit Bargeld, Preissenkung, Gratisreparatur) |
| [04_test_beispiel.py](code-samples/04_test_beispiel.py) | Szenario-Tests für eine Geldregel gegen eine echte In-Memory-Datenbank |

Mehr zum Hintergrund: [Projektbeschreibung](docs/PROJEKTBESCHREIBUNG.md) · [Architektur](docs/ARCHITEKTUR.md)

## Glossar (Ukrainisch → Deutsch)

| UI | Bedeutung |
|---|---|
| Каса | Kasse |
| Товари / Склад | Waren / Lager |
| Ремонти | Reparaturen |
| Майстер | Techniker |
| Проведення | Buchung (Abrechnung von Reparaturen) |
| Борг | Schuld |
| Сейф | Tresor |
| Закриття зміни | Tagesabschluss |
| Підозрілі дії | Verdächtige Aktionen |
| Оплата частинами | Ratenzahlung |
| ФОП | Einzelunternehmer (ukrainische Rechtsform) |
| Рух коштів | Geldbewegungen |

---

© 2026 — Alle Rechte vorbehalten. Dieses Repository dient ausschließlich der Präsentation.
