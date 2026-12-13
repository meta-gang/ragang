class TemplateNotFoundException(Exception):
    """The project template is missing from the installation."""
    def __init__(self):
        super().__init__("Framework Error: Initial template not found")

class HTMLNotFoundException(Exception):
    """The bundled dashboard is missing from the installation."""
    def __init__(self):
        super().__init__("Framework Error: Front entrypoint index.html not found")

class RagangInitError(Exception):
    """Copying the project template failed."""
