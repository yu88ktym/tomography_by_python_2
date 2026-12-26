from .picks_raypath import RayPath

class RayTracingResult:
    def __init__(self, success: bool, raypath: RayPath, fail_reason: str | None = None):
        self.success = success
        self.raypath = raypath
        self.fail_reason = fail_reason
