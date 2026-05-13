# Puerto Sobrecargado — Discrete-Event Simulation

Simulation of a supertanker port with **3 docks** and **1 tugboat**.  
**Objective:** determine the average waiting time of ships before loading begins.

## Problem parameters

| Parameter | Distribution | Value |
|---|---|---|
| Ship inter-arrival | Exponential | mean = 8 h |
| Tanker size | Discrete | small 25%, medium 25%, large 50% |
| Loading time — small | Normal | μ=9 h, σ²=1 |
| Loading time — medium | Normal | μ=12 h, σ²=2 |
| Loading time — large | Normal | μ=18 h, σ²=3 |
| Tug tow port→dock | Exponential | mean = 2 h |
| Tug tow dock→port | Exponential | mean = 1 h |
| Tug empty travel | Exponential | mean = 15 min |

## Project structure

```
puerto-sobrecargado/
├── README.md
├── requirements.txt
├── informe/
│   └── informe.md          # report (convert to PDF for submission)
├── src/
│   ├── __init__.py
│   ├── random_vars.py      # uniform, exponential, normal, poisson generators
│   ├── event.py            # Event(time, kind, payload)
│   ├── event_queue.py      # min-heap priority queue
│   ├── simulation.py       # base DES engine
│   ├── entities.py         # Tanker dataclass + random_tanker_size()
│   ├── stats.py            # HarborStats accumulator
│   └── main.py             # HarborSimulation + CLI
├── results/
│   ├── run_001.csv
│   └── plots/
│       └── wait_times.png
└── tests/
    └── test_random_vars.py
```

## Installation

```bash
pip install -r requirements.txt
```

## Running the simulation

```bash
# from the project root
python -m src.main
```

### CLI options

```
--sim-time  float   Simulation horizon in hours       (default: 5000)
--runs      int     Number of independent replications (default: 10)
--seed      int     Base random seed                  (default: 42)
--output    str     CSV output path                   (default: results/run_001.csv)
```

### Example

```bash
python -m src.main --sim-time 8000 --runs 20 --seed 100
```

## Running distribution tests

```bash
python tests/test_random_vars.py
```

## DES engine

The engine (`Simulation`) drives the simulation with a single min-heap of `Event` objects:

```python
while events and clock < until:
    ev = heappop(events)
    clock = ev.time
    handle(ev)
```

`HarborSimulation` overrides `handle()` and dispatches to six event handlers:

| Event | Meaning |
|---|---|
| `SHIP_ARRIVE` | New tanker arrives at port |
| `TUG_ARRIVE_DOCK` | Tug finishes towing tanker to dock → loading begins |
| `LOADING_DONE` | Tanker finishes loading; waits for tug |
| `TUG_ARRIVE_PORT` | Tug finishes towing tanker back to open sea |
| `TUG_ARRIVE_PORT_EMPTY` | Tug arrives at port without a tanker |
| `TUG_ARRIVE_DOCK_EMPTY` | Tug arrives at dock without a tanker |

### Tugboat decision rules

After every event the `_dispatch()` method checks (in order):

1. **Leave queue non-empty** → tow first finished tanker back to port.
2. **Free dock + waiting ships** → bring next waiting ship to a free dock.
3. **Nothing to do** → tug stays idle at current location.

If the tug needs to cross to the other side without a tanker it schedules an `*_EMPTY` event (Exp 15 min) and stores the intended next action in `_pending`.

## Output metrics

| Metric | Description |
|---|---|
| `avg_wait_before_dock_h` | **Primary:** mean time from arrival to start of loading |
| `std_wait_before_dock_h` | Standard deviation of the above |
| `max_wait_before_dock_h` | Maximum wait before dock across all ships |
| `avg_wait_after_loading_h` | Mean time from loading end to departure from dock |
| `avg_total_sojourn_h` | Mean total time in the system (arrival → departure) |
