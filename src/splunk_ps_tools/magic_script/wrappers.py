import functools
from . import exceptions

##################################################
# HANDLE CONFIG PARSER ERRORS
##################################################
def parsing_wrapper(func):
    import configparser

    @functools.wraps(func)
    def try_wrapper(*args, **kwargs):
        try:
            return func(*args, **kwargs)
        except configparser.ParsingError as e:
            raise exceptions.AppProcessingError(msg=e) from None

    return try_wrapper