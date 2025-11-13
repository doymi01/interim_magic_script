import posixpath
import sys
from hashlib import sha1


def s2_path(bucket: str) -> str:
    
    try:
        _index, _suffix = bucket.split("~", 1)
        return posixpath.join(_index, "db", *[sha1(_suffix.encode('utf-8')).hexdigest()[x:x+2] for x in range(0,4,2)], _suffix)

    except Exception as e:
        
        return e
    
def cli():
    import argparse
    cli = argparse.ArgumentParser()
    cli.add_argument('bid', help='Bucket ID in the index~id~guid format')
    
    args = cli.parse_args()
    
    return s2_path(args.bid)

if __name__ == '__main__':
    
    sys.exit(cli())

        