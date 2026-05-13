from dataclasses import dataclass, field
from typing import Optional

from src.random_vars import normal, discrete_choice

# Tanker size probabilities and loading parameters (times in hours)
_SIZES = ['small', 'medium', 'large']
_PROBS = [0.25, 0.25, 0.50]
_LOADING_PARAMS = {
    'small':  {'mu': 9,  'sigma2': 1},
    'medium': {'mu': 12, 'sigma2': 2},
    'large':  {'mu': 18, 'sigma2': 3},
}


@dataclass
class Tanker:
    id: int
    size: str
    arrival_time: float
    loading_start_time: Optional[float] = None
    loading_end_time: Optional[float] = None
    departure_time: Optional[float] = None

    def loading_duration(self) -> float:
        p = _LOADING_PARAMS[self.size]
        return max(normal(p['mu'], p['sigma2']), 0.1)

    @property
    def wait_before_dock(self) -> Optional[float]:
        """Time from arrival to start of loading (queue + tow-in time)."""
        if self.loading_start_time is not None:
            return self.loading_start_time - self.arrival_time
        return None

    @property
    def wait_after_loading(self) -> Optional[float]:
        """Time from loading completion to departure (queue + tow-out time)."""
        if self.loading_end_time is not None and self.departure_time is not None:
            return self.departure_time - self.loading_end_time
        return None

    @property
    def total_sojourn(self) -> Optional[float]:
        if self.departure_time is not None:
            return self.departure_time - self.arrival_time
        return None


def random_tanker_size() -> str:
    return discrete_choice(_SIZES, _PROBS)
