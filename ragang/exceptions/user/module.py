class DependencyConnectionException(TypeError):
    """``&`` and ``|`` links were mixed."""
    def __init__(self, msg: str):
        super().__init__(msg)


class DuplicateModuleIdException(ValueError):
    """Two modules of a flow share an ID."""
    def __init__(self, module_ids: set[str]):
        super().__init__(f"Duplicate module ids '{module_ids}'")


class InvalidModuleIdException(ValueError):
    """A module ID has unsupported characters or cannot be resolved."""
    def __init__(self, module_id: str, additional_msg: str=None):
        super().__init__(f"Invalid module id '{module_id}'.\n" + (additional_msg or ''))


class FlowOutputException(Exception):
    """The flow ended without an answer."""
    def __init__(self, msg: str = None):
        super().__init__(msg or
                         "The output module must return an generated string with the key 'gen', but none was given")


class MultipleStarterModuleException(Exception):
    """A flow has more than one starter module."""
    def __init__(self, old_mid: str, new_mid: str):
        super().__init__(f"Cannot set multiple starter Module\n"
                         f"Trying to set '{new_mid}' as a starter module again, but module '{old_mid}' is already set as a starter module.")


class UnlinkedModuleException(Exception):
    """A module selected a successor without a link to it."""
    def __init__(self, src_mid: str, unlinked: list[str]):
        super().__init__(f"Module '{src_mid}' attempted to call unlinked modules '{unlinked}'."
                         f"Check '{src_mid}.output['next']'")

class ModuleOutputException(Exception):
    """A module output breaks the output contract."""
    def __init__(self, msg: str):
        super().__init__(msg)


class MissingMetricInput(ModuleOutputException):
    """An executed module did not supply a value referenced by a metric."""


class ModuleCopyException(TypeError):
    """A module, or a value it exchanges, cannot be copied for an isolated execution."""
    def __init__(self, module_id: str, part: str, cause: BaseException):
        super().__init__(
            f"Module '{module_id}' cannot run in isolation: {part} cannot be copied "
            f"({type(cause).__name__}: {cause}). Keep clients, locks and connections as attributes of the "
            f"module or its adapters, and return plain data from execute().")
