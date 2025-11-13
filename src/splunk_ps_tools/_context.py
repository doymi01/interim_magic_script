from __future__ import annotations

from contextvars import ContextVar

from git import Actor

from . import __package__

__program__ = ContextVar('__program__', default=__package__)
__author__ = ContextVar('__author__', default=Actor(__program__.get(), f"{__program__.get()}@{__package__}"))
