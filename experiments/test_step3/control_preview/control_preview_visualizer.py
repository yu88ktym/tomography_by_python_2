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
        title="step3 control preview visualizer (skeleton)",
        info_lines=(
            "status: runnable skeleton",
            "step: step3 control preview",
            "control_source: excel placeholder",
            "enabled_rules: required_surface, phase_gate, max_depth",
            "accepted_templates: 2 / 5",
            "next_impl: control workbook adapter",
            "next_impl: rule summary presenter",
        ),
        velocity_layers=(
            PlaceholderVelocityLayer(0.0, 20.0, 5.5, 3.1),
            PlaceholderVelocityLayer(20.0, 40.0, 6.0, 3.5),
            PlaceholderVelocityLayer(40.0, 100.0, 8.0, 4.6),
        ),
        discontinuities=(
            PlaceholderDiscontinuity("control boundary", 20.0),
            PlaceholderDiscontinuity("target surface", 40.0),
        ),
        path_lines=(
            PlaceholderPathLine(
                label="generated candidate",
                points=np.array([[0.0, 0.0], [4.0, 22.0], [8.0, 55.0], [12.0, 95.0]], dtype=np.float64),
                color="#7f7f7f",
                linestyle=":",
            ),
            PlaceholderPathLine(
                label="rule-pruned candidate",
                points=np.array([[0.0, 0.0], [3.0, 18.0], [6.0, 40.0], [12.0, 95.0]], dtype=np.float64),
                color="#1f77b4",
                linestyle="--",
            ),
            PlaceholderPathLine(
                label="control-approved path",
                points=np.array([[0.0, 0.0], [2.2, 16.0], [5.5, 40.0], [10.5, 72.0], [12.0, 95.0]], dtype=np.float64),
                color="#d62728",
            ),
        ),
        point_markers=(
            PlaceholderPointMarker("receiver", (0.0, 0.0), "#2ca02c"),
            PlaceholderPointMarker("source", (12.0, 95.0), "#ff7f0e"),
        ),
        diagnostics=(
            PlaceholderDiagnostic(1, 5.4, np.inf, 8.0e-2),
            PlaceholderDiagnostic(2, 2.4, 3.0, 8.0e-2),
            PlaceholderDiagnostic(3, 1.0, 1.4, 8.0e-2),
            PlaceholderDiagnostic(4, 0.32, 0.68, 8.0e-2),
        ),
    )


def create_figure():
    return create_placeholder_skeleton_figure(build_placeholder_spec())


def build_argument_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Render the step3 control-preview skeleton visualizer")
    parser.add_argument("--save-path", type=Path, default=None, help="Optional output image path")
    parser.add_argument("--no-show", action="store_true", help="Do not open an interactive matplotlib window")
    return parser


def main() -> int:
    args = build_argument_parser().parse_args()
    figure = create_figure()
    return save_or_show_figure(figure, save_path=args.save_path, no_show=args.no_show)


if __name__ == "__main__":
    raise SystemExit(main())
