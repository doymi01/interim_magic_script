from .. import *






@trace_wrapper()
def cli(): 
    _cli = argparse.ArgumentParser(description='Use to process a customer-provided diag for migration to Splunk Cloud')
    # common and required
    _cli.add_argument('src', metavar='DIAG_DIR', help='Path to the diag. Defaults to the current directory.', nargs='?', default=os.getcwd())
    _cli.add_argument('-r', '--role', choices=['indexer', 'idx-peer', 'searchhead', 'deployer', 'cm', 'one'], help='The role of the server this diag came from', action='append')
    _cli.add_argument('--classic', help='if the target is a classic (not Victoria) stack', action='store_true')

    # opposite "no" type parameters (e.g. --no-appinspect)
    _cli.add_argument('--appinspect', dest='appinspect', help='Vet the apps with appinspect', action=argparse.BooleanOptionalAction, default=True)
    _cli.add_argument('--fix', help="Use MAGIC to fix these apps", action=argparse.BooleanOptionalAction, default=True)
    _cli.add_argument('--package', help='Create tar files', action=argparse.BooleanOptionalAction, default=True)
    _cli.add_argument('--sort', help='Sort the confs', action=argparse.BooleanOptionalAction, default=True)
    
    # parameters for tweaking the behavior and output
    _cli.add_argument('--keep-sched', help="app locals will contain enabled searches. Special use cases only", action='store_true')
    _cli.add_argument('--keep-dma', help="app locals will contain enabled DMA. Special use cases only", action='store_true')
    _cli.add_argument('--assume-valid', help="override the logic to validate the diag name", action='store_true')
    _cli.add_argument('--processes', '-p', help=argparse.SUPPRESS, type=int, default=cpu_count())
    _cli.add_argument('--include', help=argparse.SUPPRESS, action='append')
    
    args = add_default_arguments_and_parse(_cli)
    
    

if __name__ == "__main__":
        import sys
        sys.exit(cli())