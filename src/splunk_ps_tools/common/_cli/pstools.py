import argparse
from .._global import __version__

def cli():

    _cli = argparse.ArgumentParser(description="Splunk PS Tools")
    _cli.add_argument('-v', '--version', help='returns the installed version', action='version', version=f'{_cli.prog} {__version__}')
    
    _cli.parse_args()

    print(f'{_cli.prog} {__version__}')