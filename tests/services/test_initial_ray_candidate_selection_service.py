from numpy import array

from seismic_tomography.domain.ray_tracing import (
    InitialRayFamilyBuilder,
    InitialRayGenerationRule,
    InitialRayTemplateFactory,
)
from seismic_tomography.domain.earth_model.earth_model import EarthModel, FixedDepthDiscontinuity
from seismic_tomography.domain.ray_tracing.ray_tracing_factory import PseudoBendingIterationDiagnostic
from seismic_tomography.services.initial_ray_candidate_selection_service import InitialRayCandidateSelectionService


class FakeSeedRayTracer:
    def __init__(self) -> None:
        self.last_stop_reason = "converged"

    def create_ray_from_seed(self, initial_ray_path, observed_travel_time: float):
        residual_by_point_count = {2: 0.2, 5: 0.5, 7: 0.8}
        residual = residual_by_point_count[initial_ray_path.N]
        initial_ray_path.travel_time = observed_travel_time - residual
        diagnostics = (
            PseudoBendingIterationDiagnostic(
                iteration=1,
                ray_path=initial_ray_path.ray_path.copy(),
                previous_ray_path_for_display=initial_ray_path.ray_path.copy(),
                residual=residual,
                residual_delta=float("inf"),
                relative_residual_delta=float("inf"),
                convergence_tolerance=1.0e-3,
                converged=True,
                added_middle_points=False,
                update_scale=1.0,
                subdivision_count=initial_ray_path.N - 1,
                objective_residual=residual,
            ),
        )
        return initial_ray_path, diagnostics


def test_initial_ray_candidate_selection_service_picks_lowest_residual_candidate() -> None:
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
        source_point=array([12.0, 0.0, 10.0]),
        receiver_point=array([0.0, 0.0, 0.0]),
        rules=[
            InitialRayGenerationRule(name="P direct", template_kind="direct"),
            InitialRayGenerationRule(name="P via Conrad", template_kind="layer_dive", target_discontinuity_name="conrad"),
            InitialRayGenerationRule(name="P via Moho", template_kind="layer_dive", target_discontinuity_name="moho"),
        ],
    )
    candidates = InitialRayFamilyBuilder().build_candidates(templates, phase="P")

    result = InitialRayCandidateSelectionService(FakeSeedRayTracer()).trace_candidates(
        candidates,
        observed_travel_time=12.0,
    )

    assert len(result.traced_candidates) == 3
    assert result.selected_candidate.name == "P direct"
    assert result.selected_candidate.final_residual == 0.2
    assert all(candidate.stop_reason == "converged" for candidate in result.traced_candidates)
