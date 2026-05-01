from dataclasses import dataclass

@dataclass
class Settings:
    P_or_S: str
    solve_hypocenters: bool
    solve_velocity: bool
    
    ray_solver_algorithm: str = "pseudo_bending" # デフォルトのアルゴリズムはpseudo_bendingとする
    inversion_algorithm: str = "lsqr" # デフォルトのアルゴリズムはlsqrとする

    def set_tomography_settings(self, P_or_S: str, solve_hypocenters: bool, solve_velocity: bool, ray_solver_algorithm: str = "pseudo_bending", inversion_algorithm: str = "lsqr"):
        self.P_or_S = P_or_S
        self.solve_hypocenters = solve_hypocenters
        self.solve_velocity = solve_velocity
        self.ray_solver_algorithm = ray_solver_algorithm
        self.inversion_algorithm = inversion_algorithm
    
    def get_tomography_settings(self) -> dict:
        return {
            "P_or_S": self.P_or_S,
            "solve_hypocenters": self.solve_hypocenters,
            "solve_velocity": self.solve_velocity,
            "ray_solver_algorithm": self.ray_solver_algorithm,
            "inversion_algorithm": self.inversion_algorithm
        }
