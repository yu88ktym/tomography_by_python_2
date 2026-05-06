from __future__ import annotations

from dataclasses import dataclass, field
from typing import Mapping

import numpy as np
from numpy.typing import NDArray

from seismic_tomography.domain.earth_model._shared import PhaseVelocityMapping, normalize_phase


@dataclass(slots=True)
class LayerVelocityAdjustments:
    """層ごとの波速補正率を管理する値オブジェクトです."""

    perturbations_by_layer: Mapping[int, PhaseVelocityMapping | float] = field(default_factory=dict)
    max_fraction: float = 0.10
    _normalized_perturbations: dict[int, dict[str, float]] = field(init=False, repr=False)

    def __post_init__(self) -> None:
        normalized: dict[int, dict[str, float]] = {}
        for layer_index, perturbation in self.perturbations_by_layer.items():
            if isinstance(perturbation, Mapping):
                phase_map = {phase.upper(): float(value) for phase, value in perturbation.items()}
            else:
                phase_map = {"P": float(perturbation), "S": float(perturbation)}
            for phase, value in phase_map.items():
                normalize_phase(phase)
                if abs(value) > self.max_fraction:
                    raise ValueError(
                        f"Layer perturbation for layer {layer_index} phase {phase} exceeds +/-{self.max_fraction:.0%}"
                    )
            normalized[int(layer_index)] = phase_map
        self._normalized_perturbations = normalized

    def factor_for(self, layer_index: int, phase: str) -> float:
        phase_key = normalize_phase(phase)
        perturbation = self._normalized_perturbations.get(int(layer_index), {}).get(phase_key, 0.0)
        return 1.0 + float(perturbation)

    def factors_for(
        self,
        layer_indices: NDArray[np.int64] | np.ndarray | list[int],
        phase: str,
    ) -> NDArray[np.float64]:
        phase_key = normalize_phase(phase)
        indices = np.asarray(layer_indices, dtype=np.int64)
        factors = np.ones(indices.shape, dtype=np.float64)
        for layer_index, phase_map in self._normalized_perturbations.items():
            factor = 1.0 + float(phase_map.get(phase_key, 0.0))
            if factor != 1.0:
                factors[indices == layer_index] = factor
        return factors
