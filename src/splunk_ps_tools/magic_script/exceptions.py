from __future__ import annotations

import types

from ..common.exceptions import PSCommonBaseError


class AppDisabledError(PSCommonBaseError):
    pass

class AppExcludedError(PSCommonBaseError):
    pass

class AppProcessingError(PSCommonBaseError):
    pass

class EmptyAppError(PSCommonBaseError):
    pass

class EmptyCronError(PSCommonBaseError):
    pass

class InvalidCronError(PSCommonBaseError):
    pass

class InvalidDiagError(PSCommonBaseError):

    def __str__(self):
        return f"{type(self).__name__}: {str(self.msg)}"

class InvalidIndexError(PSCommonBaseError):
    pass

class InvalidXMLError(PSCommonBaseError):
    pass

class SymbolicLinkError(PSCommonBaseError):
    pass

class BadConfError(PSCommonBaseError):
    
    def __init__(
        self,
        exception: Exception,
        description: str | None = None,
        exc_info: tuple[type[BaseException], BaseException, types.TracebackType] | tuple[None, None, None] = (
            None,
            None,
            None,
        ),
        **kwargs
    ) -> None:
        super().__init__(exception=exception, description=description, exc_info=exc_info)
        self.__dict__.update(kwargs)