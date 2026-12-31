## 7. DigitalTwinRL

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

