from .. import *
from .merge_diag import main


def cli():

    _cli = argparse.ArgumentParser(description="Copy one diag directory to another",formatter_class=lambda prog: argparse.HelpFormatter(prog, width=255, max_help_position=255))
    _cli.add_argument('src', metavar='SRC', help="source directory")
    _cli.add_argument('dest', metavar='DEST', help="destination directory")

    args = add_default_arguments_and_parse(_cli)

    if args.debug:
          args.log_level = logging.DEBUG

    args.src=os.path.abspath(args.src.rstrip(os.sep))
    args.dest=os.path.abspath(args.dest.rstrip(os.sep))
    args.start_time = datetime.today().isoformat(sep='T', timespec='seconds').replace(':','-')
    args.artifacts = os.path.join(args.dest, 'extract_logs', args.start_time)

    if not args.log_dir:
        args.log_dir = args.artifacts

    os.makedirs(os.path.dirname(args.dest), exist_ok=True)

    GLOBAL.prog = _cli.prog

    # baseLoggerConfig(log_level=args.log_level, prog=GLOBAL.prog, log_dir=args.log_dir, verbose=args.verbose)
    # logger = logging.getLogger(GLOBAL.prog)
    # logger.info("%s Version: %s", GLOBAL.prog, GLOBAL.__version__)
    # logger.info("Python: %s", GLOBAL.__python__)
    # logger.info("Platform: %s", GLOBAL.__platform__)
    # if 'multiprocessing' in sys.modules:
    #     logger.info("Start Method: %s", get_start_method())
    #     logger.info("CPU Count: %s", cpu_count())
    # logger.info("Total Memory: %s", GLOBAL.__mem_total)
    # logger.info("Available Memory: %s", GLOBAL.__mem_avail)
    
    logger = setup_logging(args)


    return main(args.src, args.dest, args.start_time)

if __name__ == "__main__":
    sys.exit(cli())