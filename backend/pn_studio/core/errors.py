"""App-wide exceptions.

Each error has a friendly `user_message` (safe to show in the app) and a detailed str() for logs.
"""


class PNStudioError(Exception):
    user_message = "Something went wrong. Please try again."


class ToolError(PNStudioError):
    """An external tool (FFmpeg, WanGP) failed or is missing."""

    user_message = "Our video engine had a problem. Please try again in a moment."


class EngineError(PNStudioError):
    """An AI/template engine failed."""

    user_message = "We couldn't create this video. Please try again."


class OutOfMemoryError(EngineError):
    """The GPU ran out of memory (CUDA OOM)."""

    user_message = "The video engine is busy. We'll retry with lighter settings."


class ValidationError(PNStudioError):
    """Bad user input (wrong file type, too many photos, ...)."""

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.user_message = message


class NotFoundError(PNStudioError):
    user_message = "Not found."


class ConflictError(PNStudioError):
    """Action not allowed in the current state (e.g. choosing before previews exist)."""

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.user_message = message
