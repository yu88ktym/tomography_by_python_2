from __future__ import annotations

if __package__ is None or __package__ == "":
    import sys
    from pathlib import Path as _BootstrapPath

    sys.path.insert(0, str(_BootstrapPath(__file__).resolve().parents[3]))

from dataclasses import dataclass
from pathlib import Path

from experiments.test_step1.b_snell.run_case_visualizer import run_case
from seismic_tomography.settings import THEORETICAL_TRAVEL_TIME_DELTA_CONVERGENCE

DEFAULT_CASE_DIRECTORY = Path(__file__).with_name("cases")


@dataclass(frozen=True, slots=True)
class SnellCaseSummary:
    case_id: str
    crossing_count: int
    converged: bool
    fixed_residual: float
    final_residual: float
    crossing_shift: float
    convergence_mode: str


def run_case_suite(case_directory: Path = DEFAULT_CASE_DIRECTORY) -> tuple[SnellCaseSummary, ...]:
    summaries: list[SnellCaseSummary] = []
    for case_path in sorted(case_directory.glob("*.json")):
        result = run_case(case_path)
        last_diagnostic = result.diagnostics[-1] if result.diagnostics else None
        crossing_shift = 0.0
        fixed_cross_index = result.fixed_boundary_ray_path.discontinuity_cross_index
        final_cross_index = result.final_ray_path.discontinuity_cross_index
        if fixed_cross_index is not None and final_cross_index is not None:
            fixed_point = result.fixed_boundary_ray_path.ray_path[fixed_cross_index[0]]
            final_point = result.final_ray_path.ray_path[final_cross_index[0]]
            crossing_shift = float(((final_point - fixed_point) ** 2).sum() ** 0.5)
        summaries.append(
            SnellCaseSummary(
                case_id=result.case.case_id,
                crossing_count=result.final_ray_path.M,
                converged=False if last_diagnostic is None else last_diagnostic.converged,
                fixed_residual=result.fixed_boundary_residual,
                final_residual=result.final_objective_residual,
                crossing_shift=crossing_shift,
                convergence_mode=result.case.solver.ray_tracing_convergence_mode,
            )
        )
    return tuple(summaries)


def main() -> int:
    for summary in run_case_suite():
        final_residual_display = (
            "unknown (theoretical mode)"
            if summary.convergence_mode == THEORETICAL_TRAVEL_TIME_DELTA_CONVERGENCE
            else f"{summary.final_residual:.6f}"
        )
        print(
            f"{summary.case_id}: crossings={summary.crossing_count}, "
            f"converged={summary.converged}, fixed_objective_residual={summary.fixed_residual:.6f}, "
            f"final_residual={final_residual_display}, objective_residual={summary.final_residual:.6f}, "
            f"crossing_shift={summary.crossing_shift:.6f}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
