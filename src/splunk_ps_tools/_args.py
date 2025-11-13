import logging
from argparse import ArgumentParser, Namespace

from doyles_magic_tool_kit import __version__


def add_default_arguments_and_parse(parser: ArgumentParser) -> Namespace:

    """Add standard arguments to instance of argparse.ArgumentParser
    and parse.

    Returns:
        Namespace: parsed args
    """

    # logging
    parser.add_argument('-l', '--log_level', help='Set the log level. Defaults to INFO', choices=['DEBUG', 'INFO', 'WARNING', 'ERROR', 'CRITICAL'], default=logging.INFO)
    parser.add_argument('-f', '--log_dir', help='Set the log file location. Defauts to stdout')
    parser.add_argument('-v', '--verbose', help='Increase the verbosity of logging', action='store_true')
    parser.add_argument('-d', '--debug', help='Set debug logging. Shortcut for --log_level DEBUG', action='store_true')
    # version
    parser.add_argument('-V', '--version', help='Return the installed version and exit', action='version', version=f'{parser.prog} {__version__}')

    args = parser.parse_args()
    if args.debug:
          args.log_level = logging.DEBUG
    return args

class BaseParser(ArgumentParser):

    def __init__(self, *args, **kwargs):
        super(BaseParser, self).__init__(*args, **kwargs)
        self.add_argument('-l', '--log_level', help='Set the log level. Defaults to INFO', choices=['DEBUG', 'INFO', 'WARNING', 'ERROR', 'CRITICAL'], default=logging.INFO)
        self.add_argument('-f', '--log_dir', help='Set the log file location. Defauts to stdout')
        self.add_argument('-v', '--verbose', help='Increase the verbosity of logging', action='store_true')
        self.add_argument('-d', '--debug', help='Set debug logging. Shortcut for --log_level DEBUG', action='store_true')
        # version
        self.add_argument('-V', '--version', help='Return the installed version and exit', action='version', version=f'{self.prog} {__version__}')

    def parse_args(self):
        args = super().parse_args()

        if args.debug:
            args.log_level = logging.DEBUG

        return args