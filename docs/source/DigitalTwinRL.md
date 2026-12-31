# DigitalTwinRL · Forschungs- und Implementierungsleitfaden

**Spart eine gelernte Regelung bei gleichem Informationsstand und gleichem Endladezustand gegenüber MPC Kosten?**

GitHub-Portfolio von Ben Botsch · Stand 31. Dezember 2026 · Technischer Entwurf für ein eigenständiges Repository

Die Python-Beispiele in Lesereihenfolge in eine gemeinsame Datei `demo.py` übernehmen und mit `python demo.py` unter Python 3.12 ausführen. Die Assertions prüfen kleine konstruierte Fälle. Die vollständige Anwendung und die wissenschaftlichen Vergleiche sind geplant. Messwerte in Rechenbeispielen sind keine Projektergebnisse. Quellen und Paper sind bei den jeweiligen Methoden verlinkt.

1. [Ziel und Fachverfahren](#1-ziel-und-fachverfahren)
2. [Vertiefung und Referenztests](#2-vertiefung-und-referenztests)
3. [Architektur und Module](#3-architektur-und-module)
4. [Datenverträge und API](#4-datenverträge-und-api)
5. [Benchmark und Aktualisierung](#5-benchmark-und-aktualisierung)
6. [Betrieb und Sicherheit](#6-betrieb-und-sicherheit)
7. [Umsetzungsplan und Abnahme](#7-umsetzungsplan-und-abnahme)

## 1. Ziel und Fachverfahren

**GitHub-Beschreibung** — Reproducible comparisons of rule-based control, model predictive control and reinforcement learning in simulated energy systems.

**Erste Demo.** Ein Gebäude hat Photovoltaik, dynamische Strompreise und eine Batterie. Vier Strategien fahren dieselbe simulierte Woche. Besucher ändern am Zeitregler den Prognosefehler und beobachten Ladezustand, Netzbezug, Energiepreis, Eingriffe und Gesamtkosten. Der erste Stand ist ein Simulationsmodell. Ein digitaler Zwilling mit realer Anlage erfordert später zusätzlich kontinuierliche Synchronisation, Identifikation und Validierung gegen Messdaten.

```mermaid
flowchart TD
    A["Szenario und Zeitschritt"] --> B["Simulierter Anlagenzustand"]
    B --> C["Sensoradapter mit Störungen"]
    C --> D["Zustandsschätzung und Prognose"]
    D --> E["Regel, MPC oder RL"]
    E --> F["Grenzwerte und Ersatzstrategie"]
    F --> G["Ausgeführte Leistung"]
    G --> B
    F --> H["Kosten, Eingriffe und Fehler"]
```

### Modell und Einheiten

Positive Batterieleistung $p$ bedeutet Laden am AC-Anschluss. Bei Zeitschritt $\Delta t$ in Stunden, Energie $E$ in kWh und Leistung in kW gelten

$$
E_{t+1}=E_t+\Delta t\left(\eta_c\max(p_t,0)-\frac{\max(-p_t,0)}{\eta_d}\right)
$$

$$
g_t=L_t-PV_t+p_t,\quad
C_t=\Delta t\left(c^{buy}_t\max(g_t,0)-c^{sell}_t\max(-g_t,0)+c^{wear}|p_t|\right).
$$

$g_t$ ist der Netzbezug mit negativem Vorzeichen für Einspeisung. Der Verschleißterm ist ein lineares Ersatzmodell. Die physikalischen Grenzen müssen vor dem Schritt gelten. Zulässige Ladeleistung ist höchstens $(E_{max}-E_t)/(\eta_c\Delta t)$, Entladebetrag höchstens $(E_t-E_{min})\eta_d/\Delta t$. Zusätzlich Geräte- und Netzgrenzen schneiden. Ist die Schnittmenge leer, explizit unlösbar melden und einen definierten Simulationsfehler auslösen. Keine stillschweigende Energiekorrektur am Ende.

```json
{
  "scenario_id": "building-a-winter-01",
  "clock_utc": "2026-01-05T00:00:00Z",
  "step_hours": 0.25,
  "battery": {"min_kwh": 1, "max_kwh": 9, "initial_kwh": 5, "max_kw": 4, "eta_charge": 0.95, "eta_discharge": 0.95},
  "observation": {"load_kw": 3.2, "pv_kw": 0, "buy_eur_kwh": 0.31, "sell_eur_kwh": 0.08},
  "action": {"requested_kw": -5, "executed_kw": -4, "reason": "power_limit"},
  "scenario_seed": 17,
  "policy_seed": 29
}
```

Rechentest zu diesem Schritt ohne weitere Netzgrenzen. Die Batterie liefert 1 kWh AC, verliert etwa 1,05263 kWh intern und endet bei 3,94737 kWh. Die Netzeinspeisung beträgt 0,8 kW. Falls der Versuch Export verbietet, muss die Entladung bereits auf 3,2 kW begrenzt werden.

### Referenzfunktion für die simulierte Batterie

```python
from math import isfinite, isclose

def battery_step(e, request, dt=0.25, lo=1.0, hi=9.0,
                 limit=4.0, eta_c=0.95, eta_d=0.95):
    if not all(map(isfinite, (e, request, dt, lo, hi, limit, eta_c, eta_d))):
        raise ValueError("nonfinite")
    if not (0 <= lo <= e <= hi and dt > 0 and limit >= 0
            and 0 < eta_c <= 1 and 0 < eta_d <= 1):
        raise ValueError("invalid state")
    lower = max(-limit, -(e - lo) * eta_d / dt)
    upper = min(limit, (hi - e) / (eta_c * dt))
    p = min(upper, max(lower, request))
    new_e = e + dt * (eta_c * max(p, 0) - max(-p, 0) / eta_d)
    if not lo - 1e-10 <= new_e <= hi + 1e-10:
        raise ArithmeticError("energy balance")
    return new_e, p

assert isclose(battery_step(5, -5)[0], 5 - 1 / 0.95)
assert battery_step(9, 3) == (9, 0)
assert battery_step(1, -3) == (1, 0)
```

Die Funktion prüft nur die Batterie. Netzlimit, Exportregeln, Rampen und Ausfälle werden in einem weiteren Constraint-Adapter behandelt. Für den Kontostand immer die ausgeführte Aktion verwenden, für die Eingriffsquote beide Werte protokollieren.

### Vergleichsplan

| Strategie | Information und Umsetzung | Versuch |
|---|---|---|
| D0 | Batterie inaktiv | Kosten ohne Steuerung |
| D1 | feste Preisgrenzen aus Training, PV-Überschussregel | robuste Referenz |
| D2 | rollierendes LP/MILP mit Pyomo oder CVXPY, HiGHS | MPC mit freigegebenen Prognosen, nur erste Aktion ausführen |
| D3 | PPO und SAC separat über Gymnasium, Stable-Baselines3 | kontinuierliche Aktion, gleiche Beobachtung und gleiche Sicherheitsprojektion |
| D4 | MPC-Sollwert, RL für schnelle Abweichungen | Mehrwert der Hierarchie |
| Oracle | vollständig bekannte Zukunft, identische physikalische Grenzen | optimistische Schranke, separat ausweisen |

MPC und RL erhalten dieselbe zum Entscheidungszeitpunkt verfügbare Prognose. Trainings- und Simulationsschritte sowie Offline-Rechenzeit getrennt berichten. Beim LP gleichzeitiges Laden und Entladen unter negativen Preisen oder ungewöhnlichen Tarifen explizit verhindern, z. B. binärer Modus. Schlussenergie für alle Strategien gleich vorgeben oder einen vorab definierten Restwert berechnen. Sonst gewinnt möglicherweise die Strategie, die nur die Startladung verbraucht.

**Belohnung** als negative Betriebskosten einschließlich vorab festgelegter Verschleiß- und Eingriffskosten. Harte Grenzen immer unabhängig vom Reward erzwingen. Im Bericht reine Energiekosten, Gesamtkosten, Peak, Durchsatz, Eingriffe, Restenergie und unzulässige Zustände separat zeigen. Ein RL-Agent, der permanent gegen die Begrenzung fährt, ist trotz günstiger Kosten auffällig.

**Trainingsprotokoll.** Chronologische Blöcke mit Sperrbereich in Länge des größten verwendeten Fensters. Skalierung nur auf Training. Tarif und Wetter als zeitlich versionierte Daten. Szenarien und Policy-Seeds getrennt variieren. Zunächst drei Pilotseeds und mehrere nicht überlappende Wochen. Keine Konfidenzintervalle über einzelne Viertelstunden als unabhängige Fälle. [Gymnasium](https://gymnasium.farama.org/v0.28.0/tutorials/gymnasium_basics/handling_time_limits/) unterscheidet echtes Episodenende und externes Zeitlimit. Bootstrap-Ziel entsprechend behandeln.

**Ausbau.** [SMARD](https://www.smard.de/home/daten-herunterladen-vorstellung-des-seitenbereichs-210122) für Marktzeitreihen, [DWD](https://opendata.dwd.de/) für Wetter und [CityLearn](https://www.citylearn.net/dev/citylearn_challenge/2023.html) für Gebäude. Großhandelspreis nicht mit Haushaltstarif verwechseln. UTC intern, Sommerzeit und doppelte Stunden in Importtests. [BOPTEST](https://github.com/ibpsa/project1-boptest) über Adapter für Initialisierung, Prognose, Schritt und KPI-Abfrage. [Hierarchical Control via MPC-RL](https://arxiv.org/abs/2610.03508) motiviert D4. [Chronos-2](https://arxiv.org/abs/2510.15821) mit saisonaler Naivprognose, ARIMA, XGBoost, TFT und PatchTST vergleichen. MAE, Pinball Loss, Intervallabdeckung und wirtschaftlichen Effekt separat messen.

**Weitere Komponenten.** Kalman-Filter, EKF, UKF oder Partikelfilter für verrauschte Zustände. ARX, NARX, SINDy und Neural ODE für Identifikation. PID, LQR und MPC für passende thermische Erweiterungen. Später TD3, Offline-RL mit IQL/CQL, Multi-Agenten mit MAPPO, evolutionäre Mehrzieloptimierung mit NSGA-II. SimPy für diskrete Ereignisse, OpenModelica/FMI für gekoppelte physikalische Modelle. Keine Anbindung an reale Aktoren im öffentlichen Projekt.

**Abnahme.** Tests bei voller und leerer Batterie, NaN, unzulässigem Wirkungsgrad, Sensorverlust, negativem Preis und Neustart. Jede Episode muss Energie- und Kostenbilanz reproduzieren. Primär Kostendifferenz gegenüber D2 bei gleichem Endzustand, zusätzlich alle Verletzungen und Eingriffe. Negative Resultate publizieren.

## 2. Vertiefung und Referenztests

### Von der Simulation zur überprüfbaren Regelung

Die [CityLearn-Kennzahlen](https://www.citylearn.net/dev/kpis.html) trennen Kosten, Netzlast und Eigenverbrauch. [CityLearn](https://arxiv.org/abs/2012.10504) liefert einen Rahmen für spätere Mehrgebäudeversuche. [safe-control-gym](https://arxiv.org/abs/2109.06325) motiviert eigene Störungstests mit protokollierten Grenzverletzungen. Dessen Robotikresultate lassen keine Aussage über den Speicher hier zu.

```mermaid
sequenceDiagram
    participant E as Environment
    participant F as Forecast
    participant P as Policy
    participant S as Limits
    participant R as Recorder
    E->>F: Zeitpunkt und Datenstand
    F->>P: Nur damals verfügbare Prognose
    E->>P: Beobachtung
    P->>S: Sollleistung
    S->>E: Zulässige Aktion
    E->>R: Folgezustand und Kosten
    S->>R: Abweichung und Grund
```

| Objekt | Felder | Invariante |
|---|---|---|
| ForecastVintage | issued_at, available_at, targets, horizon, units, model_hash | verfügbare Zeit höchstens Entscheidungszeit |
| StepRecord | episode, tick, observation, request, executed, reward, energy_before, energy_after | genau eine Ausführung je Tick |
| ConstraintEvent | bound, requested, projected, cause, infeasible | Eingriff und physischer Verstoß sind unterschiedliche Größen |
| EpisodeSummary | terminal_kwh, cost_eur, imports_kwh, max_kw, interventions, violations | aus Einzelzeilen vollständig rekonstruierbar |
| TwinCalibration | plant_rev, identification_window, parameter_bounds, residuals | Identifikation nur im Trainingszeitraum |

### Optimierungsproblem und kontrollierte Varianten

Im MPC zum Zeitpunkt $t$ über $H$ Schritte minimieren. Der Term für den Spitzenbezug wird nur verwendet, wenn das gewählte Tarifszenario ihn vorsieht.

$$
\min_{p_{t:t+H-1}}\left[\sum_{j=0}^{H-1} C_{t+j}+c_{peak}z+\lambda|E_{t+H}-E^*|\right],\quad
z\geq\max(0,g_{t+j}).
$$

$E^*$ ist ein vorher vereinbarter Zielwert. Den Absolutwert durch eine Hilfsvariable mit zwei linearen Ungleichungen abbilden. Für periodenbezogene Spitzenentgelte den bisherigen Peak als Untergrenze führen und nur den Zuwachs abrechnen. Ausschließlich die erste optimierte Aktion ausführen, anschließend mit neuen Messwerten lösen. Ein weicher Zielterm im Planungshorizont ersetzt keine identische Endbedingung im finalen Vergleich.

**RL-Schnittstelle.** Normalisierte kontinuierliche Aktion in $[-1,1]$ auf kW abbilden, anschließend projizieren. Beobachtung umfasst aktuellen SoC, letzte zulässige Messung, Zeit als Sinus und Cosinus, verfügbare Prognose und Missingness-Maske. Bei einem tatsächlich endlichen Horizont Restzeit mitgeben. PPO als On-Policy-Referenz und SAC mit Replay-Puffer getrennt trainieren. Über zukünftige Testtage weder Normalisierer noch Puffer aktualisieren. Beim Vergleich das unskalierte Kostenkonto verwenden.

**Netzqualität.** Für Import $u_t=\max(0,g_t)$ sind Lastfaktor und mittlere absolute Laständerung

$$
LF=\frac{\sum_t u_t}{T\max_t u_t},\qquad
R=\frac{1}{T-1}\sum_{t=2}^T|u_t-u_{t-1}|.
$$

Bei fehlendem Import LF als undefiniert ausweisen. $R$ bezieht sich auf ein festes Intervall. Bei unterschiedlichen Abtastraten vorher harmonisieren. Neben dem Gesamtwert jeweils die schlechteste Woche zeigen.

### Zweiter ausführbarer Test für die Netzkopplung

Diesen Block gemeinsam mit der Batterie-Funktion aus dem vorherigen Abschnitt ausführen. Die Netzgrenzen sind hier in kW, positiv für maximal zulässige Beträge in der jeweiligen Richtung.

```python
def coupled(e, request, net_without_battery, max_import, max_export):
    if not all(map(isfinite, (request, net_without_battery, max_import, max_export))):
        raise ValueError("nonfinite")
    if min(max_import, max_export) < 0:
        raise ValueError("grid limit")
    low = max(battery_step(e, -4)[1], -max_export - net_without_battery)
    high = min(battery_step(e, 4)[1], max_import - net_without_battery)
    if low > high:
        raise ValueError("infeasible")
    e2, p = battery_step(e, min(high, max(low, request)))
    return e2, p, net_without_battery + p

assert coupled(5, -5, 3.2, 8, 0)[1:] == (-3.2, 0.0)
try:
    coupled(1, -3, 10, 5, 0)
except ValueError as exc:
    assert str(exc) == "infeasible"
else:
    raise AssertionError("infeasible state accepted")
```

Die Grenze von 4 kW folgt hier der kleinen Referenzfunktion. Im Repo einmalig aus einem validierten BatterySpec lesen. Bei unlösbaren Situationen keine erfundene Leistungsbilanz buchen. Die Episode mit Zeitpunkt und Ursache als fehlgeschlagen zählen. Lastabwurf oder PV-Abregelung wären explizite weitere Stellgrößen mit eigenem Kostenmodell.

**Störungskatalog.** Jeweils isoliert einen Preisvorzeichenwechsel, vier fehlende Messungen, eine um einen Schritt verspätete Prognose, verringerte Kapazität und geänderten Wirkungsgrad einspielen. Anschließend eine kombinierte Stresswoche. Für jede Variante Controllerzustand zurücksetzen, Trainingsseed und Szenarioseed protokollieren und Regret gegenüber einer unter identischen Grenzen gerechneten Oracle-Lösung separat ausweisen.

## 3. Architektur und Module

### Grenzen des Repositories

PredictiveMaintenanceMLOps liefert die Tracking-Struktur. FigureKit zeichnet Kosten- und Zustandsverläufe. Keine Physik oder Reward-Logik in ResearchKit verschieben. Die Anwendung startet als modularer Monolith. Die Domäne bleibt unabhängig von UI, Datenbanken, Modellanbietern und Netzwerk. ResearchKit ist das im Portfolio vorgeschlagene gemeinsame Repository. Die Namen der Pakete und Schnittstellen sind Planungsentscheidungen.

```mermaid
flowchart TD
    UI["React oder CLI"] --> UC["Anwendungsfälle"]
    UC --> DOM["DigitalTwinRL Fachlogik"]
    UC --> PORT["Fachliche Ports"]
    IMP["Adapter und Strategien"] --> PORT
    BOOT["Composition Root"] --> IMP
    BOOT --> UC
    UC --> RK["ResearchKit Verträge"]
    RUN["Benchmark Runner"] --> UC
    RUN --> SC["Separater Scorer mit Referenzen"]
```

Die Pfeile zeigen Abhängigkeiten. Konkrete Adapter implementieren die Ports. Der Runner übergibt dem Scorer erst nach dem Abschluss unveränderliche Vorhersagen. Der Modellprozess erhält keinen Zugriff auf die versteckten Referenzen.

```text
DigitalTwinRL/
  apps/{cli/,api/,web/}
  src/digitaltwinrl/
    domain/{plant/,tariff/,controller/,constraints/}
    application/{run_case.py,compare.py,export_report.py}
    ports/
    adapters/{gymnasium/,highs/,citylearn/,boptest/}
    bootstrap/
  protocols/twin.battery/v1/{protocol.yaml,metrics.yaml,splits.json}
  data/{manifests/,fixtures/}
  research/{papers/,hypotheses/,ablations/,findings/}
  tests/{unit/,contracts/,integration/,regression/,e2e/}
  reports/{figures/,tables/,limitations.md}
  docs/{architecture/,adr/,examples/,backlog/}
  .github/workflows/{ci.yml,benchmark.yml,release.yml}
  pyproject.toml · uv.lock · README.md · AGENTS.md
  MODEL_CARD.md · DATA_CARD.md · CITATION.cff · SECURITY.md · LICENSE
```

| Fachmodul | Schnittstelle | Erster Vertragstest |
|---|---|---|
| `plant` | `Plant.step` | Energie ohne Aktion konstant |
| `tariff` | `ForecastPort.predict` | Negative Preise nicht abschneiden |
| `controller` | `Controller.act` | Kein Zugriff auf spätere Prognosen |
| `constraints` | `ConstraintSet.project` | Unlösbaren Schritt explizit melden |

**UI.** Ein gemeinsamer Cursor koppelt Ladezustand, Netzleistung, Prognose und tatsächliche Preise. Gewünschte und ausgeführte Aktion als eigene Linien zeigen.

**ResearchKit.** Zuerst `bb-research-contracts`, `bb-research-bench` und `bb-research-testkit` als schmale Pakete. Optionale Bausteine für dieses Projekt sind artifacts, uncertainty, integrations. Eigene Lockdatei im Fachrepo, veröffentlichte Wheels statt relativer Pfade. Gemeinsame Schnittstellen als Protocols mit typisierten Eingaben und Ergebnissen. Eine neue Strategie bekommt einen freigegebenen [Entry Point](https://packaging.python.org/en/latest/specifications/entry-points/), eine unveränderliche ID, eine Version und einen Vertragstest. Keine Imports aus beliebigem Nutzertext. Änderungen vor Freigabe mit einem Mini-Lauf in jedem betroffenen Consumer testen. Der gemeinsame [uv-Workspace](https://docs.astral.sh/uv/concepts/workspaces/) bleibt auf die zentralen Pakete beschränkt.

### Design Patterns als konkrete Entscheidungen

| Problem | Muster | Umsetzung und Abnahmetest |
|---|---|---|
| Modell oder Datenbank wechseln | Ports & Adapters, Dependency Inversion | Domäne importiert keine Anbieter-SDKs. Derselbe Test läuft mit Fake und echtem Adapter |
| Algorithmen vergleichen | Strategy | Konfiguration wählt registrierte Strategie, gleiche Eingaben für alle |
| Objekte zusammensetzen | Composition Root und Factory | Nur `bootstrap/` erzeugt konkrete Clients. Keine global editierbare Registry |
| Teure Schritte wiederholen | Pipeline mit unveränderlichen Zwischenprodukten | Nach Parserwechsel werden nur abhängige Indizes und Ausgaben neu berechnet |
| Fachliche Fallzustände | State Machine | Ungültiger Übergang von Entwurf zu Veröffentlichung schlägt fehl |
| Lange Jobs | Command und idempotente Verarbeitung | Doppelte Jobzustellung erzeugt genau eine gültige Publikation |
| Seiteneffekte bei DB-Schreibvorgängen | Transactional Outbox bei asynchronem Betrieb | Status und Ereignis in gleicher Transaktion, Consumer dedupliziert |
| Externe Formate ändern sich | Anti-Corruption Layer | FHIR, DICOM, Gesetzes-XML und Simulatorformate an der Grenze übersetzen |
| Metriken und Limits | Decorator | Zeit und Speicher messen, ohne Modellcode zu ändern |
| Neue Algorithmen erproben | Shadow Mode und Feature Flag | Kandidat schreibt eigenen Ergebnissatz, keine Auswirkung auf Referenzentscheidungen |

Für lokale Experimente reicht ein Prozess mit CLI. Erst GPU-Auslastung, fehleranfällige Decoder oder besondere Datenrechte rechtfertigen getrennte Worker. Bei nicht vertrauenswürdigen Medien ist Prozessisolation von Beginn an einzuplanen.

## 4. Datenverträge und API

### Gemeinsames Datenmodell

```mermaid
erDiagram
    DATASET ||--o{ SPLIT : defines
    SPLIT ||--o{ RUN : supplies
    PROTOCOL ||--o{ RUN : governs
    COMPONENT ||--o{ RUN : implements
    RUN ||--o{ PREDICTION : produces
    RUN ||--o{ ARTIFACT : writes
    PREDICTION ||--o{ EVIDENCE : cites
    RUN ||--o{ SCORE : measures
    SCORE }o--|| METRIC : uses
    RUN ||--o{ REVIEW : receives
```

Das Diagramm zeigt die primäre Komponente eines Runs. Weitere Modelle, Promptversionen, Indizes und Simulatoren werden in einer Zuordnung `run_components(run_id, role, component_id, digest)` gespeichert. Eine Prediction kann mehrere Belege referenzieren. Den Katalog gemeinsam genutzter Belege über eine Zuordnungstabelle anbinden.

| Objekt | Pflichtfelder und Typen | Invarianten |
|---|---|---|
| DatasetManifest | id, revision, sha256, source_uri, license_ref, allowed_uses[], sensitivity, group_key, schema_rev | Herkunft und erlaubte Nutzung müssen geklärt sein |
| SplitManifest | id, dataset_digest, method, seed, partitions, exclusions, digest | Keine Gruppe in verschiedenen Partitionen |
| ComponentSpec | id, version, kind, entrypoint, digest, params, capabilities[], license_ref | Aufgelöste Konfiguration archivieren |
| Protocol | id, version, task, input_schema, label_schema, metric_specs[], budget, stop_rules | Keine nachträgliche Änderung beim Ergebnisvergleich |
| RunSpec | id, study_id, protocol_ref, components[], seed, split_ref, environment_ref, config_digest | ID für Ausführung, Fingerprint für Inhalt |
| Prediction | run_id, case_id, status, value, confidence, evidence_ids[], reason_code | Abstention hat leeren Wert und Grund, Erfolg hat wohldefinierten Wert |
| Evidence | id, source_snapshot, locator, extracted_at, valid_from, valid_to, relation | Locator verweist auf konkrete Passage, Region oder Zeitspanne |
| MetricSpec | name, version, unit, direction, population, aggregation, missing_policy | Grenzfälle und Nenner dokumentieren |
| Score | run_id, metric_ref, stratum, estimate, n, lower, upper, method | Fehlender Wert mit Grund, keine stillen Nullen |
| Artifact | id, uri, media_type, size_bytes, digest, access_class, retention | Vertraulichkeit des Ausgangsmaterials vererben |
| Review | artifact_digest, reviewer_role, decision, rationale, reviewed_at | Änderung am Dokument hebt Freigabe auf |

UTC-Zeitstempel in RFC 3339, lokale Rechtsdaten als Kalendertag mit Zuständigkeitsbereich, physikalische Größen immer mit Einheit. Konfidenz nur als Wahrscheinlichkeit kennzeichnen, wenn Ereignis, Referenzpopulation und Kalibrierung definiert sind. Geld in Minor Units oder Decimal, kein gerundeter Displaywert als Recheneingabe. Rohdaten, abgeleitete Tabellen und veröffentlichbare Zusammenfassungen getrennt speichern.

### Studienplan für dieses Repository

```json
{
  "schema_version": "1.0",
  "study_id": "dt-pilot-001",
  "protocol": "twin.battery@1",
  "dataset": "digitaltwinrl-fixtures@1",
  "split": "scenario_block@1",
  "group_key": "scenario_block",
  "variants": [
    {
      "id": "mpc",
      "revision": "1"
    },
    {
      "id": "sac",
      "revision": "1"
    }
  ],
  "primary": "total_cost_eur@1",
  "direction": "min",
  "seeds": [
    17,
    29,
    43
  ],
  "network": "disabled",
  "fixed": {
    "step_minutes": 15,
    "horizon_steps": 96,
    "initial_kwh": 5,
    "terminal_kwh": 5
  }
}
```

Das Beispiel ist eine Konfigurationsvorlage. Vor Ausführung alle symbolischen IDs auf reale Versionen, Rechte und Hashes auflösen. Fixtures prüfen die Mechanik. Für aussagekräftige Messungen eigene Entwicklungs- und Testmanifeste einfrieren.

### Maschinenlesbares Minimalformat für Metriken

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "additionalProperties": false,
  "required": ["run_id", "metric", "n", "estimate", "status"],
  "properties": {
    "run_id": {"type": "string", "minLength": 1},
    "metric": {"type": "string", "pattern": "^[a-z_]+@[1-9][0-9]*$"},
    "n": {"type": "integer", "minimum": 0},
    "estimate": {"type": ["number", "null"]},
    "status": {"enum": ["ok", "undefined", "failed"]}
  },
  "if": {"properties": {"status": {"const": "ok"}}},
  "then": {"properties": {"estimate": {"type": "number"}, "n": {"minimum": 1}}},
  "else": {"properties": {"estimate": {"type": "null"}}}
}
```

Die vollständige Schemafamilie braucht zusätzlich Wertebereiche je Metrik, Strata, Intervallmethode und Fehlergründe. Zwischen `undefined` etwa bei fehlenden Positivfällen und einem technischen Fehler unterscheiden. Ein Importer validiert erst das Schema, dann Fremdschlüssel und domänenübergreifende Invarianten.

### Schnitte für API, CLI und MCP

| Operation | Schnittstelle | Semantik |
|---|---|---|
| Studie prüfen | `POST /v1/studies/validate` | Verweist auf bekannte Ressourcen, keine Trainingsausführung |
| Run starten | `POST /v1/runs` | Idempotency-Key pro Benutzer und Inhalt, 202 und Run-ID |
| Fortschritt | `GET /v1/runs/{id}/events` | SSE mit monotoner Sequenznummer und Resume |
| Unterbrechen | `POST /v1/runs/{id}/cancel` | Kooperativer Abbruch, keine Veröffentlichung halber Artefakte |
| Vergleichen | `POST /v1/comparisons` | Bei unpassenden Protokollen 409 mit Differenzliste |
| Freigeben | `POST /v1/reviews` | Digest, Rollenprüfung, Begründung und erwartete Revision |
| Bericht | `GET /v1/reports/{id}` | Nur autorisierte redigierte Ansicht, keine freien Dateipfade |

Die CLI ruft lokal dieselben Use Cases auf. Vorschlag für spätere Befehle ist `research validate study.json`, `research run study.json --offline` und `research compare A B`. MCP zunächst auf `list_protocols`, `get_run_summary` und `compare_runs` beschränken. Keine beliebigen Shell-Befehle, Datenbankabfragen oder Übergabe freier Server-URLs.

```mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> Validated
    Validated --> Queued
    Queued --> Running
    Running --> Scored
    Running --> Failed
    Running --> Cancelled
    Scored --> Reviewed
    Reviewed --> Published
    Reviewed --> Rejected
    Failed --> [*]
    Cancelled --> [*]
    Published --> [*]
    Rejected --> [*]
```

Ein Retry ist ein neuer Versuch mit `parent_run_id`. Pro Versuch gelten eigene Artefaktpfade. Beim Wiederaufnehmen müssen Eingaben, Checkpointversion und Zustände der Zufallsgeneratoren passen. Für teure Jobs einen Lease mit Ablaufzeit und Heartbeat nutzen.

### Datenbankkern für ein lokales Experiment

```sql
CREATE TABLE runs (
  run_id TEXT PRIMARY KEY,
  study_id TEXT NOT NULL,
  protocol_digest TEXT NOT NULL,
  split_digest TEXT NOT NULL,
  component_digest TEXT NOT NULL,
  seed INTEGER NOT NULL,
  attempt INTEGER NOT NULL CHECK (attempt > 0),
  state TEXT NOT NULL,
  UNIQUE(study_id, protocol_digest, split_digest, component_digest, seed, attempt)
);
CREATE TABLE predictions (
  run_id TEXT NOT NULL REFERENCES runs(run_id),
  case_id TEXT NOT NULL,
  group_id TEXT NOT NULL,
  status TEXT NOT NULL CHECK(status IN ('ok','abstain','failed')),
  value_json TEXT,
  reason_code TEXT,
  PRIMARY KEY(run_id, case_id),
  CHECK ((status = 'ok' AND value_json IS NOT NULL)
      OR (status <> 'ok' AND value_json IS NULL AND reason_code IS NOT NULL))
);
```

Für diesen Ausschnitt umfasst `component_digest` die aufgelöste Strategie einschließlich Konfiguration und Umgebung. Bei SQLite Fremdschlüssel pro Verbindung aktivieren. Vor Freigabe mit dem Splitmanifest abgleichen, ob alle erwarteten Fälle genau einmal vorliegen. Das SQL erzwingt keine gültige JSON-Struktur. Diese Prüfung übernimmt die Vertragsschicht.

## 5. Benchmark und Aktualisierung

### Was ein fairer Vergleich verlangt

Vor dem ersten Ergebnis die Hypothese, den Anwendungsbereich, Ausschlüsse, Mindestverbesserung, Primärmetrik und maximal akzeptablen Schaden festlegen. Protokolländerungen im Git-Verlauf begründen. Es gibt keinen fachübergreifenden Gesamtscore, der juristische Fehler gegen niedrigere GPU-Kosten verrechnet.

```mermaid
flowchart TD
    H["Hypothese und Budget einfrieren"] --> D["Datenrechte und Gruppen prüfen"]
    D --> V["Train und Entwicklung"]
    V --> K["Kandidat und Schwelle fixieren"]
    K --> T["Versiegelter Test mit Baseline"]
    T --> P["Paarweiser Vergleich und Fehleranalyse"]
    P --> G{"Kriterien erfüllt?"}
    G -->|Ja| R["Review und versionierter Bericht"]
    G -->|Nein| N["Negatives Ergebnis dokumentieren"]
    N --> H
```

| Suite | Zweck | Daten | Ausführung |
|---|---|---|---|
| smoke | Installation und Vertragsprüfung | kleine künstliche Grenzfälle | jeder PR, CPU, offline |
| regression | bekannte Fehler reproduzieren | öffentliche versionierte Fixtures | PR mit betroffenen Komponenten |
| development | Modellwahl und Ablationen | train/dev, beliebig oft, Tests protokolliert | manuell oder geplant |
| release | finale Aussage | zuvor unberührter Holdout | kontrollierter Releasejob |
| external | Übertragbarkeit | andere Quelle, Zeit, Einrichtung, Generator oder Klima | vor weitergehenden Aussagen |

Ein öffentlicher Test mit veröffentlichten Labels ist eine Regressionssuite. Für neue wissenschaftliche Aussagen jeweils frische oder extern verwaltete Testfälle vorsehen. Nach Sichtung fehlerhafter Testfälle betroffene Fälle ins Entwicklungsset der nächsten Generation überführen und die historische Auswertung erhalten.

### Einheit des Vergleichs

| Labor | Trenneinheit beim Split | Auswertung | Belastungstest |
|---|---|---|---|
| DigitalTwinRL | kompletter Wetterblock, Gebäude, Zeitraum | Szenarien und Trainingsseeds hierarchisch | Preiswechsel, Messausfall, Modellabweichung |

Fälle mit mehreren Gruppenbezügen über verbundene Komponenten zusammenführen. Wenn eine Komponente fast den gesamten Datensatz umfasst, Aufgabe oder Datengrundlage ändern und die Einschränkung dokumentieren. Eine höhere Zahl an Einzelbildern ersetzt keine unabhängigen Ursprünge.

### Statistische Auswertung

Für gepaarte Scores $s$ pro unabhängiger Einheit $i$:

$$
\Delta=\frac{1}{n}\sum_{i=1}^{n}(s_{B,i}-s_{A,i}).
$$

Bei Kostenmetriken die gewünschte Richtung im Bericht ausdrücklich markieren. Beim Bootstrap dieselben gezogenen Gruppen für A und B verwenden. Nichtadditive Metriken wie PR-AUC auf den gezogenen Rohvorhersagen jeweils vollständig neu berechnen. Für zeitliche Abhängigkeiten Block-Bootstrap, für gepaarte binäre Ergebnisse bei unabhängigen Paaren McNemar, für viele bestätigende Vergleiche beispielsweise Holm-Korrektur verwenden. Konfidenzintervalle, Effektgröße und Fallanzahl ausweisen. Bei wenigen Gruppen Einzelergebnisse und Unsicherheit offenlegen.

- **Fehlerquoten.** Geplante Fälle bleiben im Nenner. Technische Abbrüche, fachliche Enthaltung und falsche Antworten getrennt ausweisen. Bedingte Qualität immer neben Coverage berichten.
- **Kalibrierung.** Brier Score als Mittel von $(p_i-y_i)^2$, Reliability Diagram und ECE mit vorab definierten Bin-Grenzen. Kalibrator auf separater Validierungsmenge fitten. Temperature Scaling, Platt Scaling und Isotonic Regression gegeneinander prüfen.
- **Unsicherheit.** Ensembles, MC Dropout und konforme Vorhersagemengen als optionale Strategien. Garantien konformer Verfahren hängen u. a. von der Austauschbarkeit der Daten ab. Bei Verteilungswechsel Abdeckung erneut messen.
- **Leistung.** Kaltstart separat, Warm-up fest, gleiche Parallelität und Batchgröße, GPU vor Zeitmessung synchronisieren. p50/p95, Durchsatz, Peak RAM/VRAM, Token, Modellgröße und Kosten pro erfolgreichem Fall berichten.
- **Stochastik.** Pilot mit mehreren Seeds, danach Stichprobenumfang nach beobachteter Streuung und kleinster relevanter Differenz planen. Bei RL zusätzlich Interquartilsmittel und Leistungsprofile nach [Agarwal et al.](https://arxiv.org/abs/2108.13264) prüfen.

### Ein neues Verfahren hinzufügen

1. Paper, Lizenz, behauptete Verbesserung, erwartete Fehler und Rechenbudget in `research/papers/` erfassen.
2. Eigenen Adapter mit stabiler ID schreiben. Trainingszugriff über separaten Fit-Port, Inferenz ohne Zugriff auf Labels.
3. Testfälle für leere Eingabe, falsche Version, Timeout, beschädigtes Artefakt und reproduzierbare Ausgabe ergänzen.
4. Identische Daten und Einstellungen auf der Entwicklungssuite wiedergeben. Erst nur eine Komponente wechseln.
5. Zwei Modi unterscheiden. Gleiche Ressourcen beantworten die Effizienzfrage. Gleiches Tuningbudget je Modell beantwortet die Frage nach bestmöglicher Leistung.
6. Schwellenwerte vor dem finalen Test sperren. Baseline und Kandidat im selben Laufkontext ausführen.
7. Ergebnis, Negativbefunde, Kosten, bekannte Grenzen und Migration dokumentieren. Erst nach fachlichem Review in die Referenzkonfiguration übernehmen.
8. Alte Gewichte, Container-Digests und Konfigurationen weiter referenzierbar halten, soweit die Lizenz es zulässt.

Bei einem Versionswechsel von Daten und Modell ein 2×2-Experiment mit altem und neuem Modell auf altem und neuem Korpus durchführen, sofern alle Kombinationen zulässig sind. Damit wird sichtbar, ob das Ergebnis auf bessere Daten oder einen Modellwechsel zurückgeht.

### Aktualisierung ohne Verlust historischer Vergleichbarkeit

Monatlich neue Arbeiten aus arXiv, ACL Anthology, OpenReview, Fachzeitschriften, Modellkarten und offiziellen Projektreleases sichten. Geänderte Gesetzesquellen bei einem späteren Aktualitätsversprechen häufiger auf erlaubtem Weg prüfen. Jeder Bericht nennt den letzten erfolgreich verifizierten Quellenstand. Eine fehlgeschlagene Synchronisation sichtbar markieren. Kein automatisches Umschalten auf einen neuen Stand.

| Registerfeld | Beispiel oder Regel |
|---|---|
| paper_id, revision, URL | stabile DOI oder arXiv-ID samt tatsächlich geprüfter Version |
| status | Preprint, begutachtete Veröffentlichung, offizielle Dokumentation, eigener Versuch |
| claim und task | konkrete widerlegbare Aussage für genau eine Aufgabe |
| code, weights, data | getrennte Verfügbarkeit, Herkunft, Lizenz, Zugang und Hash |
| protocol_match | gleiche Population, Splits, Informationslage, Metrik und Budget? |
| reproduction | ausstehend, teilweise, reproduziert, widersprüchlich oder blockiert |
| decision | übernehmen, als Alternative behalten, erneut prüfen oder verwerfen |
| revisit | Auslöser wie neue Gewichte, neuer Datensatz, Fehlerkorrektur oder Lizenzänderung |

Die in den Fachkapiteln verlinkten arXiv-Einträge sind Forschungsbeiträge. Veröffentlichungsstatus und Reproduzierbarkeit einzeln bewerten. Eine Publikation allein garantiert weder offene Gewichte noch weiterverteilbare Daten. Alle Links sind Rechercheeinstiege. Vor einer automatisierten Pipeline Zugänglichkeit, aktuelle Nutzungsrechte und konkrete Revision je Quelle fixieren.

## 6. Betrieb und Sicherheit

### Betriebsprofile

| Profil | Bestandteile | Zweck |
|---|---|---|
| CPU lokal | Python 3.12, uv, JSONL oder SQLite, kleine Fixtures, pytest | Jede Demo ohne externe Dienste |
| Einzelne GPU | PyTorch, optional llama.cpp oder Ollama, Modellcache, lokale Messung | Forschung auf der vorhandenen 8-GB-Karte |
| Team | FastAPI, PostgreSQL, Artefaktspeicher, MLflow, OpenTelemetry, React | parallele Studien mit Rollen |
| Skalierung bei Bedarf | isolierte Worker, Queue, Object Storage, Prometheus/Grafana, später Kubernetes | unabhängige Rechen- oder Vertrauensgrenzen |

Die vorhandene Quadro RTX 4000 und RTX 3050 einzeln profilieren. VRAM nicht als automatisch gemeinsamen Speicher planen. Mit CPU-Baselines, kleinen Embeddings, 4B-Quantisierung, kurzem Kontext und Batchgröße eins beginnen. Gewichte, KV-Cache, Aktivierungen und Treiber benötigen gemeinsam Platz. Keine generelle Zusicherung, dass eine bestimmte Variante auf 8 GB läuft. Kleine 2D-Datensätze, eingefrorene Encoder, LoRA/QLoRA und Gradient Accumulation priorisieren. Größere Diffusions- und Videoläufe optional. Ein OOM bleibt im Ergebnis als Ressourcenfehler sichtbar.

**Windows und Linux.** Plattformneutrale Pfade mit pathlib, UTF-8, UTC, reproduzierbare Pfadauflösung über Konfiguration. WSL2-Daten im Linux-Dateisystem halten, wenn viele kleine Dateien gelesen werden. CPU-Vertragstests unter Windows und Ubuntu. GPU-Performance nur innerhalb einer festen Rechnerklasse vergleichen. C++20, CMake, Conan und ONNX nur bei nachweisbarem Inferenzbedarf. Bei nativer Portierung Vorverarbeitung, Eingabe- und Ausgabetensoren mit dokumentierter Toleranz vergleichen.

### Datenfluss und Bedrohungsmodell

| Risiko | Kontrolle | Nachweis |
|---|---|---|
| Datenabfluss über Traces | Positivliste für Felder, keine Rohprompts, personenbezogenen Objekte oder Medien in Telemetrie | künstliche Marker dürfen in Logs und Reports nicht auftauchen |
| Anweisungen in Quellen | Quellen als Daten, getrennte Systemregeln, keine Werkzeugrechte im Extraktor | Dokument mit fremder Handlungsanweisung ändert keine Berechtigung |
| Unsichere Modellartefakte | versionierte erlaubte Quellen, Hash und Herkunft prüfen, bevorzugt Safetensors, keine unkontrollierte Codeausführung | beschädigter Download beendet Import vor Modellstart |
| Paketverwechslung | eindeutige Paketquelle, Lockfile, freigegebene Wheels, Abhängigkeitsprüfung | unbekannter Paketlieferant wird abgelehnt |
| Fremde Medien und Archive | isolierter Decoder, keine Netzrechte, Limits für Größe, Pfade, Auflösung und Rechenzeit | defekte Datei führt zu kontrolliertem Fehler |
| Zugriff auf fremde Fälle | objektbezogene Autorisierung je Abruf, getrennte Stores, minimale Rechte | zweite Testidentität kann Fall und Artefakt nicht lesen |
| Doppelte Ausführung | eindeutiger Schlüssel, atomisches Commit, idempotenter Consumer | wiederholte Zustellung hinterlässt ein finales Ergebnis |
| Vergifteter Cache | Schlüssel enthält Schema, Daten, Rechtebereich, Modell, Code und Parameter | Rollenwechsel oder neues Modell erzwingt getrennten Eintrag |
| Testdaten im Training | isoliertes Testvolume, Hash- und Gruppenprüfung, Zugriff nur im Scorer | absichtlich überlappende ID blockiert Run |
| Fehlerhafte Freigabe | Review mit Artefaktdigest, Audit-Ereignis, unveränderliches Release | nach Änderung ist neue Freigabe nötig |

Datenklassen `public`, `synthetic-reviewed`, `restricted` und `sensitive` explizit setzen. Unbekannte Herkunft bleibt gesperrt. Sensible Verarbeitung standardmäßig deaktiviert. Für eventuelle reale Anwendungen Datenminimierung, Rechtsgrundlage, Löschkonzept, Berechtigungen, Aufbewahrung, Backup-Löschung und ggf. Datenschutz-Folgenabschätzung vorab klären. Ein pseudonymisierter Datensatz kann weiterhin personenbezogen sein. Löschbare Inhalte von unveränderlichen technischen Ereignissen trennen. Keine identifizierenden Werte in einem dauerhaften Audit-Log.

### CI/CD mit geringem Minutenverbrauch

1. **Pull Request.** Nur betroffene Pakete und deren abhängige Consumer-Suites wählen. Erst Formatting, Lint, Typen, Schema- und Importgrenzen. Dann Unit- und Property-Tests. Für gemeinsame Verträge immer alle fünf Mini-Suiten. Keine GPU, keine echten Fälle, keine externen Modellabfragen.
2. **Merge.** Wheels bauen, in frischer Umgebung installieren, CLI und API testen, Docker-Image falls relevant bauen, SBOM erzeugen und Abhängigkeiten prüfen. Ein gesonderter Job testet, dass kein lokaler Workspace-Import ein fehlendes Wheel verdeckt.
3. **Geplanter Dev-Lauf.** Auf kontrolliertem Runner bei neuen Eingaben oder Komponenten Benchmarks mit freigegebenen Entwicklungsdaten starten. Unveränderte teure Features über validierte Caches wiederverwenden. Keine unüberprüften externen Pull Requests auf privaten Runnern.
4. **Release.** Expliziter manueller Start für geschützte Holdouts, Ergebnisreview, Artefakt-Attestierung, Changelog, reproduzierbare Berichtsgenerierung. Kein automatischer Push vertraulicher Dateien. Kosten- und Laufzeitlimit setzen.
5. **Nach Release.** Rollback auf vorherige Artefaktversion testen. Geänderte Quellen und Softwarestände als neue Kandidaten behandeln. Ein geplanter Aktualisierungslauf öffnet bei Bedarf einen überprüfbaren Änderungsvorschlag.

[GitHub empfiehlt das Fixieren von Actions auf vollständige Commit-SHAs](https://docs.github.com/en/actions/reference/security/secure-use). Standardberechtigung `contents: read`, Schreib- und OIDC-Rechte nur in benötigten Releasejobs. Reusable Workflows ebenfalls unveränderlich referenzieren. Keine lang lebenden Veröffentlichungstoken in den Repos. [MLflow Dataset Tracking](https://mlflow.org/docs/latest/dataset) für Datensatzbezug nutzen, die kanonischen Manifeste dennoch im portablen Format behalten.

### Beobachtbarkeit und Wiederherstellung

Ein Trace spannt `resolve → load → preprocess → infer → score → publish` auf. Attribute sind Run-ID, Komponenten-ID, Dauer, Größenklasse und Fehlercode. Keine Falltexte in Span-Namen. Prometheus-Metriken für Queue-Länge, Versuche, Fehlerquoten, Ressourcen und Latenz, keine Fall-IDs als Labels. Im UI zwischen Datenfehler, Modellfehler, Richtlinienabbruch und Infrastrukturfehler unterscheiden.

Nur vorübergehende Netzwerkfehler mit begrenztem Backoff und Jitter erneut versuchen. Fehlerhafte Eingaben und unzulässige Operationen sofort beenden. Ist ein Modell nicht verfügbar, keinen stillen Ersatz im laufenden Benchmark verwenden. Ein expliziter Fallback ist eine eigene Variante. Wiederherstellung monatlich mit Mini-Studie aus Datenmanifest und Artefaktarchiv testen.

## 7. Umsetzungsplan und Abnahme

### Aufbau der ersten vier Epics

RK-01 bezeichnet das gemeinsame Manifest und die Ergebnisverträge. RK-02 ist der Offline-Runner mit gepaarter Auswertung. RK-04 ist die gemeinsame Interviewlogik mit fachlichen Policies. Diese Bausteine sind geplant. Bis zu ihrem Release die Verträge mit lokalen Testdoubles erproben und die Schnittstellen für beide Implementierungen prüfen.

| Epic | Voraussetzung | Liefergegenstand | Abnahme |
|---|---|---|---|
| DT-01 | RK-02 | Batterieumgebung und Replay | Bilanztests und deterministischer Reset bestehen |
| DT-02 | DT-01 | Preisregel, MPC und Oracle | gleicher Endzustand, Zukunftszugriff nur beim Oracle |
| DT-03 | DT-02 | SAC/PPO und Projektion | angeforderte sowie ausgeführte Aktion archiviert, Seeds separat |
| DT-04 | DT-03 | externer Szenarioadapter | neuer Wetterblock und Sensorausfall ohne verdeckte Datenlecks |

### Erster Issue-Vorschlag

```yaml
id: DT-01-01
title: "Check battery state transitions and grid limits"
labels: [type:feature, scope:digitaltwinrl, priority:high]
module: plant
tests:
  - empty_battery
  - full_battery
  - infeasible_grid
evidence: [test_report, fixture_manifest, limitations]
```

**Arbeitsanweisung für Coding-Agenten.** Zuerst die Fachverträge, das jeweilige Epic und die lokalen Projektregeln lesen. Einen fehlschlagenden Grenzfall schreiben, dann den kleinsten betroffenen Adapter oder Use Case ändern. Keine Referenzlabels oder Entscheidungsschwellen zur Verbesserung eines Testresultats bearbeiten. Geänderte Dateien, ausgeführte Tests, verbleibende Grenzen und Auswirkungen auf ResearchKit im Pull Request festhalten. Fachliche Annahmen als Architecture Decision Record versionieren.

### Definition of Done

- [ ] Frischer Clone startet eine dokumentierte CPU-Demo ohne privaten Schlüssel.
- [ ] Code, Modell, Daten, Split, Umgebung und Konfiguration sind versioniert.
- [ ] Baseline und Kandidat verwenden gleiche zulässige Informationen.
- [ ] Negativfälle, Abbruch, Speichergrenze und Versionsfehler sind getestet.
- [ ] Ergebnis mit Fallzahl, Streuung, Ausfällen, Hardware und Grenzen veröffentlicht oder als noch ungemessen markiert.
- [ ] Quellrechte, Modellbedingungen, Datenschutz und Freigabe der Beispieldaten dokumentiert.
- [ ] CI installiert das gebaute Paket und prüft Windows und Linux entsprechend der Unterstützungsmatrix.
- [ ] Migration und Rückfall auf die letzte funktionierende Version nachvollziehbar.
- [ ] Englisches README, Architekturdiagramm, kurze Demo, Datenkarte, Modellkarte und CITATION.cff aktuell.

### Releasebericht als Vorlage

| Variante | Protokoll und Split | n Gruppen | Primärwert und 95-%-Intervall | Δ zur Referenz | Abdeckung | p95 und VRAM | Entscheidung |
|---|---|---:|---|---|---|---|---|
| Referenz | einzutragen | – | ungemessen | – | – | – | offen |
| Kandidat | einzutragen | – | ungemessen | – | – | – | offen |

Keine erfundenen Beispielwerte als Projektergebnisse übernehmen. Für jedes veröffentlichte Ergebnis einen reproduzierbaren Aufruf und eine Ergebnisdatei verlinken.
