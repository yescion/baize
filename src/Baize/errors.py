class BaizeError(Exception):
    pass


class GraphDefinitionError(BaizeError):
    pass


class GraphValidationError(BaizeError):
    pass


class GraphExecutionError(BaizeError):
    pass


class GraphInterrupt(BaizeError):
    def __init__(self, value, node: str | None = None):
        self.value = value
        self.node = node
        super().__init__(f"Graph interrupted with value: {value}")


class GraphNestingError(BaizeError):
    pass


class CheckpointError(BaizeError):
    pass


class NodeNotFoundError(GraphDefinitionError):
    pass


class EntryPointNotSetError(GraphDefinitionError):
    pass


class OrphanNodeError(GraphValidationError):
    pass


class MaxSuperstepsExceeded(GraphExecutionError):
    pass
