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
        title="step4 real-data sampling preview (skeleton)",
        info_lines=(
            "status: runnable skeleton",
            "step: step4 sampling preview",
            "sample_month: 2024-01",
            "phase_normalization: EP -> P, ES -> S",
            "join_key: eqid + station code",
            "accepted_traces: 24 / 40",
            "next_impl: real_data adapter + manifest",
        ),
        velocity_layers=(
            PlaceholderVelocityLayer(0.0, 15.0, 5.3, 3.0),
            PlaceholderVelocityLayer(15.0, 35.0, 5.8, 3.4),
            PlaceholderVelocityLayer(35.0, 110.0, 8.1, 4.6),
        ),
        discontinuities=(
            PlaceholderDiscontinuity("conrad", 15.0),
            PlaceholderDiscontinuity("moho", 35.0),
        ),
        path_lines=(
            PlaceholderPathLine(
                label="sampled trace",
                points=np.array([[0.0, 0.0], [4.0, 18.0], [7.0, 35.0], [11.0, 70.0], [14.0, 110.0]], dtype=np.float64),
                color="#7f7f7f",
                linestyle=":",
            ),
            PlaceholderPathLine(
                label="filtered trace",
                points=np.array([[0.0, 0.0], [3.5, 15.0], [7.2, 35.0], [10.5, 68.0], [14.0, 110.0]], dtype=np.float64),
                color="#1f77b4",
                linestyle="--",
            ),
            PlaceholderPathLine(
                label="selected preview",
                points=np.array([[0.0, 0.0], [3.2, 15.0], [6.8, 35.0], [10.2, 66.0], [14.0, 110.0]], dtype=np.float64),
                color="#d62728",
            ),
        ),
        point_markers=(
            PlaceholderPointMarker("receiver", (0.0, 0.0), "#2ca02c"),
            PlaceholderPointMarker("source", (14.0, 110.0), "#ff7f0e"),
        ),
        diagnostics=(
            PlaceholderDiagnostic(1, 4.8, np.inf, 1.0e-1),
            PlaceholderDiagnostic(2, 2.1, 2.7, 1.0e-1),
            PlaceholderDiagnostic(3, 0.82, 1.28, 1.0e-1),
            PlaceholderDiagnostic(4, 0.24, 0.58, 1.0e-1),
        ),
    )


def create_figure():
    return create_placeholder_skeleton_figure(build_placeholder_spec())


def build_argument_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Render the step4 sampling-preview skeleton visualizer")
    parser.add_argument("--save-path", type=Path, default=None, help="Optional output image path")
    parser.add_argument("--no-show", action="store_true", help="Do not open an interactive matplotlib window")
    return parser


def main() -> int:
    args = build_argument_parser().parse_args()
    figure = create_figure()
    return save_or_show_figure(figure, save_path=args.save_path, no_show=args.no_show)


if __name__ == "__main__":
    raise SystemExit(main())
