from __future__ import annotations

import logging
import types
from argparse import ArgumentParser

import git as Git

from . import __version__
from ._wrappers import verbose_wrapper


class SplunkPsToolsBaseClass():

    def __init__(self, *args, **kwargs):
        self.logger = logging.getLogger(self.__class__.__name__)
        self.logger.debug(f"Initializing Class Instance...")
        super().__init__(*args, **kwargs)
    
    def __enter__(self):
        
        self.logger.info("Entering context manager")
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        self.logger.info("Exiting context manager")
        return


class SplunkPsToolsSingleton(type):

    _instances = {}

    def __call__(cls, *args, **kwargs):
        if cls not in cls._instances:
            cls._instances[cls] = super().__call__(*args, **kwargs)
        return cls._instances[cls]

class SplunkPsToolsResult():

    def __init__(self,
                 success: bool = True,
                 errors: set = set(),
                 warnings: set = set(),
                 info: set = set(),
                 **kwargs: dict):
        super().__init__()
        self.success = success
        self.errors = errors
        self.warnings = warnings
        self.info = info
        self.payload = None
        self.__dict__.update(kwargs)
        
    def __bool__(self):
        return self.success
    
    def __str__(self):
        return str(({k: v for k,v in self.__dict__.items() if not k.startswith('_')}))

    def read_result(self, other:SplunkPsToolsResult, include_payload=False):
        for k,v in [(k,v) for k,v in other.__dict__.items() if type(v) is set]:
            if k in self:
                self.__dict__[k].union(v)
            else:
                self.__dict__[k] = v

    def update(self, key, value):
        
        self.__dict__[key] = self.__dict__.get(key, set()).union(value)
        


class BaseParser(ArgumentParser):

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.add_argument('-l', '--log_level', help='Set the log level. Defaults to INFO', choices=['DEBUG', 'INFO', 'WARNING', 'ERROR', 'CRITICAL'], default=logging.INFO)
        self.add_argument('-f', '--log_dir', help='Set the log file location. Defauts to stdout')
        self.add_argument('-v', '--verbose', help='Increase the verbosity of logging', action='store_true')
        self.add_argument('-d', '--debug', help='Set debug logging. Shortcut for --log_level DEBUG', action='store_true')
        # version
        self.add_argument('-V', '--version', help='Return the installed version and exit', action='version', version=f'{self.prog} {__version__}')

    @verbose_wrapper()
    def parse_args(self):
        args = super().parse_args()

        if args.debug:
            args.log_level = logging.DEBUG

        return args
    
class RepoWrapper(Git.Repo):
    
    def __init__(self, path = None, odbt = ..., search_parent_directories = False, expand_vars = True, **kwargs):

        super().__init__(path, odbt, search_parent_directories, expand_vars)