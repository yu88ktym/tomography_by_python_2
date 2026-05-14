import numpy as np

from seismic_tomography.domain.earth_model.earth_model import EarthModel, FixedDepthDiscontinuity
from seismic_tomography.domain.ray_tracing import (
    InitialRayFamilyBuilder,
    InitialRayGenerationRule,
    InitialRayTemplateFactory,
)


def test_initial_ray_family_builder_expands_templates_to_seed_ray_paths() -> None:
    earth_model = EarthModel.from_depth_profile(
        depths=[0.0, 15.0, 35.0, 120.0],
        p_velocities=[5.3, 5.8, 7.7, 7.7],
        s_velocities=[3.0, 3.4, 4.4, 4.4],
        discontinuities=(
            FixedDepthDiscontinuity(name="conrad", depth=15.0),
            FixedDepthDiscontinuity(name="moho", depth=35.0),
        ),
    )
    templates = InitialRayTemplateFactory(earth_model).create_templates(
        source_point=np.array([12.0, 0.0, 10.0], dtype=np.float64),
        receiver_point=np.array([0.0, 0.0, 0.0], dtype=np.float64),
        rules=[
            InitialRayGenerationRule(name="P direct", template_kind="direct"),
            InitialRayGenerationRule(name="P via Conrad", template_kind="layer_dive", target_discontinuity_name="conrad"),
            InitialRayGenerationRule(name="P via Moho", template_kind="layer_dive", target_discontinuity_name="moho"),
        ],
    )

    candidates = InitialRayFamilyBuilder().build_candidates(templates, phase="P")

    assert [candidate.name for candidate in candidates] == [
        "P direct",
        "P turning below Conrad",
        "P turning below Moho",
    ]
    assert [candidate.seed_ray_path.N for candidate in candidates] == [2, 5, 7]
    np.testing.assert_allclose(candidates[0].seed_ray_path.first_point, np.array([0.0, 0.0, 0.0]))
    np.testing.assert_allclose(candidates[0].seed_ray_path.last_point, np.array([12.0, 0.0, 10.0]))
