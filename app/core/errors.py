"""One error type for every refused action, shared by REST and MCP."""


class RuleError(Exception):
    """A request we refuse on purpose.

    The message is written for whoever reads it next, person or model: what went wrong,
    then what to do about it.
    """

    def __init__(self, code: str, message: str, http_status: int = 409, **details: str):
        super().__init__(message)
        self.code = code
        self.message = message
        self.http_status = http_status
        self.details = details  # what a program needs, such as the id of an order


def explain_bad_input(problems: list[dict]) -> str:
    """Pydantic's list of problems as "quantity: Input should be less than or equal to 50".

    It never repeats what was sent. That could be a password, or text that can't be encoded.
    """
    return "; ".join(
        f"{'.'.join(map(str, p['loc']))}: {p['msg'].removeprefix('Value error, ')}"
        for p in problems
    )


def not_found(code: str, message: str) -> RuleError:
    return RuleError(code, message, http_status=404)
