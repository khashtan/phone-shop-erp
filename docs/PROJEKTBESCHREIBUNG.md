# Projektbeschreibung — Phone Shop ERP

## Ausgangslage

Eine ukrainische Kette für neue und gebrauchte iPhones (zwei Shops, ein Servicecenter, ein Lager) arbeitete mit
Excel-Tabellen, Notizen und Messenger-Nachrichten. Typische Probleme: Bestände stimmten nicht, der Einstandspreis
gebrauchter Geräte nach Reparaturen war unklar, Schulden von Händlern wurden händisch geführt, und der Inhaber hatte
kaum Überblick, ob in der Kasse alles korrekt lief. Gleichzeitig verlangt das ukrainische Recht die Online-Fiskalisierung
von Kassenbelegen (vergleichbar mit der Registrierkassenpflicht in Österreich).

## Ziel

Ein einziges System für den gesamten Ablauf — vom Einkauf eines Geräts über Reparatur, Verkauf, Fiskalbeleg und
Tagesabschluss bis zur Gewinnrechnung und zum Gehalt — bedienbar im Browser auf Kassen-PC, Werkstatt-PC und Handy.

## Meine Rolle

Ich habe das Projekt allein verantwortet — als **Projektleiter, Entwickler und Betreiber**:

- **Anforderungen** direkt mit Inhaber und Mitarbeitern erhoben (laufend, über eine Telegram-Gruppe mit den Anwendern)
- **Architektur und Technologieauswahl** (FastAPI, SQLite, Frontend ohne Build-Schritt, Linux-Server)
- **Entwicklung mit einem KI-Coding-Assistenten (Claude Code):** Ich steuere die KI, prüfe und teste jede Änderung,
  treffe die fachlichen und technischen Entscheidungen. Für größere Prüfungen setze ich mehrere KI-Agenten parallel
  ein (z. B. getrennte Prüfer für Geldlogik, Sicherheit und Oberfläche; jede Beanstandung prüft ein weiterer
  Agent gegen, bevor sie behoben wird).
- **Qualitätssicherung:** automatisierte Tests, Browser-Tests, Prüfung neuer Logik auf einer Kopie der Produktivdaten
- **Betrieb:** Server, Deployment, Sicherungen, Überwachung, Support der Anwender

## Vorgehen

1. **Iterativ mit echten Anwendern:** Zuerst Kasse und Lager, dann Werkstatt, Finanzen, Fiskalisierung, Kontrolle.
   Wünsche aus dem Alltag (z. B. „Buchungen als kurzer Text für den Kunden“) gehen oft am selben Tag live.
2. **Review in Abschnitten:** Das System wurde in 25 fachliche Abschnitte zerlegt (Kasse, Fiskalisierung, Konten,
   Schulden, Tresore, Einkauf, Rechte, Werkstatt …). Jeder Abschnitt wurde gezielt geprüft; allein in einer Runde
   wurden so rund 110 Befunde gefunden, behoben, die Korrekturen erneut geprüft und ausgerollt.
3. **Sicherheit von Anfang an:** Rollen und Rechte, 2FA, Passwortbestätigung für kritische Aktionen, Schutz vor
   Missbrauch durch Mitarbeiter („Verdächtige Aktionen“ mit Telegram-Alarm), vollständiges Audit-Log.
4. **Daten sind heilig:** Verlustfreie Sicherungen in einem offenen Format, mehrere Stufen, Spiegelung in die Cloud,
   Wiederherstellung mit Integritätsprüfung; vor jeder Schemaänderung eine Sicherung.

## Beispiele für gelöste Probleme

- **Einstandspreis:** Gleitender Durchschnittspreis für Zubehör, inklusive Stornierung einer Lieferung, nachdem schon
  verkauft wurde — die Berechnung spielt die Bewegungen „als hätte es die Lieferung nie gegeben“ neu ab.
- **Unzuverlässiges Netz:** Jede Buchung trägt einen Idempotenz-Schlüssel — ein doppelter Klick oder eine Wiederholung
  nach Verbindungsabbruch erzeugt keinen doppelten Verkauf.
- **Fiskalrecht:** Bargeldgrenze pro Beleg, Fiskalpflicht bei Karte und Ratenzahlung über das Terminal, Storno-Belege,
  Ein- und Auszahlungen — automatisch korrekt, ohne dass das Personal die Regeln kennen muss.
- **Gemeinsamer Werkstatt-PC:** Techniker melden sich per PIN oder Ausweis an; Leistungen und Gehalt werden dem
  richtigen Techniker zugeordnet, auch über Monatsgrenzen und Nacharbeiten hinweg.
- **Ausfallsicherheit:** Watchdog, Alarme bei ausbleibenden Sicherungen, Tagesabschluss automatisch um 20:30,
  Nachholen eines verpassten Tages mit dem richtigen Datum.

## Ergebnis

- Entwicklungszeit: rund **sechs Wochen** (Oktober–November 2026), meist 1–4 Stunden täglich —
  ab der ersten Woche parallel zum laufenden Betrieb weiterentwickelt
- Seit Oktober 2026 im täglichen Einsatz in allen Filialen
- Bestände, Schulden, Kassen und Gewinn sind jederzeit nachvollziehbar; Unregelmäßigkeiten fallen sofort auf
- Rund 34 000 Zeilen Python, 17 000 Zeilen JavaScript, 1 245 automatisierte Tests

## Was ich daraus mitnehme

- Fachliche Genauigkeit zählt mehr als Features: Geldflüsse müssen auf den Cent stimmen und erklärbar sein.
- KI beschleunigt die Entwicklung enorm — Qualität entsteht aber erst durch klare Anforderungen, systematische Tests,
  unabhängige Prüfungen und Verantwortung für den Betrieb.
- Enger Kontakt zu den Anwendern ist der schnellste Weg zu einer Software, die wirklich benutzt wird.
