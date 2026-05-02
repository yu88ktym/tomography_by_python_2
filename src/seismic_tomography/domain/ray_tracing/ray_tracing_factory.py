from abc import ABC, abstractmethod
from seismic_tomography.domain.earth_model.earth_model import EarthModel
from seismic_tomography.domain.ray_tracing.ray_path import RayPath

class RayTracingFactory(ABC):
    """
    このクラスは、地震波の伝播に関する物理的なモデルやアルゴリズムを実装し、震源と観測点の位置関係や
    地震波の速度構造などを考慮して、地震波到達の最短経路を計算します。
    """
    def __init__(self, earth_model, max_iterations):
        self.earth_model = earth_model
        self.convergence = False
        self.max_iterations = max_iterations
        
    @abstractmethod
    def create_ray(self, start_point, end_point, phase: str) -> RayPath:
        """settingsで指定されたアルゴリズムに基づいて、地震波の経路を計算するためのメソッドです。"""
        ...
    
    def _check_convergence(self) -> bool:
        """波線の経路が収束したかどうかを判断するためのメソッドです。"""
        return self.convergence


class PseudoBendingAndSnellRayTracingFactory(RayTracingFactory):
    """
    このクラスは、pseudo_bendingアルゴリズムとSnellの法則を使用して波線経路を計算します。
    地震波速度不連続境界を含む構造における波線経路を正確に計算することができます。
    """
    
    def create_ray(self, start_point, end_point, phase: str) -> RayPath:
        """
        地震波線の最小経路を計算するためのアルゴリズムを実装します。
        """
        ray_path = RayPath.from_endpoints(start_point, end_point, phase=phase)
        self._add_discontinuities_cross_point(ray_path)
        
        for iteration in range(self.max_iterations):
            self._snell_law(ray_path)
            self._pseudo_bending(ray_path)
            if self._check_convergence():
                break
        return ray_path
    
    def _snell_law(self, ray_path: RayPath) -> None:
        """
        Snellの法則を適用して、波線全体のうち地震波不連続面上に位置している波線の屈折を計算します
        """
        pass
    
    def _pseudo_bending(self, ray_path: RayPath) -> None:
        """
        pseudo_bendingアルゴリズムを適用して、波線全体のうち地震波不連続面上に位置していない波線の経路を更新します。
        """
        pass
    
    def _add_discontinuities_cross_point(self, ray_path: RayPath) -> None:
        """
        モデルに登録された地震波不連続面との交点を追加するためのメソッドです。
        具体的な実装はここに記述します。
        """
        pass
