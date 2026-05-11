from __future__ import annotations

if __package__ is None or __package__ == "":
    import sys
    from pathlib import Path as _BootstrapPath

    sys.path.insert(0, str(_BootstrapPath(__file__).resolve().parents[3]))

import argparse
from pathlib import Path

from experiments.shared.initial_ray_family_case import load_initial_ray_family_case
from experiments.shared.viewer import (
    PlaceholderDiscontinuity,
    PlaceholderPathLine,
    PlaceholderPointMarker,
    PlaceholderSkeletonSpec,
    PlaceholderVelocityLayer,
    create_placeholder_skeleton_figure,
    save_or_show_figure,
)
from seismic_tomography.domain.ray_tracing import InitialRayTemplateFactory

DEFAULT_CASE_PATH = Path(__file__).resolve().parent / "cases" / "two_boundary_template_family.json"


def _line_style_for(template_name: str, template_kind: str) -> tuple[str, str]:
    normalized_name = template_name.lower()
    if template_kind == "direct":
        return "#7f7f7f", ":"
    if "conrad" in normalized_name:
        return "#1f77b4", "--"
    if "moho" in normalized_name:
        return "#d62728", "-"
    if template_kind == "layer_dive":
        return "#2ca02c", "-."
    return "#9467bd", "-"


def build_visualizer_spec(case_path: Path = DEFAULT_CASE_PATH) -> PlaceholderSkeletonSpec:
    case = load_initial_ray_family_case(case_path)
    earth_model = case.build_earth_model()
    templates = InitialRayTemplateFactory(earth_model).create_templates(
        source_point=case.source,
        receiver_point=case.receiver,
        rules=case.build_generation_rules(),
    )

    path_lines = []
    for template in templates:
        color, linestyle = _line_style_for(template.name, template.template_kind)
        path_lines.append(
            PlaceholderPathLine(
                label=template.name,
                points=template.anchor_points[:, [0, 2]],
                color=color,
                linestyle=linestyle,
            )
        )

    return PlaceholderSkeletonSpec(
        title=f"step2-a initial ray family preview: {case.case_id}",
        info_lines=(
            "status: step2-a initial ray family preview",
            f"case_id: {case.case_id}",
            f"phase: {case.phase}",
            f"template_count: {len(templates)}",
            "default_family: P direct + deeper-layer candidates",
            "default_model: Conrad 15 km / Moho 35 km",
            "implemented: InitialRayGenerationRule",
            "implemented: InitialRayTemplateFactory",
            "next_impl: InitialRayFamilyBuilder",
        ),
        velocity_layers=(
            tuple(
                PlaceholderVelocityLayer(
                    layer.depth_top,
                    layer.depth_bottom,
                    layer.vp,
                    layer.vs,
                )
                for layer in case.velocity_layers
            )
        ),
        discontinuities=(
            tuple(
                PlaceholderDiscontinuity(discontinuity.name, discontinuity.depth)
                for discontinuity in case.discontinuities
            )
        ),
        path_lines=tuple(path_lines),
        point_markers=(
            PlaceholderPointMarker("receiver", (float(case.receiver[0]), float(case.receiver[2])), "#2ca02c"),
            PlaceholderPointMarker("source", (float(case.source[0]), float(case.source[2])), "#ff7f0e"),
        ),
        diagnostics=(),
        primary_metric_title="step2-b candidate metrics",
        secondary_metric_title="step2-b residual history",
        primary_metric_label="reserved",
        secondary_metric_label="reserved",
        tolerance_label="reserved",
    )


def create_figure(case_path: Path = DEFAULT_CASE_PATH):
    return create_placeholder_skeleton_figure(build_visualizer_spec(case_path))


def build_argument_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Render the step2-a initial-ray family visualizer")
    parser.add_argument("--case-path", type=Path, default=DEFAULT_CASE_PATH, help="Input JSON case path")
    parser.add_argument("--save-path", type=Path, default=None, help="Optional output image path")
    parser.add_argument("--no-show", action="store_true", help="Do not open an interactive matplotlib window")
    return parser


def main() -> int:
    args = build_argument_parser().parse_args()
    figure = create_figure(case_path=args.case_path)
    return save_or_show_figure(figure, save_path=args.save_path, no_show=args.no_show)


if __name__ == "__main__":
    raise SystemExit(main())
