import json
import os
from io import StringIO

from ...common import add_default_arguments_and_parse
from ...magic_script.classes.reports import MagicReports

def main(results, outdir):

    outdir = os.path.abspath(outdir)
    os.makedirs(outdir, exist_ok=True)

    splunkbase_acs = MagicReports.create_acs_splunkbase(results)

    with open(os.path.join(outdir, results['args']['diag']['host'] + '-acs_splunkbase_bulk_install.json'), 'w', encoding='utf-8') as f:
        json.dump(splunkbase_acs, f, indent=2, ensure_ascii=False)

def cli():
    import argparse

    _cli = argparse.ArgumentParser(description="Create acs bulk splunkbase from a magic script results file")
    
    _cli.add_argument('src', help="Results file")
    _cli.add_argument('dest', help="Destination directory to create the json file")
    
    args = add_default_arguments_and_parse(_cli)
    
    # postprocess arg stuff here
    args.src = os.path.abspath(args.src)
    args.dest = os.path.abspath(args.dest)
    
    with open(args.src, "r") as f:
        data = json.load(f)

    return main(data, args.dest)

if __name__ == "__main__":
    import sys
    sys.exit(cli())