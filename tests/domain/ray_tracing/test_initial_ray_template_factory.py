import numpy as np
import pytest

from seismic_tomography.domain.earth_model.earth_model import EarthModel, FixedDepthDiscontinuity
from seismic_tomography.domain.ray_tracing import (
    InitialRayGenerationRule,
    InitialRayTemplateFactory,
)


def _build_earth_model() -> EarthModel:
    return EarthModel.from_depth_profile(
        depths=[0.0, 15.0, 35.0, 120.0],
        p_velocities=[5.3, 5.8, 7.7, 7.7],
        s_velocities=[3.0, 3.4, 4.4, 4.4],
        discontinuities=(
            FixedDepthDiscontinuity(name="conrad", depth=15.0),
            FixedDepthDiscontinuity(name="moho", depth=35.0),
        ),
    )


def test_initial_ray_template_factory_generates_direct_turning_and_headwave_geometries() -> None:
    factory = InitialRayTemplateFactory(_build_earth_model())
    source = np.array([12.0, 0.0, 100.0], dtype=np.float64)
    receiver = np.array([0.0, 0.0, 0.0], dtype=np.float64)
    rules = [
        InitialRayGenerationRule(name="direct candidate", template_kind="direct"),
        InitialRayGenerationRule(name="turning candidate", template_kind="turning", turning_depth_ratio=0.5),
        InitialRayGenerationRule(name="headwave candidate", template_kind="headwave", anchor_discontinuity_name="moho"),
    ]

    templates = factory.create_templates(source_point=source, receiver_point=receiver, rules=rules)

    assert [template.name for template in templates] == [
        "direct candidate",
        "turning candidate",
        "headwave candidate",
    ]
    np.testing.assert_allclose(
        templates[0].anchor_points,
        np.array(
            [
                [0.0, 0.0, 0.0],
                [12.0, 0.0, 100.0],
            ],
            dtype=np.float64,
        ),
    )
    np.testing.assert_allclose(
        templates[1].anchor_points,
        np.array(
            [
                [0.0, 0.0, 0.0],
                [6.0, 0.0, 110.0],
                [12.0, 0.0, 100.0],
            ],
            dtype=np.float64,
        ),
    )
    np.testing.assert_allclose(
        templates[2].anchor_points,
        np.array(
            [
                [0.0, 0.0, 0.0],
                [0.0, 0.0, 35.0],
                [12.0, 0.0, 35.0],
                [12.0, 0.0, 100.0],
            ],
            dtype=np.float64,
        ),
    )


def test_headwave_rule_requires_known_discontinuity_when_generating_templates() -> None:
    factory = InitialRayTemplateFactory(_build_earth_model())
    source = np.array([12.0, 0.0, 100.0], dtype=np.float64)
    receiver = np.array([0.0, 0.0, 0.0], dtype=np.float64)

    with pytest.raises(KeyError, match="Unknown discontinuity"):
        factory.create_templates(
            source_point=source,
            receiver_point=receiver,
            rules=[
                InitialRayGenerationRule(
                    name="missing boundary",
                    template_kind="headwave",
                    anchor_discontinuity_name="lab",
                )
            ],
        )


def test_turning_rule_validates_turning_depth_ratio() -> None:
    with pytest.raises(ValueError, match="turning_depth_ratio"):
        InitialRayGenerationRule(name="invalid turning", template_kind="turning", turning_depth_ratio=1.5)
