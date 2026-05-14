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


def test_initial_ray_template_factory_generates_direct_and_layer_dive_geometries() -> None:
    factory = InitialRayTemplateFactory(_build_earth_model())
    source = np.array([12.0, 0.0, 10.0], dtype=np.float64)
    receiver = np.array([0.0, 0.0, 0.0], dtype=np.float64)
    rules = [
        InitialRayGenerationRule(name="P direct", template_kind="direct"),
        InitialRayGenerationRule(name="P via Conrad", template_kind="layer_dive", target_discontinuity_name="conrad"),
        InitialRayGenerationRule(name="P via Moho", template_kind="layer_dive", target_discontinuity_name="moho"),
    ]

    templates = factory.create_templates(source_point=source, receiver_point=receiver, rules=rules)

    assert [template.name for template in templates] == [
        "P direct",
        "P turning below Conrad",
        "P turning below Moho",
    ]
    np.testing.assert_allclose(
        templates[0].anchor_points,
        np.array(
            [
                [0.0, 0.0, 0.0],
                [12.0, 0.0, 10.0],
            ],
            dtype=np.float64,
        ),
    )
    np.testing.assert_allclose(
        templates[1].anchor_points,
        np.array(
            [
                [0.0, 0.0, 0.0],
                [3.6, 0.0, 15.0],
                [6.0, 0.0, 25.0],
                [10.0, 0.0, 15.0],
                [12.0, 0.0, 10.0],
            ],
            dtype=np.float64,
        ),
        atol=1.0e-10,
    )
    np.testing.assert_allclose(
        templates[2].anchor_points,
        np.array(
            [
                [0.0, 0.0, 0.0],
                [1.1612903225806452, 0.0, 15.0],
                [2.7096774193548385, 0.0, 35.0],
                [6.0, 0.0, 77.5],
                [9.777777777777779, 0.0, 35.0],
                [11.555555555555555, 0.0, 15.0],
                [12.0, 0.0, 10.0],
            ],
            dtype=np.float64,
        ),
        atol=1.0e-10,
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


def test_layer_dive_rule_requires_target_discontinuity_deeper_than_source() -> None:
    factory = InitialRayTemplateFactory(_build_earth_model())
    source = np.array([12.0, 0.0, 40.0], dtype=np.float64)
    receiver = np.array([0.0, 0.0, 0.0], dtype=np.float64)

    with pytest.raises(ValueError, match="deeper than the source depth"):
        factory.create_templates(
            source_point=source,
            receiver_point=receiver,
            rules=[
                InitialRayGenerationRule(
                    name="invalid via Conrad",
                    template_kind="layer_dive",
                    target_discontinuity_name="conrad",
                )
            ],
        )


def test_direct_template_inserts_discontinuity_points_when_crossing_boundaries() -> None:
    factory = InitialRayTemplateFactory(_build_earth_model())
    source = np.array([12.0, 0.0, 100.0], dtype=np.float64)
    receiver = np.array([0.0, 0.0, 0.0], dtype=np.float64)

    template = factory.create_templates(
        source_point=source,
        receiver_point=receiver,
        rules=[InitialRayGenerationRule(name="deep direct", template_kind="direct")],
    )[0]

    np.testing.assert_allclose(
        template.anchor_points,
        np.array(
            [
                [0.0, 0.0, 0.0],
                [1.8, 0.0, 15.0],
                [4.2, 0.0, 35.0],
                [12.0, 0.0, 100.0],
            ],
            dtype=np.float64,
        ),
        atol=1.0e-10,
    )


def test_surface_reflection_template_adds_reflection_point_and_source_side_family() -> None:
    factory = InitialRayTemplateFactory(_build_earth_model())
    source = np.array([12.0, 0.0, 10.0], dtype=np.float64)
    receiver = np.array([0.0, 0.0, 0.0], dtype=np.float64)

    templates = factory.create_templates(
        source_point=source,
        receiver_point=receiver,
        rules=[
            InitialRayGenerationRule(name="pP direct", template_kind="direct", surface_reflection=True),
            InitialRayGenerationRule(
                name="pP via Conrad",
                template_kind="layer_dive",
                target_discontinuity_name="conrad",
                surface_reflection=True,
            ),
        ],
    )

    np.testing.assert_allclose(
        templates[0].anchor_points,
        np.array(
            [
                [0.0, 0.0, 0.0],
                [12.0, 0.0, 0.0],
                [12.0, 0.0, 10.0],
            ],
            dtype=np.float64,
        ),
        atol=1.0e-10,
    )
    np.testing.assert_allclose(
        templates[1].anchor_points,
        np.array(
            [
                [0.0, 0.0, 0.0],
                [3.6, 0.0, 15.0],
                [6.0, 0.0, 25.0],
                [8.4, 0.0, 15.0],
                [12.0, 0.0, 0.0],
                [12.0, 0.0, 10.0],
            ],
            dtype=np.float64,
        ),
        atol=1.0e-10,
    )


def test_template_factory_splits_direct_template_when_source_is_near_discontinuity() -> None:
    factory = InitialRayTemplateFactory(_build_earth_model())
    source = np.array([12.0, 0.0, 15.0], dtype=np.float64)
    receiver = np.array([0.0, 0.0, 0.0], dtype=np.float64)

    templates = factory.create_templates(
        source_point=source,
        receiver_point=receiver,
        rules=[InitialRayGenerationRule(name="P direct", template_kind="direct")],
    )

    assert [template.name for template in templates] == [
        "P direct [source initialized above Conrad]",
        "P direct [source initialized below Conrad]",
    ]
    assert float(templates[0].anchor_points[-2, 2]) < 15.0
    assert float(templates[1].anchor_points[-2, 2]) > 15.0
    np.testing.assert_allclose(templates[0].anchor_points[-1], source)
    np.testing.assert_allclose(templates[1].anchor_points[-1], source)


def test_layer_dive_template_splits_when_source_is_on_target_boundary() -> None:
    factory = InitialRayTemplateFactory(_build_earth_model())
    source = np.array([12.0, 0.0, 15.0], dtype=np.float64)
    receiver = np.array([0.0, 0.0, 0.0], dtype=np.float64)

    templates = factory.create_templates(
        source_point=source,
        receiver_point=receiver,
        rules=[
            InitialRayGenerationRule(
                name="P via Conrad",
                template_kind="layer_dive",
                target_discontinuity_name="conrad",
            )
        ],
    )

    assert [template.name for template in templates] == [
        "P turning below Conrad [source initialized above Conrad]",
        "P turning below Conrad [source initialized below Conrad]",
    ]
    assert all(template.anchor_points.shape[0] >= 3 for template in templates)
    assert float(templates[0].anchor_points[-2, 2]) < 15.0
    assert float(templates[1].anchor_points[-2, 2]) > 15.0
