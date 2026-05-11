from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from seismic_tomography.domain.ray_tracing import InitialRayControlRule
from seismic_tomography.domain.ray_tracing.initial_ray_template_factory import _normalize_template_kind


def _optional_str(value: object) -> str | None:
    if value is None:
        return None
    normalized = str(value).strip()
    return normalized or None


def _optional_float(value: object, field_name: str) -> float | None:
    if value is None or str(value).strip() == "":
        return None
    if isinstance(value, bool):
        raise ValueError(f"{field_name} must be numeric when provided")
    if not isinstance(value, (int, float)):
        raise ValueError(f"{field_name} must be numeric when provided")
    return float(value)


def _optional_int(value: object, field_name: str) -> int | None:
    if value is None or str(value).strip() == "":
        return None
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{field_name} must be an integer when provided")
    return int(value)


def _as_bool(value: object, field_name: str, *, default: bool = True) -> bool:
    if value is None or str(value).strip() == "":
        return default
    if isinstance(value, bool):
        return value
    normalized = str(value).strip().lower()
    if normalized in {"true", "1", "yes", "y", "on"}:
        return True
    if normalized in {"false", "0", "no", "n", "off"}:
        return False
    raise ValueError(f"{field_name} must be boolean-like")


@dataclass(slots=True)
class InitialRayControlLoader:
    """row dict を domain control rule へ正規化する service です."""

    def load_from_rows(self, rows: Sequence[Mapping[str, object]]) -> tuple[InitialRayControlRule, ...]:
        return tuple(self._load_one_row(row, index) for index, row in enumerate(rows))

    def _load_one_row(self, row: Mapping[str, object], index: int) -> InitialRayControlRule:
        name = _optional_str(row.get("name")) or f"control_rule_{index + 1}"
        template_kind = _normalize_template_kind(str(row["template_kind"]))
        enabled = _as_bool(row.get("enabled"), "control_rows.enabled", default=True)
        priority = _optional_int(row.get("priority"), "control_rows.priority")
        target_discontinuity_name = _optional_str(row.get("target_discontinuity_name")) or _optional_str(
            row.get("anchor_discontinuity_name")
        )

        return InitialRayControlRule(
            name=name,
            template_kind=template_kind,
            enabled=enabled,
            priority=100 if priority is None else priority,
            required_phase=_optional_str(row.get("required_phase")),
            required_discontinuity_name=_optional_str(row.get("required_discontinuity_name")),
            max_source_depth=_optional_float(row.get("max_source_depth"), "control_rows.max_source_depth"),
            target_discontinuity_name=target_discontinuity_name,
            turning_depth_ratio=_optional_float(
                row.get("turning_depth_ratio"),
                "control_rows.turning_depth_ratio",
            ),
            anchor_discontinuity_name=target_discontinuity_name,
        )
