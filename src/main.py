"""
Puerto Sobrecargado — Discrete-Event Simulation
================================================
3 docks, 1 tugboat.
- Ship arrival:         Exp(mean=8 h)
- Tanker sizes:         small 25%, medium 25%, large 50%
- Loading times (h):    small N(9,1), medium N(12,2), large N(18,3)
- Tug tow to dock:      Exp(mean=2 h)
- Tug tow to port:      Exp(mean=1 h)
- Tug empty travel:     Exp(mean=0.25 h = 15 min)

Tugboat priority rules (from problem statement):
  After towing to dock  -> (1) take ship waiting to leave; (2) if free dock+waiting ships: go to port; (3) idle at dock
  After towing to port  -> (1) if waiting ships+free dock: bring ship to dock; (2) idle at port
  After loading done    -> if tug idle: dispatch immediately
"""
import argparse
import csv
import math
import os
import random
from collections import deque

from src.simulation import Simulation
from src.entities import Tanker, random_tanker_size
from src.stats import HarborStats
from src.random_vars import exponential

# ── simulation constants (all times in hours) ────────────────────────────────
NUM_DOCKS = 3
ARRIVAL_MEAN = 8.0
TOW_TO_DOCK_MEAN = 2.0
TOW_TO_PORT_MEAN = 1.0
EMPTY_TRAVEL_MEAN = 15.0 / 60.0  # 15 minutes -> hours


# ── core simulation ───────────────────────────────────────────────────────────
class HarborSimulation(Simulation):
    def __init__(self, sim_time: float = 2000.0):
        super().__init__()
        self.sim_time = sim_time
        self.docks = [None] * NUM_DOCKS   # None = free, else Tanker
        self.port_queue = deque()          # ships waiting for dock + tug
        self.leave_queue = deque()         # (tanker, dock_id) done loading, waiting tug
        self.tug_busy = False
        self.tug_location = 'port'         # 'port' or 'dock'
        self._pending = None               # ('tow_to_dock'|'tow_to_port', tanker, dock_id)
        self.stats = HarborStats()
        self._next_id = 0

    # ── setup ─────────────────────────────────────────────────────────────────
    def setup(self):
        self.schedule(exponential(ARRIVAL_MEAN), 'SHIP_ARRIVE')

    def _free_docks(self):
        return [i for i, d in enumerate(self.docks) if d is None]

    def _new_tanker(self) -> Tanker:
        self._next_id += 1
        self.stats.total_ships += 1
        return Tanker(id=self._next_id, size=random_tanker_size(), arrival_time=self.clock)

    # ── event dispatcher ──────────────────────────────────────────────────────
    def handle(self, ev):
        {
            'SHIP_ARRIVE':           self._on_ship_arrive,
            'LOADING_DONE':          self._on_loading_done,
            'TUG_ARRIVE_DOCK':       self._on_tug_arrive_dock,
            'TUG_ARRIVE_PORT':       self._on_tug_arrive_port,
            'TUG_ARRIVE_PORT_EMPTY': self._on_tug_arrive_port_empty,
            'TUG_ARRIVE_DOCK_EMPTY': self._on_tug_arrive_dock_empty,
        }[ev.kind](ev)

    # ── event handlers ────────────────────────────────────────────────────────
    def _on_ship_arrive(self, ev):
        if self.clock < self.sim_time:
            self.schedule(exponential(ARRIVAL_MEAN), 'SHIP_ARRIVE')
        tanker = self._new_tanker()
        self.port_queue.append(tanker)
        self._dispatch()

    def _on_loading_done(self, ev):
        tanker, dock_id = ev.payload
        tanker.loading_end_time = self.clock
        self.leave_queue.append((tanker, dock_id))
        self._dispatch()

    def _on_tug_arrive_dock(self, ev):
        tanker, dock_id = ev.payload
        self.tug_location = 'dock'
        tanker.loading_start_time = self.clock
        self.schedule(tanker.loading_duration(), 'LOADING_DONE', (tanker, dock_id))
        self.tug_busy = False
        self._dispatch()

    def _on_tug_arrive_port(self, ev):
        tanker, _ = ev.payload
        self.tug_location = 'port'
        tanker.departure_time = self.clock
        self.stats.record_departure(tanker)
        self.tug_busy = False
        self._dispatch()

    def _on_tug_arrive_port_empty(self, ev):
        self.tug_location = 'port'
        if self._pending and self._pending[0] == 'tow_to_dock':
            _, tanker, dock_id = self._pending
            self._pending = None
            self.schedule(exponential(TOW_TO_DOCK_MEAN), 'TUG_ARRIVE_DOCK', (tanker, dock_id))
        else:
            self._pending = None
            self.tug_busy = False
            self._dispatch()

    def _on_tug_arrive_dock_empty(self, ev):
        self.tug_location = 'dock'
        if self._pending and self._pending[0] == 'tow_to_port':
            _, tanker, dock_id = self._pending
            self._pending = None
            self.docks[dock_id] = None  # dock freed when tow starts
            self.schedule(exponential(TOW_TO_PORT_MEAN), 'TUG_ARRIVE_PORT', (tanker, dock_id))
        else:
            self._pending = None
            self.tug_busy = False
            self._dispatch()

    # ── tugboat decision logic ────────────────────────────────────────────────
    def _dispatch(self):
        """Decide the tug's next action whenever it may be free."""
        if self.tug_busy:
            return

        # Priority 1: take the first ship that finished loading
        if self.leave_queue:
            tanker, dock_id = self.leave_queue.popleft()
            self.tug_busy = True
            if self.tug_location == 'dock':
                self.docks[dock_id] = None  # dock freed as tow begins
                self.schedule(exponential(TOW_TO_PORT_MEAN),
                              'TUG_ARRIVE_PORT', (tanker, dock_id))
            else:  # tug is at port -> travel empty to dock first
                self._pending = ('tow_to_port', tanker, dock_id)
                self.schedule(exponential(EMPTY_TRAVEL_MEAN), 'TUG_ARRIVE_DOCK_EMPTY')
            return

        # Priority 2: bring a waiting ship to a free dock
        free = self._free_docks()
        if free and self.port_queue:
            dock_id = free[0]
            tanker = self.port_queue.popleft()
            self.docks[dock_id] = tanker  # reserve dock
            self.tug_busy = True
            if self.tug_location == 'port':
                self.schedule(exponential(TOW_TO_DOCK_MEAN),
                              'TUG_ARRIVE_DOCK', (tanker, dock_id))
            else:  # tug is at dock -> travel empty to port first
                self._pending = ('tow_to_dock', tanker, dock_id)
                self.schedule(exponential(EMPTY_TRAVEL_MEAN), 'TUG_ARRIVE_PORT_EMPTY')
            return

        # Nothing to do — tug stays idle at current location


# ── multi-run runner ──────────────────────────────────────────────────────────
def run_once(sim_time: float, seed: int) -> HarborStats:
    random.seed(seed)
    sim = HarborSimulation(sim_time=sim_time)
    sim.setup()
    sim.run(sim_time)
    return sim.stats


def confidence_interval_95(values: list):
    n = len(values)
    if n < 2:
        return 0.0, 0.0
    mean = sum(values) / n
    std = math.sqrt(sum((x - mean) ** 2 for x in values) / (n - 1))
    # t_{0.975, n-1} approximation (use 1.96 for large n, 2.262 for n=10)
    t_values = {1: 12.71, 2: 4.30, 3: 3.18, 4: 2.78, 5: 2.57,
                6: 2.45, 7: 2.36, 8: 2.31, 9: 2.26}
    t = t_values.get(n - 1, 1.96)
    margin = t * std / math.sqrt(n)
    return mean, margin


def save_csv(rows: list, path: str):
    os.makedirs(os.path.dirname(path) or '.', exist_ok=True)
    with open(path, 'w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)


def make_plots(rows: list, output_dir: str):
    try:
        import matplotlib.pyplot as plt
    except ImportError:
        print("matplotlib not installed — skipping plots")
        return

    os.makedirs(output_dir, exist_ok=True)
    runs = [r['run'] for r in rows]
    avg_waits = [r['avg_wait_before_dock_h'] for r in rows]
    grand_mean = sum(avg_waits) / len(avg_waits)

    fig, axes = plt.subplots(1, 2, figsize=(12, 5))
    fig.suptitle('Puerto Sobrecargado — Simulation Results', fontsize=13)

    axes[0].bar(runs, avg_waits, color='steelblue', edgecolor='white')
    axes[0].axhline(grand_mean, color='crimson', linestyle='--',
                    label=f'Mean = {grand_mean:.3f} h')
    axes[0].set_xlabel('Run')
    axes[0].set_ylabel('Avg wait before dock (h)')
    axes[0].set_title('Average Wait Time per Run')
    axes[0].legend()

    axes[1].hist(avg_waits, bins=max(5, len(rows) // 2), color='steelblue',
                 edgecolor='white')
    axes[1].axvline(grand_mean, color='crimson', linestyle='--',
                    label=f'Mean = {grand_mean:.3f} h')
    axes[1].set_xlabel('Avg wait before dock (h)')
    axes[1].set_ylabel('Frequency')
    axes[1].set_title('Distribution of Wait Times Across Runs')
    axes[1].legend()

    plt.tight_layout()
    out = os.path.join(output_dir, 'wait_times.png')
    plt.savefig(out, dpi=150)
    plt.close()
    print(f"Plot saved -> {out}")


# ── CLI ───────────────────────────────────────────────────────────────────────
def main():
    parser = argparse.ArgumentParser(
        description='Puerto Sobrecargado — DES of a supertanker port')
    parser.add_argument('--sim-time', type=float, default=5000.0,
                        help='Simulation horizon in hours (default: 5000)')
    parser.add_argument('--runs', type=int, default=10,
                        help='Number of independent replications (default: 10)')
    parser.add_argument('--seed', type=int, default=42,
                        help='Base random seed (default: 42)')
    parser.add_argument('--output', type=str, default='results/run_001.csv',
                        help='CSV output path')
    args = parser.parse_args()

    print(f"\nPuerto Sobrecargado DES")
    print(f"  Docks: {NUM_DOCKS}  |  Tugboat: 1")
    print(f"  Simulation time: {args.sim_time:.0f} h  |  Runs: {args.runs}")
    print(f"  Base seed: {args.seed}\n")

    rows = []
    avg_waits = []

    for i in range(args.runs):
        seed = args.seed + i
        stats = run_once(args.sim_time, seed)
        s = stats.summary()
        avg_waits.append(s['avg_wait_before_dock_h'])
        rows.append({
            'run': i + 1,
            'seed': seed,
            'total_ships': s['total_ships_arrived'],
            'served_ships': s['ships_fully_served'],
            'avg_wait_before_dock_h': round(s['avg_wait_before_dock_h'], 4),
            'std_wait_before_dock_h': round(s['std_wait_before_dock_h'], 4),
            'max_wait_before_dock_h': round(s['max_wait_before_dock_h'], 4),
            'avg_wait_after_loading_h': round(s['avg_wait_after_loading_h'], 4),
            'avg_total_sojourn_h': round(s['avg_total_sojourn_h'], 4),
        })
        print(f"  Run {i+1:3d} | ships={s['ships_fully_served']:4d} "
              f"| avg_wait={s['avg_wait_before_dock_h']:7.3f} h "
              f"| max_wait={s['max_wait_before_dock_h']:7.3f} h")

    mean, margin = confidence_interval_95(avg_waits)
    sep = '-' * 55
    print(f"\n{sep}")
    print(f"  Grand mean wait (before dock) : {mean:.4f} h  "
          f"({mean*60:.2f} min)")
    print(f"  95% CI                        : +/- {margin:.4f} h  "
          f"({margin*60:.2f} min)")
    print(f"{sep}\n")

    save_csv(rows, args.output)
    print(f"Results saved -> {args.output}")

    make_plots(rows, 'results/plots')


if __name__ == '__main__':
    main()
