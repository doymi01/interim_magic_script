from __future__ import annotations

import logging
import os
import shutil
import sys
import tarfile
from contextvars import ContextVar
from datetime import datetime

from git import Actor, Repo
from git.exc import InvalidGitRepositoryError

from splunk_ps_tools._classes import BaseParser
from splunk_ps_tools._context import __author__, __program__
from splunk_ps_tools._logging import setup_logging
from splunk_ps_tools.diag_tools._classes import DiagRepo

_token = ContextVar('_token', default='magic')
class DiagExtractor(DiagRepo):
    import re

    from splunk_ps_tools.diag_tools import bad_patterns

    re_bad_files = re.compile("|".join(bad_patterns))

    local_str = r'/\1_{token}/local/'
    re_rename_local = re.compile(r'\/(search|launcher)\/local\/')

    lookups_str = r'/\1_{token}/lookups/'
    re_rename_lookups = re.compile(r'\/(search|launcher)\/lookups\/(?!geo_)')

    meta_str = r'/\1_{token}/metadata/local.meta'
    re_rename_meta = re.compile(r'\/(search|launcher)\/metadata/local.meta')


    @staticmethod
    def _filter(member, path):
        """Extract filter for the tarfile

        Strips the leading diag name from the file
        and returns None for items that should be
        filtered out

        Sets the file and directory modes

        Args:
            member (Tarinfo): _description_
            path (str): _description_

        Returns:
            Tarinfo: the member to be extracted or None
        """

        token = _token.get()
        logger = logging.getLogger(DiagExtractor.__name__)

        member.name = os.path.relpath(member.name, member.name.split(os.sep)[0])

        if not DiagRepo.re_etc_dirs.search(member.name):
            if not DiagRepo.re_splunk_manifest.search(member.name):
                return None

        if DiagExtractor.re_bad_files.search(member.name):
            return None

        if member.size == 0:
            return None

        logger.info(f'{member.name} is ALLOWED')

        if member.isreg():
            logger.debug(f'{member.name} is file')
            member.name = DiagExtractor.re_rename_local.sub(DiagExtractor.local_str.format(token=token), member.name)
            member.name = DiagExtractor.re_rename_lookups.sub(DiagExtractor.lookups_str.format(token=token), member.name)
            member.name = DiagExtractor.re_rename_meta.sub(DiagExtractor.meta_str.format(token=token), member.name)
            member.mode = 0o0600
            return member

        elif member.isdir():
            logger.debug(f'{member.name} is DIR')
            member.mode = 0o0700
            return member

    def extract_diag(self, src_tar, long_host=True, token=None):

        if token is not None:
            _token.set(token)
        
        with tarfile.open(src_tar) as tar:
            src_diag = tar.next().name.split(os.sep)[0]

            try:
                self.diag, self.host, self.date, self.time = DiagRepo.re_diag_name.match(src_diag).groups()
                if not long_host:
                    # shorten hostname
                    self.host = self.host.split('.')[0]
                self.host = self.host.lower()
            except AttributeError:
                self.logger.error(f"{src_tar} does not contain a valid Splunk diag {src_diag}")
                return f"{src_tar} does not contain a valid Splunk diag {src_diag}"
            
            # normalize the diag name by replacing the date and time with zeros
            # self.diag_dir = SplunkDiag.re_date_time_pattern.sub('0000-00-00_00-00-00', self.diag)
            self.diag_name = f"magic-{self.host}-0000-00-00_00-00-00"
            self.diag_dir = os.path.join(self.working_dir, self.diag_name)

            os.makedirs(self.diag_dir, exist_ok=True)

            # remove all the files from the working dir
            # so deletes can be detected as well
            if os.path.isdir(os.path.join(self.diag_dir, 'etc')):
                shutil.rmtree(os.path.join(self.diag_dir, 'etc'))

            # extract the files from the tar to the normalized directory name
            for member in tar.getmembers():
                tar.extract(member, os.path.join(self.diag_dir), filter=self._filter)

        # restore files that we want to always preserve
        for path in DiagExtractor.SKIP_WORKTREE:
            try:
                self.git.checkout(path)
            except Exception:
                pass
            
        # self.commit_changes(self.diag_name)

def main(args):
    from splunk_ps_tools.diag_tools._classes import DiagRepo, SplunkDiag2
    logger = logging.getLogger(__program__.get())
    author = __author__.get()

    src = os.path.abspath(args.src)
    dest = os.path.abspath(args.dest)

    with DiagExtractor(dest) as repo:

        # do stuff
        repo.extract_diag(src, long_host=args.long_host, token=args.token)

        if repo.is_dirty(untracked_files=True):
            logger.info("Repository is dirty")
            repo.commit_changes(repo.diag_name)
            repo.index.commit(f"{repo.diag_name} Source Updated")
            count = 0
            while f"{repo.diag}/{count}" in repo.tags:
                count += 1

            repo.create_tag(f"{repo.diag}/{count}")
        else:
            logger.info("No changes")

            # add a tag

            # __exit__ will do the merging back to the source branch
            # or delete the branch without merging if there is an exception

def cli():
    _cli = BaseParser(description='Extract a Splunk diag for revision tracking and magic script processing')
    _cli.add_argument('src', metavar='SRC_TAR', help='The source tar.gz produced by the "splunk diag" command')
    _cli.add_argument('dest', metavar='DEST_DIR', help='The destination directory that will contain the git repo and all extracted diags')
    _cli.add_argument('--long-host', help="DO NOT shorten the hostname", action='store_true')
    _cli.add_argument('--token', help="suffix for search and launcher", default='magic')
    _cli.add_argument('--commit', metavar='COMMIT_OR_TAG', help='A specific commit or tag to start with. (only if you know what you are doing)')

    args = _cli.parse_args()

    args.src=os.path.abspath(args.src.rstrip(os.sep))
    args.dest=os.path.abspath(args.dest.rstrip(os.sep))
    args.start_time = datetime.today().isoformat(sep='T', timespec='seconds').replace(':','-')
    args.artifacts = os.path.join(args.dest, 'extract_logs', args.start_time)

    if not args.log_dir:
        args.log_dir = args.artifacts

    os.makedirs(os.path.dirname(args.dest), exist_ok=True)

    __program__.set(_cli.prog)
    __author__.set(Actor(__program__.get(), f"{__program__.get()}@splunk_ps_tools"))

    logger = setup_logging(args)

    try:
        return main(args)
    except InvalidGitRepositoryError:
        repo = Repo.init(args.dest, initial_branch=DiagRepo.INITIAL_BRANCH)
        _gitignore = os.path.join(repo.working_dir, '.gitignore')
        with open(_gitignore, 'w') as f:
            f.write("\n".join(DiagRepo.GITIGNORE))
        repo.index.add([_gitignore])
        repo.index.commit(f"Repository Initialized by {__program__.get()}", author=__author__.get())
        return main(args)

if __name__ == '__main__':
    # /opt/work/customers/lilly/lilly-spe/diag-sh-i-039102f1ca0f55f23-2025-02-27_15-48-05.tar.gz /opt/work/customers/lilly/lilly-spe/test-diag

    # from splunk_ps_tools.diag_tools.extract_diag import cli
    import sys
    sys.exit(cli())