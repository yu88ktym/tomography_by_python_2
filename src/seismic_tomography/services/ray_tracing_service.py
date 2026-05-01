from seismic_tomography.ray_tracing_service.domain.ray_tracing_factory import PseudoBendingAndSnellRayTracingFactory
from domain.ray_path import RayPath

class RayTracingService:
    """
    与えらえた震源一覧と観測点一覧を RayTracingFactory に渡し、地震×観測点の全波線経路を生成して返却するためのサービスクラスです。
    """
    
    def __init__(self, earth_model, ray_solver, sources, receivers, settings):
        self.earth_model = earth_model
        self.ray_solver = ray_solver # 地震波の経路を計算するためのアルゴリズムを提供するクラス
        self.sources = sources
        self.receivers = receivers
        self.settings = settings

    def build_ray_path_set(self, sources, receivers) -> list:
        """
        sources: 震源の位置情報一覧
        receivers: 観測点の位置情報一覧
        震源-観測点を結ぶペアをその掛け合わせ分作成します。
        """
        ray_path_set = []
        for s in sources:
            for r in receivers:
                ray_path_set.append((s, r))
        return ray_path_set
    
    def create_rays(self, sources, receivers) -> list[RayPath]:
        """
        input:
            sources: 震源の位置情報一覧
            receivers: 観測点の位置情報一覧
        output:
            list[RayPath]: 計算された地震波の全経路のリスト
        
        地震波の経路を計算するためのアルゴリズムを提供するクラスを使用して、
        与えられた地震×観測点の全波線経路を計算した結果を返却します。
        複数の波線決定法が存在することを考え、settingsで指定されたアルゴリズムを使用して計算を行います。
        """
        if self.settings.ray_solver_algorithm == "pseudo_bending":
            ray_tracer = PseudoBendingAndSnellRayTracingFactory(self.earth_model, self.settings.max_iterations)
        else:
            raise ValueError(f"Unsupported ray solver algorithm: {self.settings.ray_solver_algorithm}")
        
        ray_path_set = self.build_ray_path_set(sources, receivers)
        return [ray_tracer.create_ray(s, r) for s, r in ray_path_set]
