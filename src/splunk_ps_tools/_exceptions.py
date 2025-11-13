from __future__ import annotations

import types
from typing import Optional, Union


class PSToolsException(Exception):
    
    def __init__(
        self,
        exception: Exception,
        description: Optional[str] = None,
        exc_info: Union[tuple[type[BaseException], BaseException, types.TracebackType], tuple[None, None, None]] = (
            None,
            None,
            None,
        ),
    ) -> None:
        super().__init__()
        self.exception = exception
        self.exc_info = exc_info
        self._description = description

    def __str__(self) -> str:
        if self._description:
            return self._description
        return f'SplunkPSToolsException: {self.exception!r}'

class BadConfError(PSToolsException):
    pass

class SplunkPSToolsException(PSToolsException):
    pass