from ... import BaseParser
from .. import *
from .extract_diag import main

def cli():

    _cli = BaseParser(description="Extract a diag to a given path")
    _cli.add_argument('src', metavar='SRC', help="path to the diag in tar.gz format")
    _cli.add_argument('dest', metavar='DEST', help="path to the destination")
    _cli.add_argument('--long-host', help="DO NOT shorten the hostname", action='store_true')

    args = _cli.parse_args()

    args.src=os.path.abspath(args.src.rstrip(os.sep))
    args.dest=os.path.abspath(args.dest.rstrip(os.sep))
    args.start_time = datetime.today().isoformat(sep='T', timespec='seconds').replace(':','-')
    args.artifacts = os.path.join(args.dest, 'extract_logs', args.start_time)

    if not args.log_dir:
        args.log_dir = args.artifacts

    os.makedirs(os.path.dirname(args.dest), exist_ok=True)

    GLOBAL.prog = _cli.prog
    
    logger = setup_logging(args)

    return main(args.src, args.dest, args.start_time, args.long_host)

if __name__ == "__main__":
    sys.exit(cli())