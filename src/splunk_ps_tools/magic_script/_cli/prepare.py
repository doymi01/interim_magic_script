import logging
import os
import shutil
import sys
from argparse import Namespace
from datetime import datetime
from multiprocessing import cpu_count, get_start_method, set_start_method

import git as Git

from ...common import trace_wrapper, GLOBAL, baseLoggerConfig
from .. import constraints, exceptions, utils

set_start_method('spawn', force=True)

ALLOWED_DIRS = ['apps', 'deployment-apps', 'slave-apps', 'master-apps', 'peer-apps', 'manager-apps', 'system', 'users', 'shcluster']
PROTECTED_ROOT_FILES = ['etc', '.git', 'artifacts', '.gitignore', 'logs']
APPS_DIRS = ['apps', 'deployment-apps', 'slave-apps', 'master-apps', 'peer-apps', 'manager-apps', *os.path.join('shcluster', 'apps')]
GITIGNORE = [
    '# exclude everything',
    '*',
	'# allow specific',
    '!/.gitignore',
    '!/*-manifest',
	'!*/',
	'!/etc/apps/**',
    '!/etc/deployment-apps/**',
    '!/etc/manager-apps/**',
    '!/etc/peer-apps/**',
    '!/etc/shcluster/apps/**',
    '!/etc/master-apps/**',
    '!/etc/slave-apps/**',
    '!/etc/system/local/**',
    '!/etc/system/metadata/local.meta',
    '!/etc/system/README/*.spec',
    '!/etc/system/excluded',
    '!/etc/system/.hash',
    '!/etc/users/**',
	'# exclude junk in the tree',
    '/etc/users/**/history',
    '/etc/users/**/default',
    '/etc/apps/**/lookups/*.index.alive',
    '/etc/apps/**/lookups/*.csv.default',
    '/etc/apps/**/lookups/*/*',
    '/etc/**/default.old.*',
	'*.pyo',
	'*.pyc',
    '*.tmp',
    '.*.sw?',
    '._*',
    '.DS_Store',
    '__MACOSX/**'
]

@trace_wrapper()  # noqa: F405
def main(args: 'Namespace'):   # noqa: F405
    logger = logging.getLogger(GLOBAL.prog)  # noqa: F405
    logger.debug(args)


    _gitignore = os.path.join(args.src, '.gitignore')
    _git = os.path.join(args.src, '.git')
    _etc = os.path.join(args.src, 'etc')


    # ensure owner has read/write permissions
    # remove symbolic links
    # remove .gitignore files
    for root, dirs, files in os.walk(args.src):
        for dir in [os.path.join(root, d) for d in dirs]:
            os.chmod(dir, constraints.DIR_MODE)
            
        for file in [os.path.join(root, f) for f in files]:
            try:
                if os.path.basename(file) == '.gitignore':
                    os.unlink(file)
                if file.endswith(".py") or file.endswith(".sh"):
                    os.chmod(file, os.stat(file).st_mode & 0o700 | constraints.FILE_MODE)
                else:
                    os.chmod(file, constraints.FILE_MODE)
            except FileNotFoundError:
                if os.path.islink(file):
                    logger.error("%s is a symbolic link to %s", file, os.readlink(file))
                    os.unlink(file)

    # create a .gitignore file
    if not os.path.isfile(_gitignore):
        logger.info(".gitignore does not exist. creating")
        with open(_gitignore, 'w', encoding='utf-8') as f:
            f.write('\n'.join(GITIGNORE))

    if not os.path.isdir(_git):
        # no repo exists
        logger.debug("%s is not a git repo", args.src)
        r = Git.Repo.init(args.src, initial_branch='main')
        r.index.add(['.gitignore'])
        r.index.commit('Initial .gitignore')
        logger.debug("deleting untracked files")
        commit_tag = 'vOriginal'
        commit_msg = 'Initial from customer'
    else:
        # directory exists, maybe it is a repo
        logger.debug("%s already exists", _git)
        try:
            r = Git.Repo(args.src)
        except Git.InvalidGitRepositoryError:
            return "Something is wrong with your git repo.\nTo absolutely start over, delete the .git directory and run this again.\n\n**WARNING** You will lose all history if you do this."
        logger.debug("git repo valid")
        commit_tag = str(args.start_time)
        commit_msg = 'Update from customer'

    r.git.clean('-dfX')
    r.git.add(all=True)
    if r.is_dirty():
        logger.debug("repo is dirty -- committing changes")
        r.git.commit(m=commit_msg)
        try:
            r.git.tag(a=commit_tag, m=f"Created by {GLOBAL.prog} {GLOBAL.__version__}")  # noqa: F405
        except:
            pass

    for tree in APPS_DIRS:
        tree = os.path.join(_etc, tree)
        try:
            for dir in [ d for d in os.listdir(tree) if constraints.re_apps_we_never_migrate.search(d) ]:
                # shutil.rmtree(os.path.join(_etc, tree, dir))
                with open(os.path.join(_etc, tree, dir, 'excluded'), 'a', encoding='utf-8') as f:
                    pass
        except FileNotFoundError:
            continue

    r.git.add(all=True)
    if r.is_dirty():
        logger.debug("repo is dirty -- committing changes")
        r.git.commit('-m', "Non-Migratable Apps Excluded")

    # logger.debug("deleting untracked files")
    # r.git.clean('-dfX')
    
    return "SUCCESS"

def cli():
    import argparse

    _cli = argparse.ArgumentParser(description='Use to initially prepare a customer-provided diag for the "magic-script" utility')
    # required
    _cli.add_argument('src', metavar='DIAG_DIR', help='Path to the diag. Defaults to the current directory', nargs='?', default=os.getcwd())
    _cli.add_argument('-V', '--version', help='returns the installed version', action='version', version=f'{_cli.prog} {GLOBAL.__version__}')
    # logging
    _cli.add_argument('-l', '--log_level', help='set the log level', default=logging.INFO)
    _cli.add_argument('-f', '--log_dir', help='set the log file')
    _cli.add_argument('-v', '--verbose', help='increase the verbosity of logging', action='store_true')
    _cli.add_argument('-d', '--debug', help='sets debug logging', action='store_true')

    args = _cli.parse_args()

    if args.debug:
          args.log_level = logging.DEBUG

    args.src=os.path.abspath(args.src.rstrip(os.sep))
    args.start_time = datetime.today().isoformat(sep='T', timespec='seconds').replace(':','-')
    args.artifacts = os.path.join(args.src, 'artifacts', args.start_time)

    GLOBAL.prog = _cli.prog

    baseLoggerConfig(log_level=args.log_level, prog=GLOBAL.prog, log_dir=args.log_dir, verbose=args.verbose)
    logger = logging.getLogger(GLOBAL.prog)
    logger.info("%s Version: %s", GLOBAL.prog, GLOBAL.__version__)
    logger.info("Python: %s", GLOBAL.__python__)
    logger.info("Platform: %s", GLOBAL.__platform__)
    if 'multiprocessing' in sys.modules:
        logger.info("Start Method: %s", get_start_method())
        logger.info("CPU Count: %s", cpu_count())
    logger.info("Total Memory: %s", GLOBAL.__mem_total)
    logger.info("Available Memory: %s", GLOBAL.__mem_avail)

    try:
          args.diag = utils.validate_diag(args.src)
    except exceptions.InvalidDiagError:
          return f"{args.src} is not a valid Splunk diag"

    if main(args) == 'SUCCESS':
        print()
        print(">>> The diag has been prepared for processing and a git repo has been created.")
        print(">>> You can now run process-diag against this same source dir and once it completes")
        print(">>> you can audit the changes using your favorite tool -- I prefer VSCode.")
        print()
        print(">>> Before you commit any changes, create a new branch so that the original diag")
        print(">>> from the customer is preserved. You can revert to the original by running 'git add * && git reset --hard'")
        print()
    else:
        print('>>> Failed', file=sys.stderr)
        return 1

if __name__ == "__main__":
        sys.exit(cli())