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
from seismic_tomography.settings import Settings


def build_argument_parser() -> ArgumentParser:
    """CLI 引数の定義を返します."""
    parser = ArgumentParser(description="Run the seismic tomography workflow")
    parser.add_argument("--earth-model-csv", default="input/earth_model.csv")
    parser.add_argument("--sources-csv", default="input/sources.csv")
    parser.add_argument("--receivers-csv", default="input/receivers.csv")
    parser.add_argument("--pickings-csv", default="input/pickings.csv")
    parser.add_argument("--discontinuities-csv", default="input/discontinuities.csv")
    parser.add_argument("--output-dir", default="output")
    parser.add_argument("--phase")
    parser.add_argument("--ray-solver-algorithm", default="pseudo_bending")
    parser.add_argument("--inversion-algorithm", default="lsqr")
    parser.add_argument("--solve-velocity", action="store_true")
    parser.add_argument("--solve-hypocenters", action="store_true")
    parser.add_argument("--max-iterations", type=int, default=100)
    parser.add_argument("--disable-ray-tracing", action="store_true")
    return parser


def build_settings_from_args(args: Namespace) -> Settings:
    """CLI 引数を Settings へ変換します."""
    return Settings(
        enable_ray_tracing=not args.disable_ray_tracing,
        phase=args.phase,
        solve_velocity=args.solve_velocity,
        solve_hypocenters=args.solve_hypocenters,
        ray_solver_algorithm=args.ray_solver_algorithm,
        inversion_algorithm=args.inversion_algorithm,
        max_iterations=args.max_iterations,
    )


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
