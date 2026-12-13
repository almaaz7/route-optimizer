"""Our own errors. The services raise them; main.py turns them into HTTP replies."""


class InvalidInputError(Exception):
    """The request breaks a rule. Becomes a 400."""


class NotFoundError(Exception):
    """The thing asked for does not exist. Becomes a 404."""
