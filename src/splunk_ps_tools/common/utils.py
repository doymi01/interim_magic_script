import os
import hashlib

def dir_checksum(path: str, fn) -> str:

    myhash = fn(os.path.basename(path.encode()))

    for root, dirs, files in os.walk(path):

        # hash the file names
        for file in sorted([f for f in files if f != ".hash" ]):
            myhash.update(fn(file.encode()).digest())
            fp = os.path.join(root, file)
            if os.path.isfile(fp):
                with open(fp, 'rb') as f:
                    while True:
                        buf = f.read(8192)
                        if not buf: break
                        myhash.update(fn(buf).digest())

    return str(myhash.hexdigest())

def file_checksum(fp: str, fn) -> str:

    myhash = fn()

    if os.path.isfile(fp):
        with open(fp, 'rb') as f:
            while True:
                buf = f.read(8192)
                if not buf: break
                myhash.update(fn(buf).digest())

    return str(myhash.hexdigest())


def tree_modified(path: str) -> bool:

    hash_fn = hashlib.blake2b
    hash_file = os.path.join(path, '.hash')

    if not os.path.isfile(hash_file):
        old_hash = hash_fn().hexdigest()
    else:
        with open(hash_file, 'r') as f:
            old_hash = f.read()

    myhash = dir_checksum(path, hash_fn)

    if myhash != old_hash:
        with open(hash_file, 'w') as f:
            f.write(myhash)
        return True
    else:
        return False
