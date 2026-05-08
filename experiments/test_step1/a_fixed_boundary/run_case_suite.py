from __future__ import annotations

if __package__ is None or __package__ == "":
    import sys
    from pathlib import Path as _BootstrapPath

    sys.path.insert(0, str(_BootstrapPath(__file__).resolve().parents[3]))

from dataclasses import dataclass
from pathlib import Path

from experiments.test_step1.a_fixed_boundary.run_case_visualizer import run_case

DEFAULT_CASE_DIRECTORY = Path(__file__).with_name("cases")


@dataclass(frozen=True, slots=True)
class FixedBoundaryCaseSummary:
    case_id: str
    crossing_count: int
    converged: bool
    final_residual: float
    path_point_count: int


def run_case_suite(case_directory: Path = DEFAULT_CASE_DIRECTORY) -> tuple[FixedBoundaryCaseSummary, ...]:
    summaries: list[FixedBoundaryCaseSummary] = []
    for case_path in sorted(case_directory.glob("*.json")):
        result = run_case(case_path)
        last_diagnostic = result.diagnostics[-1] if result.diagnostics else None
        summaries.append(
            FixedBoundaryCaseSummary(
                case_id=result.case.case_id,
                crossing_count=result.final_ray_path.M,
                converged=False if last_diagnostic is None else last_diagnostic.converged,
                final_residual=float("nan") if last_diagnostic is None else last_diagnostic.residual,
                path_point_count=result.final_ray_path.N,
            )
        )
    return tuple(summaries)


def main() -> int:
    for summary in run_case_suite():
        print(
            f"{summary.case_id}: crossings={summary.crossing_count}, "
            f"converged={summary.converged}, residual={summary.final_residual:.6f}, points={summary.path_point_count}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
