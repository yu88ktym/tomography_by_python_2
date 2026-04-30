from src.domain.ray_tracing_factory import PseudoBendingAndSnellRayTracingFactory

class RayTracingService:
    """
    与えらえた震源と観測点情報を RayPath に渡し、地震波の経路を計算させて返却するためのサービスクラスです。
    
    """
    
    def __init__(self, earth_model, ray_solver, sources, receivers, settings):
        self.earth_model = earth_model
        self.ray_solver = ray_solver # 地震波の経路を計算するためのアルゴリズムを提供するクラス
        self.sources = sources
        self.receivers = receivers
        self.settings = settings

    def build_ray_path_set(self, source, receiver) -> list:
        """
        source: 震源の位置情報
        receiver: 観測点の位置情報
        震源-観測点を結ぶペアをその掛け合わせ分作成します。
        """
        ray_path_set = []
        for s in source:
            for r in receiver:
                ray_path_set.append((s, r))
        return ray_path_set
    
    def trace_ray(self, source, receiver):
        """
        source: 震源の位置情報
        receiver: 観測点の位置情報
        
        地震波の経路を計算するためのアルゴリズムを提供するクラスを使用して、
        与えられた2点の地震波到達の最短経路を計算した結果を返却します。
        複数の波線決定法が存在することを考え、settingsで指定されたアルゴリズムを使用して計算を行います。
        
        """
        if self.settings.ray_solver_algorithm == "pseudo_bending":
            ray_tracer = PseudoBendingAndSnellRayTracingFactory(self.earth_model, self.settings.max_iterations)
        else:
            raise ValueError(f"Unsupported ray solver algorithm: {self.settings.ray_solver_algorithm}")
        
        return ray_tracer.create_ray(source, receiver)
