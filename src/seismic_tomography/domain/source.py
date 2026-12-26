class Source:
    def __init__(
        self, 
        id: str,
        location: tuple[float, float, float]
    ):
        self.id = id
        self.location = location

class Sources:
    def __init__(self, sources: list[Source]):
        self.sources = self.sources
