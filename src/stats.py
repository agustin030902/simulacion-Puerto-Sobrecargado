import math
from dataclasses import dataclass, field
from typing import List


@dataclass
class HarborStats:
    total_ships: int = 0
    served_ships: int = 0
    wait_before_dock: List[float] = field(default_factory=list)   # arrival → loading_start
    wait_after_loading: List[float] = field(default_factory=list) # loading_end → departure
    total_sojourn: List[float] = field(default_factory=list)      # arrival → departure

    def record_departure(self, tanker):
        if tanker.wait_before_dock is not None:
            self.wait_before_dock.append(tanker.wait_before_dock)
        if tanker.wait_after_loading is not None:
            self.wait_after_loading.append(tanker.wait_after_loading)
        if tanker.total_sojourn is not None:
            self.total_sojourn.append(tanker.total_sojourn)
        self.served_ships += 1

    @staticmethod
    def _mean(lst):
        return sum(lst) / len(lst) if lst else 0.0

    @staticmethod
    def _std(lst):
        if len(lst) < 2:
            return 0.0
        m = sum(lst) / len(lst)
        return math.sqrt(sum((x - m) ** 2 for x in lst) / (len(lst) - 1))

    def summary(self) -> dict:
        avg_wait = self._mean(self.wait_before_dock)
        std_wait = self._std(self.wait_before_dock)
        return {
            'total_ships_arrived': self.total_ships,
            'ships_fully_served': self.served_ships,
            'avg_wait_before_dock_h': avg_wait,
            'std_wait_before_dock_h': std_wait,
            'max_wait_before_dock_h': max(self.wait_before_dock) if self.wait_before_dock else 0.0,
            'avg_wait_after_loading_h': self._mean(self.wait_after_loading),
            'avg_total_sojourn_h': self._mean(self.total_sojourn),
        }
