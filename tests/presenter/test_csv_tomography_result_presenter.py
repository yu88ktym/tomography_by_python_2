from pathlib import Path

from seismic_tomography.domain.models import Picking, TracedRay
from seismic_tomography.domain.ray_tracing.ray_path import RayPath
from seismic_tomography.presenter.csv_tomography_result_presenter import CSVTomographyResultPresenter
from seismic_tomography.services.inversion_service import InversionResult, VelocityUpdate
from seismic_tomography.services.tomography_service import TomographyResult
from seismic_tomography.settings import Settings


def test_csv_presenter_writes_selected_output_files(tmp_path: Path) -> None:
    ray_path = RayPath.from_endpoints(source=[10.0, 20.0, 300.0], receiver=[11.0, 21.0, 0.0], phase="P")
    presenter = CSVTomographyResultPresenter(output_dir=tmp_path / "output")
    result = TomographyResult(
        traced_rays=[TracedRay(source_id="source-001", receiver_id="receiver-001", ray_path=ray_path)],
        pickings=[Picking(source_id="source-001", receiver_id="receiver-001", travel_time=12.5, phase="P")],
        inversion_result=InversionResult(
            algorithm="lsqr",
            status="placeholder",
            observation_count=1,
            ray_path_count=1,
            solve_velocity=True,
            solve_hypocenters=False,
            velocity_updates=[
                VelocityUpdate(
                    parameter="global_phase_scale",
                    phase="P",
                    delta_fraction=0.0,
                    basis="reserved for observation-equation solver output",
                )
            ],
        ),
    )

    saved_paths = presenter.present(result, Settings(solve_velocity=True, phase="P"))

    assert saved_paths["run_summary"].exists()
    assert saved_paths["ray_paths"].exists()
    assert saved_paths["pickings"].exists()
    assert saved_paths["inversion_summary"].exists()
    assert saved_paths["velocity_updates"].exists()
