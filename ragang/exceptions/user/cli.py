class NoEntryPointException(Exception):
    """The project has no ``manager.py``."""
    def __init__(self):
        super().__init__(
            "Framework Error: 'manager.py' is not found in the root directory. "
            "\nRun 'ragang init <path>' to create a new project.")


class InvalidFlowIdException(Exception):
    """The project defines no flow with this ID."""


class NoConfigFileException(Exception):
    """The project has no ``settings.py``."""
    def __init__(self):
        super().__init__(
            "'settings.py' file is not found in the root directory. "
            "\nAdd 'settings.py' to access configuration variables.")

class NotAllowedQueryFileException(Exception):
    """A query file lies outside the allowed directories or has the wrong type."""
    def __init__(self, path: str):
        super().__init__(f"Query file paths must be either 'custom/**/file.txt' or 'generated/**/file.json' but received '{path}'")
