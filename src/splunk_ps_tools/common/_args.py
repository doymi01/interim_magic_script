import logging
from argparse import ArgumentParser, Namespace

from ..common import GLOBAL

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
    parser.add_argument('-V', '--version', help='Return the installed version and exit', action='version', version=f'{parser.prog} {GLOBAL.__version__}')
    
    args = parser.parse_args()
    if args.debug:
          args.log_level = logging.DEBUG
    return args