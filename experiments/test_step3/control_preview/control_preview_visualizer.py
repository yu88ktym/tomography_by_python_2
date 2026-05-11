from __future__ import annotations

if __package__ is None or __package__ == "":
    import sys
    from pathlib import Path as _BootstrapPath

    sys.path.insert(0, str(_BootstrapPath(__file__).resolve().parents[3]))

import argparse
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from experiments.shared.initial_ray_control_case import load_initial_ray_control_case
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
from seismic_tomography.domain.ray_tracing import InitialRayGenerationRule, InitialRayTemplateFactory
from seismic_tomography.services.initial_ray_control_loader import InitialRayControlLoader

DEFAULT_CASE_PATH = Path(__file__).resolve().parent / "cases" / "two_boundary_control_preview.json"


@dataclass(frozen=True, slots=True)
class EvaluatedControlRule:
    name: str
    template_kind: str
    priority: int
    accepted: bool
    reason: str
    preview_points: np.ndarray | None


def _line_style_for(rule_name: str, template_kind: str, accepted: bool) -> tuple[str, str]:
    normalized_name = rule_name.lower()
    if accepted:
        if template_kind == "direct":
            return "#7f7f7f", ":"
        if "conrad" in normalized_name:
            return "#1f77b4", "-"
        if "moho" in normalized_name:
            return "#d62728", "-"
        return "#2ca02c", "-."
    if "conrad" in normalized_name:
        return "#1f77b4", "--"
    if "moho" in normalized_name:
        return "#d62728", "--"
    return "#4c78a8", "--"


def _preview_generation_rule(control_rule) -> InitialRayGenerationRule:
    return InitialRayGenerationRule(
        name=control_rule.name,
        template_kind=control_rule.template_kind,
        enabled=True,
        target_discontinuity_name=control_rule.target_discontinuity_name,
        turning_depth_ratio=control_rule.turning_depth_ratio,
        anchor_discontinuity_name=control_rule.anchor_discontinuity_name,
    )


def _evaluate_control_rule(control_rule, case, earth_model) -> EvaluatedControlRule:
    reason = "accepted"
    accepted = True

    if not control_rule.enabled:
        accepted = False
        reason = "disabled"
    elif control_rule.required_phase is not None and control_rule.required_phase != case.phase:
        accepted = False
        reason = "phase_gate"
    elif (
        control_rule.required_discontinuity_name is not None
        and control_rule.required_discontinuity_name not in {discontinuity.name for discontinuity in case.discontinuities}
    ):
        accepted = False
        reason = "required_surface"
    elif control_rule.max_source_depth is not None and float(case.source[2]) > control_rule.max_source_depth:
        accepted = False
        reason = "max_depth"

    preview_points = None
    try:
        template = InitialRayTemplateFactory(earth_model).create_templates(
            source_point=case.source,
            receiver_point=case.receiver,
            rules=(_preview_generation_rule(control_rule),),
        )[0]
        preview_points = template.anchor_points[:, [0, 2]]
    except Exception:
        preview_points = None

    return EvaluatedControlRule(
        name=control_rule.name,
        template_kind=control_rule.template_kind,
        priority=control_rule.priority,
        accepted=accepted,
        reason=reason,
        preview_points=preview_points,
    )


def build_visualizer_spec(case_path: Path = DEFAULT_CASE_PATH) -> PlaceholderSkeletonSpec:
    case = load_initial_ray_control_case(case_path)
    earth_model = case.build_earth_model()
    control_rules = InitialRayControlLoader().load_from_rows(case.control_rows)
    evaluated_rules = tuple(_evaluate_control_rule(control_rule, case, earth_model) for control_rule in control_rules)

    accepted_rules = tuple(rule for rule in evaluated_rules if rule.accepted)
    skipped_rules = tuple(rule for rule in evaluated_rules if not rule.accepted)

    path_lines = []
    for rule in evaluated_rules:
        if rule.preview_points is None:
            continue
        color, linestyle = _line_style_for(rule.name, rule.template_kind, rule.accepted)
        path_lines.append(
            PlaceholderPathLine(
                label=(f"accepted: {rule.name}" if rule.accepted else f"skipped: {rule.name} ({rule.reason})"),
                points=rule.preview_points,
                color=color,
                linestyle=linestyle,
                linewidth=2.2 if rule.accepted else 1.6,
            )
        )

    info_lines = [
        "status: step3-a control preview",
        f"case_id: {case.case_id}",
        f"phase: {case.phase}",
        "default_model: Conrad 15 km / Moho 35 km",
        f"control_rows: {len(control_rules)}",
        f"accepted_rules: {len(accepted_rules)}",
        f"skipped_rules: {len(skipped_rules)}",
        "implemented: InitialRayControlPort",
        "implemented: ExcelInitialRayControlAdapter",
        "implemented: InitialRayControlLoader",
        "acceptance_gates: phase_gate, required_surface, max_depth",
        "family_rule: direct + progressively deeper layer_dive",
    ]
    for rule in accepted_rules:
        info_lines.append(f"accept[{rule.priority}]: {rule.name} ({rule.template_kind})")
    for rule in skipped_rules:
        info_lines.append(f"skip[{rule.priority}]: {rule.name} ({rule.reason})")

    diagnostics = tuple(
        PlaceholderDiagnostic(
            iteration=index + 1,
            residual=float(rule.priority),
            residual_delta=1.0 if rule.accepted else 0.0,
            convergence_tolerance=0.5,
        )
        for index, rule in enumerate(evaluated_rules)
    )

    return PlaceholderSkeletonSpec(
        title=f"step3-a control preview: {case.case_id}",
        info_lines=tuple(info_lines),
        velocity_layers=tuple(
            PlaceholderVelocityLayer(layer.depth_top, layer.depth_bottom, layer.vp, layer.vs)
            for layer in case.velocity_layers
        ),
        discontinuities=tuple(
            PlaceholderDiscontinuity(discontinuity.name, discontinuity.depth)
            for discontinuity in case.discontinuities
        ),
        path_lines=tuple(path_lines),
        point_markers=(
            PlaceholderPointMarker("receiver", (float(case.receiver[0]), float(case.receiver[2])), "#2ca02c"),
            PlaceholderPointMarker("source", (float(case.source[0]), float(case.source[2])), "#ff7f0e"),
        ),
        diagnostics=diagnostics,
        primary_metric_title="accepted control flag",
        secondary_metric_title="control priority",
        primary_metric_label="accept=1 / skip=0",
        secondary_metric_label="priority",
        tolerance_label="accept threshold",
    )


def create_figure():
    return create_placeholder_skeleton_figure(build_visualizer_spec())


def build_argument_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Render the step3-a control-preview visualizer")
    parser.add_argument("--case-path", type=Path, default=DEFAULT_CASE_PATH, help="Input JSON case path")
    parser.add_argument("--save-path", type=Path, default=None, help="Optional output image path")
    parser.add_argument("--no-show", action="store_true", help="Do not open an interactive matplotlib window")
    return parser


def main() -> int:
    args = build_argument_parser().parse_args()
    figure = create_placeholder_skeleton_figure(build_visualizer_spec(args.case_path))
    return save_or_show_figure(figure, save_path=args.save_path, no_show=args.no_show)


if __name__ == "__main__":
    raise SystemExit(main())
