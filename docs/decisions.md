# Designentscheidungen

Kurze Begründungen der wichtigsten Entscheidungen. Jede Entscheidung nennt die
Alternative, die verworfen wurde, und warum.

## 1. Historische CSV-Daten statt Tankerkönig-API

**Entscheidung:** Datenquelle sind die historischen CSV-Dateien aus dem
Tankerkönig-Daten-Repository (Azure DevOps), getrennt nach Preisen und Stationen
pro Tag. Die API wird in V1 nicht genutzt.

**Begründung:** Die API ist laut Nutzungsbedingungen nicht für Massenabfragen
gedacht (Limit 1 Request/Minute, Sperrung des Keys bei Missbrauch). Für eine
Auswertung über Monate und alle Berliner Tankstellen sind die historischen
Daten die vorgesehene Quelle. Sie enthalten außerdem jede einzelne Preisänderung,
was für die Prüfung der 12-Uhr-Regel nötig ist. Die API kommt höchstens für
spätere Live-Funktionen mit wenigen Tankstellen in Frage.

## 2. Nur benötigte Tage laden (Sparse Checkout)

**Entscheidung:** Das Daten-Repository wird nicht komplett geklont, sondern nur
die benötigten Tage: Fetch ohne Historie (`--depth=1`) und ohne Dateiinhalte
(`--filter=blob:none`), danach `git sparse-checkout` für die gewünschten Tage.

**Begründung:** Das Repository ist sehr groß und enthält Daten aus vielen Jahren.
Gebraucht werden nur die Tage vom 1. April bis 31. Dezember 2026 (plus Vorlauf,
siehe Entscheidung 4). `sparse-checkout` allein reicht nicht: Es begrenzt nur die
ausgecheckten Dateien, nicht den Download.

## 3. Keine Daten und Zugangsdaten im Repository

**Entscheidung:** `data/` und `.env` stehen in der `.gitignore`. Jeder lädt die
Daten selbst über das Ingestion-Skript. `.env.example` dokumentiert die nötigen
Variablen.

**Begründung:** Das Repository ist öffentlich. Die Daten stehen unter
CC BY-NC-SA 4.0 und sollen nicht weiterverbreitet werden; Zugangsdaten gehören
grundsätzlich nicht in Versionskontrolle. Außerdem bleibt das Repository klein.

## 4. Fester Zeitraum 1. April bis 31. Dezember 2026

**Entscheidung:** Ausgewertet wird genau die Geltungsdauer des
Kraftstoffpreisanpassungsgesetzes (KPAnG): 1. April bis 31. Dezember 2026
(275 Tage). Einen täglichen Betrieb ab 2027 und einen Vorher/Nachher-Vergleich
gibt es nicht. Tage vor dem 1. April werden nur als Vorlauf geladen, um den am
1. April um 00:00 Uhr geltenden Preis zu kennen.

**Begründung:** Das KPAnG ist zum 1. Januar 2027 aufgehoben. Danach sind
Erhöhungen jederzeit erlaubt und dürfen nicht als Verstöße zählen. Ein
abgeschlossener Zeitraum macht die Ergebnisse außerdem reproduzierbar.
Verworfen wurde, die Pipeline täglich weiterlaufen zu lassen und nur die
Regelprüfung zu begrenzen: mehr Betriebsaufwand, ohne dass die Kernfrage davon
profitiert. Das Projekt beschreibt das Preisverhalten unter der 12-Uhr-Regel
und prüft ihre Einhaltung. Ein Vorher/Nachher-Vergleich wäre eine eigene
Fragestellung (Wirkung des Gesetzes) mit deutlich mehr Daten und Störfaktoren
(z. B. allgemeine Ölpreisentwicklung) und ist bewusst nicht Teil des Scopes.

## 5. Berlin-Filter über PLZ und Stadt

**Entscheidung:** Tankstellen werden über Postleitzahl **und** Ortsname als
Berliner Tankstellen erkannt, später eventuell zusätzlich über Koordinaten.

**Begründung:** Die PLZ allein reicht nicht: Im Bereich 14xxx überschneiden sich
Berlin und Brandenburg (z. B. Potsdam). Ein reiner PLZ-Filter würde
Brandenburger Tankstellen einschließen.

## 6. Zeitgewichteter Durchschnittspreis

**Entscheidung:** Der Durchschnittspreis einer Tankstelle wird zeitgewichtet
berechnet: Jeder Preis zählt so stark, wie lange er gültig war.

**Begründung:** Die Kennzahl soll beantworten: „Was zahle ich im Schnitt, wenn
ich zu einer zufälligen Zeit hinfahre?“ Ein einfacher Durchschnitt über alle
Preisänderungen wäre verzerrt: Ein Preis, der nur 5 Minuten galt, würde genauso
zählen wie einer, der 10 Stunden galt.

## 7. Tagestiefstwert mit Übertrag vom Vortag und Mindestdauer

**Entscheidung:** Beim Tagestiefstwert zählt der um 00:00 Uhr noch geltende Preis
vom Vortag mit. Preise mit sehr kurzer Gültigkeit (z. B. unter 5 Minuten) zählen
nicht als Tiefstwert. Eine Spalte mit der Uhrzeit des Tagestiefs gibt es nicht.

**Begründung:** Ohne den Übertrag würde der Zeitraum von Mitternacht bis zur
ersten Preisänderung fehlen. Sehr kurz gültige Preise sind praktisch nicht
erreichbar oder Datenfehler und würden den Tiefstwert verfälschen. Die Uhrzeit
des Tiefs liegt erwartbar kurz vor 12 Uhr und bringt kaum Information.

## 8. Öffnungszeiten in V1 nicht berücksichtigt

**Entscheidung:** Kennzahlen werden über den ganzen Tag berechnet, auch wenn die
Tankstelle geschlossen ist. Das wird als Limitation dokumentiert.

**Begründung:** Sauberer wäre, nur geöffnete Zeiten zu zählen, aber das erfordert
verlässliche Öffnungszeiten-Daten und erhöht die Komplexität. Für V1 ist der
Aufwand zu hoch im Verhältnis zum Nutzen.

## 9. Regeln für die Prüfung der 12-Uhr-Regel

**Entscheidung:**
- Pro Tankstelle und Kraftstoff wird jede Preisänderung mit dem vorherigen Preis
  verglichen (`LAG()`).
- Typ A: Erhöhung außerhalb eines Toleranzfensters ab 12:00 Uhr.
- Typ B: mehr als eine Erhöhung am selben Kalendertag.
- Das Toleranzfenster ist eine Konstante im Code (vorläufig 30 Minuten), nicht
  vom Nutzer einstellbar, aber leicht änderbar.
- „12 Uhr“ bezieht sich auf Europe/Berlin inklusive Sommerzeit.
- Datenfehler (Preis 0/NULL, offensichtliche Tippfehler-Korrekturen) werden in
  Staging markiert und nicht als Verstoß gezählt.
- Im Dashboard heißt es „mögliche Verstöße laut Datenlage“.

**Begründung:** Das Toleranzfenster fängt Verzögerungen bei der Preismeldung ab;
als Konstante bleibt die Auswertung für alle Nutzer einheitlich. Die Zeitzone
muss explizit sein, weil die Rohdaten sonst je nach Sommer-/Winterzeit um eine
Stunde verschoben interpretiert werden könnten. Datenfehler und die vorsichtige
Formulierung verhindern, dass Tankstellen zu Unrecht ein Verstoß vorgeworfen wird.
Die Daten belegen keinen Rechtsverstoß.

## 10. Zentrale Tabelle `fact_price_interval`

**Entscheidung:** Statt einzelner Preisänderungen wird jeder Preis als Intervall
mit `valid_from`, `valid_to` und Dauer modelliert (inkl. vorherigem Preis,
`is_increase`, `is_data_glitch`). Alle Marts bauen darauf auf.

**Begründung:** Zeitgewichteter Durchschnitt, Tagestiefstwert, Heatmap und
Verstoßprüfung brauchen alle die Gültigkeitsdauer eines Preises. Wird sie einmal
zentral berechnet, nutzen alle Auswertungen dieselbe Logik und Datenfehler
werden nur an einer Stelle behandelt.

## 11. Distanz- und Zeitraumfilter zur Abfragezeit

**Entscheidung:** Filter nach Standort/Radius und Zeitraum werden erst bei der
Abfrage angewendet, nicht vorberechnet.

**Begründung:** Standort und Zeitraum wählt der Nutzer frei; eine Vorberechnung
für alle Kombinationen ist nicht möglich. Die Marts liefern Tageswerte, die
sich schnell für beliebige Zeiträume aggregieren lassen.

## 12. Architektur: Parquet-Raw-Layer, dbt und DuckDB

**Entscheidung:** Python-Ingestion (Backfill pro Tag, idempotent) schreibt
Rohdaten als nach Datum partitioniertes Parquet nach `data/raw/`. dbt
transformiert sie in DuckDB in Staging → Intermediate → Marts.

**Begründung:**
- *Idempotent:* Ein Tag kann beliebig oft neu geladen werden, ohne Duplikate.
  Das macht Backfills und Wiederholungen nach Fehlern sicher.
- *Parquet, nach Datum partitioniert:* spaltenbasiert und komprimiert, DuckDB
  liest es direkt; einzelne Tage lassen sich gezielt ersetzen.
- *DuckDB:* analytische Datenbank ohne Server, ideal für lokale Datenmengen
  dieser Größe.
- *dbt mit Schichten:* SQL-Transformationen versioniert, getestet und
  dokumentiert; die Schichten trennen Bereinigung, Geschäftslogik und Ausgabe.

Offen: Dashboard-Tool (Metabase, Streamlit oder Evidence), Orchestrierung
(Dagster oder Airflow).

## 13. Tooling: uv, ruff, src-Layout

**Entscheidung:** Python 3.12 mit uv als Paketmanager, ruff fürs Linting, Code im
src-Layout unter `src/berlin_fuel_prices/`. Ordner wie `transform/`,
`orchestration/` und `dashboard/` werden erst angelegt, wenn sie gebraucht werden.
`.gitattributes` erzwingt LF-Zeilenenden.

**Begründung:** uv ist schnell und hält mit `uv.lock` die Umgebung exakt
reproduzierbar. ruff ersetzt mehrere Werkzeuge (flake8, isort, …) in einem.
Das src-Layout verhindert, dass versehentlich der lokale Ordner statt des
installierten Pakets importiert wird. LF-Zeilenenden vermeiden unnötige Diffs
bei Entwicklung unter Windows.

## 14. Raw Layer: Werte als Text, grober Regionsfilter

**Entscheidung:** Die Ingestion übernimmt alle CSV-Spalten unverändert als Text.
Sie filtert nur grob auf die PLZ-Bereiche 10 bis 14. Datentypen, Zeitzone und der
exakte Berlin-Filter (Entscheidung 5) kommen erst in Staging.

**Begründung:** Der Raw Layer soll die Quelle abbilden. Ein Fehler in Filter oder
Zeitzonenlogik lässt sich dann in dbt korrigieren, ohne neu zu laden. Verworfen
wurde, schon in der Ingestion exakt zu filtern und zu konvertieren. Ganz ohne
Filter wäre der Raw Layer unnötig groß, weil die Quelle ganz Deutschland enthält.

## 15. Eine Partition pro Tag, atomar ersetzt

**Entscheidung:** Jeder Tag liegt unter `data/raw/<dataset>/day=YYYY-MM-DD/`. Ein
neuer Lauf schreibt erst eine temporäre Datei und ersetzt damit die alte. Fehlt
ein Tag oder ist er leer, läuft der Rest weiter und das Programm endet mit
Exit-Code 1.

**Begründung:** So ist die Ingestion idempotent, und ein abgebrochener Lauf
hinterlässt keine halbe Datei. Verworfen wurde Anhängen an bestehende Dateien,
weil Wiederholungen dann Duplikate erzeugen. Die Partition heißt `day`, weil die
Preisdateien schon eine Spalte `date` haben.
