import functools
import inspect
import logging
import time
from datetime import timedelta

from .exceptions import PSCommonBaseError

# TRACE = False

##################################################
# DEBUG WRAPPER FUNCTION W/TRACE
##################################################
def trace_wrapper(TRACE=False):
    def debug_decorator(func):
        @functools.wraps(func)
        def trace_debug(*args, **kwargs):
            logger = logging.getLogger(func.__module__)
            logger.setLevel(logging.NOTSET)
            frame = inspect.stack(1)
            args_repr = [repr(a) for a in args]
            kwargs_repr = [f"{k}={v!r}" for k, v in kwargs.items()]
            signature = ", ".join(args_repr + kwargs_repr)

            try:
                logger.debug("Calling '%s(%s)' from file='%s', lineno=%s, code_context='%s'",
                    func.__name__, signature, frame[1].filename, frame[1].lineno, frame[1].code_context[0].strip(), extra={'trace': True})
            finally:
                del frame

            start_t = time.perf_counter()

            try:
                _result = func(*args, **kwargs)
            except PSCommonBaseError as e:
                logger.debug("%s: Exception: %s", func.__name__, e.__dict__, exc_info=True, stack_info=True, extra={'trace': True})
                raise e from None
            except Exception as e:
                logger.debug("%s: Exception: %s",
                                func.__name__, repr(e), stacklevel=2, exc_info=True, stack_info=True, extra={'trace': True})
                raise e from None

            delta_t = timedelta(seconds=time.perf_counter() - start_t)
            logger.debug("'%s' took %s",
                func.__name__, delta_t, extra={'trace': True})

            logger.debug("'%s()' returned '%s'",
                func.__name__, repr(_result), extra={'trace': True})

            return _result

        @functools.wraps(func)
        def normal_debug(*args, **kwargs):
            logger = logging.getLogger(func.__name__)
            logger.setLevel(logging.NOTSET)
            try:
                _result = func(*args, **kwargs)
            except PSCommonBaseError as e:
                raise e from None
            except Exception as e:
                logger.debug("%s: Exception: %s",
                                func.__name__, repr(e), stacklevel=2, exc_info=True, stack_info=True)
                raise e from None

            logger.debug("RETURNED: %s", repr(_result))

            return _result

        if TRACE:
            return trace_debug
        else:
            return normal_debug

    return debug_decorator
