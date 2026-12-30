# Berlin Fuel Prices

Datenpipeline zur Auswertung der Berliner Spritpreise während der 12-Uhr-Regel
(Kraftstoffpreisanpassungsgesetz, 1. April bis 31. Dezember 2026).

## Funktionen (V1)
- Übersicht aller Berliner Tankstellen: zeitgewichteter Durchschnittspreis,
  Ø Tagestiefstwert, Verstöße gegen die 12-Uhr-Regel – optional mit Standort/Radius
- Detailansicht pro Tankstelle mit Preisverlauf
- Heatmap der Preise nach Wochentag und Uhrzeit
- Prüfung der 12-Uhr-Regel

## Status
In Entwicklung

## Nutzung
Voraussetzungen: [uv](https://docs.astral.sh/uv/), Git und ein freigeschalteter
Zugang zum Daten-Repository von Tankerkönig.

```bash
cp .env.example .env   # TANKERKOENIG_REPO_URL eintragen
uv sync
uv run --env-file .env berlin-fuel-prices ingest --start 2026-04-01 --end 2026-04-07
```

Mit `--source-dir` werden stattdessen lokale CSV-Dateien geladen.
Tests: `uv run pytest`

## Datenquelle
Daten von [Tankerkönig](https://creativecommons.tankerkoenig.de) –
Lizenz und Nutzungsbedingungen siehe dort. Es werden keine Daten in diesem
Repository verbreitet.
