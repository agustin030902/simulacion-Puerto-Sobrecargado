"""
backend/harbor_api.py
=====================
Capa de API que envuelve el motor DES de src/ añadiendo:
  · Grabación de snapshots (estado completo tras cada evento)
  · Bitácora de eventos legible en español
  · Funciones de alto nivel para el frontend Streamlit

No se modifica ningún archivo de src/.
"""
import math
import random
import sys
import os

# Garantizar que el root del proyecto esté en el path
_ROOT = os.path.dirname(os.path.dirname(__file__))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from src.main import (
    HarborSimulation,
    run_once,
    confidence_interval_95,
    NUM_DOCKS,
    ARRIVAL_MEAN,
    TOW_TO_DOCK_MEAN,
    TOW_TO_PORT_MEAN,
    EMPTY_TRAVEL_MEAN,
)
from src.entities import _SIZES, _PROBS, _LOADING_PARAMS
from src.random_vars import exponential
from src.stats import HarborStats

# ── Etiquetas y colores para la UI ────────────────────────────────────────────
SHIP_LABELS = {"small": "Pequeño", "medium": "Mediano", "large": "Grande"}
SHIP_COLORS = {"small": "#4fc3f7", "medium": "#81c784", "large": "#ef5350"}
SHIP_EMOJI  = {"small": "🔵", "medium": "🟢", "large": "🔴"}


# ══════════════════════════════════════════════════════════════════════════════
#  HarborSimWithLog — subclase de HarborSimulation que añade snapshots y log
# ══════════════════════════════════════════════════════════════════════════════
class HarborSimWithLog(HarborSimulation):
    """
    Extiende HarborSimulation de src/main.py sin modificarla.
    Añade:
      · self.snapshots : lista de estados del sistema (para animación)
      · self.event_log : bitácora legible (para tabla de eventos)
    """

    def __init__(self, sim_time: float = 5000.0, max_snaps: int = 600):
        super().__init__(sim_time=sim_time)
        self.snapshots: list  = []
        self.event_log: list  = []
        self.max_snaps        = max_snaps
        self._last_created    = None   # tanquero recién creado (ver _new_tanker)
        self._tug_busy_accum  = 0.0   # tiempo acumulado remolcador ocupado
        self._prev_clock      = 0.0
        # ── estadísticas por muelle ──────────────────────────────────────────
        # wait_per_dock[i] = lista de tiempos de espera de cada barco que
        # usó el muelle i (desde llegada hasta inicio de carga)
        self.wait_per_dock    = {i: [] for i in range(NUM_DOCKS)}
        self.ships_per_dock   = {i: 0  for i in range(NUM_DOCKS)}

    # ── interceptar creación de tanqueros ────────────────────────────────────
    def _new_tanker(self):
        t = super()._new_tanker()
        self._last_created = t
        return t

    # ── helpers de grabación ─────────────────────────────────────────────────
    def _snap(self, desc: str = "") -> None:
        """Guarda el estado completo del sistema en este instante."""
        if len(self.snapshots) >= self.max_snaps:
            return
        wbd = self.stats.wait_before_dock
        self.snapshots.append({
            "time":          self.clock,
            "event":         desc,
            "docks": [
                {"id": t.id, "size": t.size, "loading_start": t.loading_start_time,
                 "arrived": t.arrival_time}
                if t else None
                for t in self.docks
            ],
            "port_queue":    [{"id": t.id, "size": t.size} for t in self.port_queue],
            "leave_queue":   [{"id": t.id, "size": t.size} for t, _ in self.leave_queue],
            "tug_busy":      self.tug_busy,
            "tug_loc":       self.tug_location,
            "total_arrived": self.stats.total_ships,
            "total_served":  self.stats.served_ships,
            "avg_wait_h":    sum(wbd) / len(wbd) if wbd else 0.0,
        })

    def _log(self, desc: str) -> None:
        if len(self.event_log) < 3000:
            self.event_log.append({"Tiempo (h)": f"{self.clock:.4f}", "Evento": desc})

    # ── override de cada manejador para añadir log + snap ────────────────────
    def _on_ship_arrive(self, ev):
        self._last_created = None
        super()._on_ship_arrive(ev)
        t = self._last_created
        if t:
            lbl = SHIP_LABELS.get(t.size, t.size)
            desc = (f"{SHIP_EMOJI.get(t.size,'')} Barco #{t.id} ({lbl}) llega al puerto  "
                    f"| Cola entrada: {len(self.port_queue)}")
        else:
            desc = f"Barco llega al puerto | Cola entrada: {len(self.port_queue)}"
        self._log(desc)
        self._snap(desc)

    def _on_loading_done(self, ev):
        tanker, dock_id = ev.payload
        super()._on_loading_done(ev)
        lbl = SHIP_LABELS.get(tanker.size, tanker.size)
        desc = (f"✅ Barco #{tanker.id} ({lbl}) termina carga "
                f"en Muelle {dock_id + 1}  | Cola salida: {len(self.leave_queue)}")
        self._log(desc)
        self._snap(desc)

    def _on_tug_arrive_dock(self, ev):
        tanker, dock_id = ev.payload
        super()._on_tug_arrive_dock(ev)
        # Después de super(), loading_start_time ya fue asignado
        w = tanker.wait_before_dock   # = loading_start_time - arrival_time
        if w is not None:
            self.wait_per_dock[dock_id].append(w)
            self.ships_per_dock[dock_id] += 1
        lbl = SHIP_LABELS.get(tanker.size, tanker.size)
        w_str = f"{w:.3f}h" if w is not None else "—"
        desc = (f"⚓ Remolcador llega a Muelle {dock_id + 1} con Barco #{tanker.id} ({lbl})"
                f" — inicia carga | espera: {w_str}")
        self._log(desc)
        self._snap(desc)

    def _on_tug_arrive_port(self, ev):
        tanker, _ = ev.payload
        # capturar espera ANTES de que super() la registre (por si acaso)
        w = tanker.wait_before_dock
        super()._on_tug_arrive_port(ev)
        lbl = SHIP_LABELS.get(tanker.size, tanker.size)
        w_str = f"{w:.3f}h ({w*60:.1f}min)" if w is not None else "—"
        desc = (f"🏁 Barco #{tanker.id} ({lbl}) sale del sistema  "
                f"| Espera antes muelle: {w_str}")
        self._log(desc)
        self._snap(desc)

    def _on_tug_arrive_port_empty(self, ev):
        super()._on_tug_arrive_port_empty(ev)
        desc = "🔄 Remolcador regresa al puerto (sin barco)"
        self._log(desc)
        self._snap(desc)

    def _on_tug_arrive_dock_empty(self, ev):
        super()._on_tug_arrive_dock_empty(ev)
        desc = "🔄 Remolcador llega a los muelles (sin barco)"
        self._log(desc)
        self._snap(desc)


# ══════════════════════════════════════════════════════════════════════════════
#  Funciones de alto nivel para la UI
# ══════════════════════════════════════════════════════════════════════════════
def run_one_with_log(sim_time: float = 5000.0, seed: int = 42,
                     max_snaps: int = 600) -> dict:
    """
    Ejecuta una réplica completa con grabación de snapshots y log.

    Returns dict con:
      summary   : métricas estadísticas (de HarborStats.summary())
      snapshots : lista de estados del sistema (para la animación)
      event_log : lista de dicts {Tiempo (h), Evento} (para la tabla)
      sim_time  : horizonte simulado
      seed      : semilla usada
    """
    random.seed(seed)
    sim = HarborSimWithLog(sim_time=sim_time, max_snaps=max_snaps)
    sim.setup()
    sim.run(sim_time)

    raw = sim.stats.summary()
    # añadir percentil 90 y min
    wbd = sim.stats.wait_before_dock
    raw["p90_wait_before_dock_h"] = _percentile(wbd, 0.90) if wbd else 0.0
    raw["min_wait_before_dock_h"] = min(wbd) if wbd else 0.0
    raw["avg_wait_before_dock_min"] = raw["avg_wait_before_dock_h"] * 60
    raw["max_wait_before_dock_min"] = raw["max_wait_before_dock_h"] * 60
    raw["raw_wait_before_dock"]   = list(wbd)
    raw["raw_wait_after_loading"] = list(sim.stats.wait_after_loading)
    raw["raw_total_sojourn"]      = list(sim.stats.total_sojourn)
    raw["size_count"]             = _size_count(sim)
    # ── estadísticas por muelle ──────────────────────────────────────────────
    raw["per_dock"] = _per_dock_stats(sim)

    return {
        "summary":   raw,
        "snapshots": sim.snapshots,
        "event_log": sim.event_log,
        "sim_time":  sim_time,
        "seed":      seed,
    }


def run_many(n_runs: int = 10, sim_time: float = 5000.0,
             base_seed: int = 42) -> dict:
    """
    Ejecuta n_runs réplicas independientes (sin log, para velocidad).

    Returns dict con:
      runs        : lista de dicts por réplica
      grand_mean_h, grand_mean_min
      ci_margin_h, ci_margin_min, ci_lo_h, ci_hi_h
      std_h
    """
    rows = []
    for i in range(n_runs):
        seed = base_seed + i
        random.seed(seed)
        sim = HarborSimWithLog(sim_time=sim_time, max_snaps=0)
        sim.setup()
        sim.run(sim_time)
        s   = sim.stats.summary()
        wbd = sim.stats.wait_before_dock
        pd_stats = _per_dock_stats(sim)
        row = {
            "Réplica":            i + 1,
            "Semilla":            seed,
            "Llegados":           s["total_ships_arrived"],
            "Atendidos":          s["ships_fully_served"],
            "Espera media (h)":   round(s["avg_wait_before_dock_h"], 4),
            "Espera media (min)": round(s["avg_wait_before_dock_h"] * 60, 2),
            "Espera máx (h)":     round(s["max_wait_before_dock_h"], 4),
            "Espera P90 (h)":     round(_percentile(wbd, 0.90), 4),
            "Sojourn medio (h)":  round(s["avg_total_sojourn_h"], 4),
        }
        for di in range(NUM_DOCKS):
            row[f"Muelle {di+1} — media (h)"] = round(pd_stats[di]["avg_h"], 4)
            row[f"Muelle {di+1} — barcos"]    = pd_stats[di]["ships"]
        rows.append(row)

    waits = [r["Espera media (h)"] for r in rows]
    grand_mean, margin = confidence_interval_95(waits)
    n = len(waits)
    std = (math.sqrt(sum((x - grand_mean) ** 2 for x in waits) / (n - 1))
           if n > 1 else 0.0)

    return {
        "runs":           rows,
        "grand_mean_h":   grand_mean,
        "grand_mean_min": grand_mean * 60,
        "ci_margin_h":    margin,
        "ci_margin_min":  margin * 60,
        "ci_lo_h":        grand_mean - margin,
        "ci_hi_h":        grand_mean + margin,
        "std_h":          std,
        "n_runs":         n_runs,
    }


# ── utilidades internas ───────────────────────────────────────────────────────
def _percentile(lst: list, p: float) -> float:
    if not lst:
        return 0.0
    s  = sorted(lst)
    k  = (len(s) - 1) * p
    lo = int(k)
    hi = min(lo + 1, len(s) - 1)
    return s[lo] + (k - lo) * (s[hi] - s[lo])


def _per_dock_stats(sim: HarborSimWithLog) -> dict:
    """
    Devuelve estadísticas de espera desglosadas por muelle.
    Retorna dict[dock_id] → {avg_h, avg_min, max_h, min_h, std_h, ships, raw}
    """
    result = {}
    for i in range(NUM_DOCKS):
        waits = sim.wait_per_dock.get(i, [])
        avg   = sum(waits) / len(waits) if waits else 0.0
        result[i] = {
            "dock":    i + 1,
            "label":   f"Muelle {i + 1}",
            "ships":   sim.ships_per_dock.get(i, 0),
            "avg_h":   avg,
            "avg_min": avg * 60,
            "max_h":   max(waits) if waits else 0.0,
            "min_h":   min(waits) if waits else 0.0,
            "std_h":   (math.sqrt(sum((x - avg) ** 2 for x in waits) / (len(waits) - 1))
                        if len(waits) > 1 else 0.0),
            "p90_h":   _percentile(waits, 0.90),
            "raw":     list(waits),
        }
    return result


def _size_count(sim: HarborSimWithLog) -> dict:
    counts = {"small": 0, "medium": 0, "large": 0}
    for entry in sim.event_log:
        ev = entry.get("Evento", "")
        for size in counts:
            if SHIP_LABELS[size] in ev and "llega" in ev:
                counts[size] += 1
    # fallback: usar stats generales si no se pudo discriminar
    if sum(counts.values()) == 0:
        counts["small"]  = round(sim.stats.served_ships * 0.25)
        counts["medium"] = round(sim.stats.served_ships * 0.25)
        counts["large"]  = sim.stats.served_ships - counts["small"] - counts["medium"]
    return counts
