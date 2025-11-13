from __future__ import annotations

import functools
import inspect
import logging
import traceback

VERBOSE = False

INDENT = " " * 8

start_format = "\n".join([
    'CALLING FUNCTION',
    '',
    INDENT + 'Function: %s',
    INDENT + 'File: %s',
    INDENT + 'Line: %s',
    INDENT + 'Context: %s',
    INDENT + 'Args: %s',
    ''
])

end_format = "\n".join([
    'RETURNING FUNCTION',
    '',
    INDENT + 'Function: %s',
    INDENT + 'File: %s',
    INDENT + 'Line: %s',
    INDENT + 'Context: %s',
    INDENT + 'Time: %s',
    INDENT + 'Returned Type: %s',
    INDENT + 'Returned Value: %s',
    ''
])


def verbose_wrapper(VERBOSE=VERBOSE):
    def verbose_outer(fn):
        logger = logging.getLogger(fn.__module__)
        @functools.wraps(fn)
        def verbose_inner(*args, **kwargs):
            from time import perf_counter
            from datetime import timedelta
            
            frame = inspect.stack(1)
            try:
                args_repr = [repr(a) for a in args]
            except Exception as exc:
                args_repr = [exc]
            
            try:
                kwargs_repr = [f"{k}={v!r}" for k, v in kwargs.items()]
            except Exception as exc:
                kwargs_repr = [exc]
            signature = ", ".join(args_repr + kwargs_repr)

            try:
                logger.debug(start_format,
                    fn.__name__, frame[1].filename, frame[1].lineno, frame[1].code_context[0].strip(), signature, extra={'trace': True})
            finally:
                del frame

            start_t = perf_counter()
            _result = fn(*args, **kwargs)
            delta_t = timedelta(seconds=perf_counter() - start_t)
            
            frame = inspect.stack(1)
            try:
                logger.debug(end_format,
                            fn.__name__, frame[1].filename, frame[1].lineno, frame[1].code_context[0].strip(), delta_t, type(_result).__name__, repr(_result))
            finally:
                del frame
                
            return _result

        return verbose_inner

    def no_verbose_outer(fn):
        @functools.wraps(fn)
        def no_verbose_inner(*args, **kwargs):
            return fn(*args, **kwargs)
        return no_verbose_inner

    if VERBOSE:
        return verbose_outer
    else:
        return no_verbose_outer
