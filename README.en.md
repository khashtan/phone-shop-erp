# Phone Shop ERP — POS, inventory, repair shop and finance for a phone retail chain

> **Case study / portfolio.** Anonymized snapshot of a system in daily production use since October 2026 at a
> Ukrainian chain (two shops for new and used iPhones, a service center, a warehouse). Real customer data, company
> names, servers and credentials were removed; the project's demo database contains **made-up test data only**.
>
> 🇩🇪 Deutsche Version: [README.md](README.md) · Project story (German): [docs/PROJEKTBESCHREIBUNG.md](docs/PROJEKTBESCHREIBUNG.md)

> 🤖 **Transparency:** code and documentation were created with the AI assistant **Claude Code** (Anthropic) under my
> direction — requirements, decisions, testing, operations and responsibility are mine.

The production user interface is in **Ukrainian** — the language of its users. There is also a **German preview** of
the UI (menus, messages, receipts, PDFs and demo data with Austrian names and Vienna addresses; translated with
Claude Code, a few texts may still be untranslated). Ukraine-specific terms stay as they are: ФОП (sole proprietor),
the *Checkbox* online cash register, Nova Poshta, bank names (Privat, mono) and the hryvnia (₴).

## Features

- **POS:** scanner sales by IMEI / barcode, cash in UAH / USD / EUR with change, card, bank transfer, installments
  per bank (term and fee), trade-in, gift cards, deposits / reservations, cash-on-delivery shipping, refunds, shift hand-over
- **Fiscalization:** integration with the Ukrainian online cash register *Checkbox* (receipts, refunds, cash in/out,
  Z-report, retries, legal cash limit per receipt)
- **Inventory:** serialized devices (IMEI check digit + TAC database), accessories with moving-average cost, deliveries
  with shipping in cost, transfers with acceptance, stock-taking, Excel import/export, AI invoice-photo recognition
- **Repair shop:** orders from walk-in customers and own shops, technicians with PIN / badge on a shared PC, spare
  parts, warranty and rework, price list, labels, billing of dealer repairs as receivables
- **Finance:** registers and safes per store, end-of-day blind count, currency exchange, bank accounts with
  reconciliation, receivables / payables, P&L, salaries (fixed + share of profit / per repair)
- **Control:** "suspicious actions" rules (discounts, past-day refunds, price cuts, free repairs, shortages …) with
  levels and Telegram alerts to the owner
- **Security:** roles and fine-grained rights, TOTP 2FA, password confirmation for critical owner actions, session
  expiry, brute-force limits, CSRF protection, audit log
- **Operations:** lossless JSON backups (recent / hourly / daily for a year), Google Drive mirror, restore with
  integrity checks, watchdog, one-command deployment (systemd + Caddy TLS)

## Numbers

~34k lines of Python, ~17k lines of JavaScript, 369 API endpoints, 37 pages, schema version 85 with migrations,
**1,245 automated tests**, 367 commits in about six weeks.

## Stack

Python 3.12+, FastAPI, SQLite (WAL) · Preact + htm without a build step · Checkbox, Nova Poshta, Telegram, Google
Drive (rclone), OpenAI · Linux, systemd, Caddy · unittest, Playwright.

## Screenshots

German preview of the UI (the Ukrainian originals are in [docs/screenshots](docs/screenshots)):

| | |
|---|---|
| ![POS](docs/screenshots-de/01-pos.png) POS | ![Stock](docs/screenshots-de/02-stock.png) Inventory |
| ![Repairs](docs/screenshots-de/03-repairs.png) Repairs | ![Repair order](docs/screenshots-de/04-repair-card.png) Repair order |
| ![Analytics](docs/screenshots-de/05-analytics.png) Analytics | ![P&L](docs/screenshots-de/06-finance-pnl.png) Profit and loss |
| ![Suspicious actions](docs/screenshots-de/07-suspicious.png) Suspicious actions | ![Cash flow](docs/screenshots-de/08-cash-flow.png) Cash movements |
| ![Mobile](docs/screenshots-de/09-mobile.png) Mobile view | ![Login](docs/screenshots-de/00-login.png) Login |

## Source code

The complete source code (including 1,245 tests and a runnable demo with test data, German and Ukrainian UI) lives in a private repository and is shared on request — just send me your GitHub username.

## Selected code excerpts

Four short, commented excerpts from the project (comments in German, as the documentation is written for a German-speaking audience; the excerpts are not runnable on their own):

| File | Topic |
|---|---|
| [01_durchschnittspreis_storno.py](code-samples/01_durchschnittspreis_storno.py) | Moving-average cost: cancelling a delivery after goods were already sold — replay "as if the delivery never existed" |
| [02_idempotenz.py](code-samples/02_idempotenz.py) | Idempotency: double clicks and retries after a lost connection never book twice |
| [03_verdaechtige_aktionen.py](code-samples/03_verdaechtige_aktionen.py) | "Suspicious actions": control rules with severity levels (past-day cash refund, price cut, free repair) |
| [04_test_beispiel.py](code-samples/04_test_beispiel.py) | Scenario tests for a money rule against a real in-memory database |

More background (German): [project description](docs/PROJEKTBESCHREIBUNG.md) · [architecture](docs/ARCHITEKTUR.md)

## My role

Sole developer and project lead — requirements with the business owner and staff, architecture, development with an AI
coding assistant (Claude Code) under my direction, testing (incl. multi-agent reviews), deployment and operations.

## Glossary (Ukrainian UI → English)

| UI | Meaning |
|---|---|
| Каса | Cash register / POS |
| Товари / Склад | Goods / stock |
| Ремонти | Repairs |
| Майстер | Technician |
| Проведення | Posting (billing of dealer repairs) |
| Борг | Debt |
| Сейф | Safe |
| Закриття зміни | End-of-day close |
| Підозрілі дії | Suspicious actions |
| Оплата частинами | Installment payment |
| ФОП | Sole proprietor (Ukrainian legal form) |
| Рух коштів | Cash movements |

---

© 2026 — Alle Rechte vorbehalten. Dieses Repository dient ausschließlich der Präsentation.
(All rights reserved. This repository is for presentation purposes only.)
