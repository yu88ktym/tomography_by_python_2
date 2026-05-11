from __future__ import annotations

from argparse import ArgumentParser, Namespace
from typing import Sequence

from seismic_tomography.infra.csv_ports import (
    CSVEarthModelPort,
    CSVReceiversPort,
    CSVSourcesPort,
)
from seismic_tomography.presenter.csv_tomography_result_presenter import CSVTomographyResultPresenter
from seismic_tomography.services.tomography_service import TomographyService
from seismic_tomography.settings import (
    OBSERVED_RESIDUAL_DELTA_CONVERGENCE,
    Settings,
    THEORETICAL_TRAVEL_TIME_DELTA_CONVERGENCE,
)


def build_argument_parser() -> ArgumentParser:
    """CLI 引数の定義を返します."""
    default_settings = Settings()
    parser = ArgumentParser(description="Run the seismic tomography workflow")
    parser.add_argument("--earth-model-csv", default="input/earth_model.csv")
    parser.add_argument("--sources-csv", default="input/sources.csv")
    parser.add_argument("--receivers-csv", default="input/receivers.csv")
    parser.add_argument("--pickings-csv", default="input/pickings.csv")
    parser.add_argument("--discontinuities-csv", default="input/discontinuities.csv")
    parser.add_argument("--output-dir", default="output")
    parser.add_argument("--phase")
    parser.add_argument("--ray-solver-algorithm", default=None)
    parser.add_argument(
        "--ray-tracing-convergence-mode",
        choices=(OBSERVED_RESIDUAL_DELTA_CONVERGENCE, THEORETICAL_TRAVEL_TIME_DELTA_CONVERGENCE),
        default=None,
    )
    parser.add_argument("--inversion-algorithm", default=None)
    parser.add_argument("--solve-velocity", dest="solve_velocity", action="store_true", default=None)
    parser.add_argument("--no-solve-velocity", dest="solve_velocity", action="store_false")
    parser.add_argument("--solve-hypocenters", dest="solve_hypocenters", action="store_true", default=None)
    parser.add_argument("--no-solve-hypocenters", dest="solve_hypocenters", action="store_false")
    parser.add_argument("--max-iterations", type=int, default=None)
    parser.add_argument("--enable-ray-tracing", dest="enable_ray_tracing", action="store_true", default=None)
    parser.add_argument("--disable-ray-tracing", dest="enable_ray_tracing", action="store_false")
    parser.set_defaults(
        phase=default_settings.phase,
        ray_solver_algorithm=None,
        ray_tracing_convergence_mode=None,
        inversion_algorithm=None,
        solve_velocity=None,
        solve_hypocenters=None,
        max_iterations=None,
        enable_ray_tracing=None,
    )
    return parser


def build_settings_from_args(args: Namespace) -> Settings:
    """CLI 引数を Settings へ変換します."""
    settings_kwargs = {}
    if args.enable_ray_tracing is not None:
        settings_kwargs["enable_ray_tracing"] = args.enable_ray_tracing
    if args.phase is not None:
        settings_kwargs["phase"] = args.phase
    if args.solve_velocity is not None:
        settings_kwargs["solve_velocity"] = args.solve_velocity
    if args.solve_hypocenters is not None:
        settings_kwargs["solve_hypocenters"] = args.solve_hypocenters
    if args.ray_solver_algorithm is not None:
        settings_kwargs["ray_solver_algorithm"] = args.ray_solver_algorithm
    if args.ray_tracing_convergence_mode is not None:
        settings_kwargs["ray_tracing_convergence_mode"] = args.ray_tracing_convergence_mode
    if args.inversion_algorithm is not None:
        settings_kwargs["inversion_algorithm"] = args.inversion_algorithm
    if args.max_iterations is not None:
        settings_kwargs["max_iterations"] = args.max_iterations
    return Settings(**settings_kwargs)


def build_tomography_service(args: Namespace) -> TomographyService:
    """
    引数に従って port 実装と TomographyService を組み立てます
    """
    settings = build_settings_from_args(args)
    return TomographyService(
        settings=settings,
        earth_model_port=CSVEarthModelPort(
            earth_model_csv_path=args.earth_model_csv,
            discontinuities_csv_path=args.discontinuities_csv,
        ),
        sources_port=CSVSourcesPort(
            sources_csv_path=args.sources_csv,
            pickings_csv_path=args.pickings_csv,
        ),
        receivers_port=CSVReceiversPort(receivers_csv_path=args.receivers_csv),
        result_presenter=CSVTomographyResultPresenter(output_dir=args.output_dir),
    )


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entrypoint です."""
    # CLI 引数のパース
    parser = build_argument_parser()
    args = parser.parse_args(list(argv) if argv is not None else None)
    
    # TomographyService の組み立てと実行
    tomography_service = build_tomography_service(args)
    result = tomography_service.run()
    
    # 結果の保存とログ出力
    saved_paths = tomography_service.save_results(result)
    print(f"Generated {len(result.ray_paths)} ray path(s).")
    for output_name, output_path in saved_paths.items():
        print(f"Saved {output_name} to {output_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
