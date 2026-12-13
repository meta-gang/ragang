class RagangStructureException(Exception):
    """The project or the flow lacks a required part."""
    def __init__(self, msg: str):
        super().__init__(msg)
