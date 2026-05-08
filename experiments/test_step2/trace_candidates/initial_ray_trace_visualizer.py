from __future__ import annotations

if __package__ is None or __package__ == "":
    import sys
    from pathlib import Path as _BootstrapPath

    sys.path.insert(0, str(_BootstrapPath(__file__).resolve().parents[3]))

import argparse
from pathlib import Path

import numpy as np

from experiments.shared.viewer import (
    PlaceholderDiagnostic,
    PlaceholderDiscontinuity,
    PlaceholderPathLine,
    PlaceholderPointMarker,
    PlaceholderSkeletonSpec,
    PlaceholderVelocityLayer,
    create_placeholder_skeleton_figure,
    save_or_show_figure,
)


def build_placeholder_spec() -> PlaceholderSkeletonSpec:
    return PlaceholderSkeletonSpec(
        title="step2-b trace candidate comparison (skeleton)",
        info_lines=(
            "status: runnable skeleton",
            "step: step2-b trace candidates",
            "candidate_count: 3",
            "selected_candidate: headwave branch",
            "selection_reason: lowest final RMS",
            "next_impl: InitialRayFamilyBuilder",
            "next_impl: InitialRayCandidateSelectionService",
        ),
        velocity_layers=(
            PlaceholderVelocityLayer(0.0, 15.0, 5.3, 3.0),
            PlaceholderVelocityLayer(15.0, 35.0, 5.8, 3.4),
            PlaceholderVelocityLayer(35.0, 90.0, 7.9, 4.5),
        ),
        discontinuities=(
            PlaceholderDiscontinuity("conrad", 15.0),
            PlaceholderDiscontinuity("moho", 35.0),
        ),
        path_lines=(
            PlaceholderPathLine(
                label="candidate A",
                points=np.array([[0.0, 0.0], [4.0, 30.0], [8.0, 70.0], [12.0, 100.0]], dtype=np.float64),
                color="#7f7f7f",
                linestyle=":",
            ),
            PlaceholderPathLine(
                label="candidate B",
                points=np.array([[0.0, 0.0], [0.0, 35.0], [12.0, 35.0], [12.0, 100.0]], dtype=np.float64),
                color="#1f77b4",
                linestyle="--",
            ),
            PlaceholderPathLine(
                label="selected final",
                points=np.array([[0.0, 0.0], [2.5, 18.0], [6.0, 35.0], [10.0, 58.0], [12.0, 100.0]], dtype=np.float64),
                color="#d62728",
            ),
        ),
        point_markers=(
            PlaceholderPointMarker("receiver", (0.0, 0.0), "#2ca02c"),
            PlaceholderPointMarker("source", (12.0, 100.0), "#ff7f0e"),
        ),
        diagnostics=(
            PlaceholderDiagnostic(1, 6.8, np.inf, 5.0e-2),
            PlaceholderDiagnostic(2, 2.6, 4.2, 5.0e-2),
            PlaceholderDiagnostic(3, 0.9, 1.7, 5.0e-2),
            PlaceholderDiagnostic(4, 0.28, 0.62, 5.0e-2),
        ),
    )


def create_figure():
    return create_placeholder_skeleton_figure(build_placeholder_spec())


def build_argument_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Render the step2-b trace-candidate skeleton visualizer")
    parser.add_argument("--save-path", type=Path, default=None, help="Optional output image path")
    parser.add_argument("--no-show", action="store_true", help="Do not open an interactive matplotlib window")
    return parser


def main() -> int:
    args = build_argument_parser().parse_args()
    figure = create_figure()
    return save_or_show_figure(figure, save_path=args.save_path, no_show=args.no_show)


if __name__ == "__main__":
    raise SystemExit(main())
