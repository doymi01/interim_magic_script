from __future__ import annotations

import logging
import os
import shutil
import sys
import tarfile
import uuid

import git as Git
from git.exc import InvalidGitRepositoryError, NoSuchPathError
from gitdb.exc import BadName

from splunk_ps_tools._classes import SplunkPsToolsBaseClass, RepoWrapper
from splunk_ps_tools.diag_tools import *
from splunk_ps_tools.diag_tools._exceptions import *


class SplunkDiag2(SplunkPsToolsBaseClass):

    re_diag_name = re.compile(r"(?P<name>(diag|magic)-(?P<host>\S+)-(?P<date>\d{4}-\d{2}-\d{2})_(?P<time>\d{2}-\d{2}-\d{2}))$")

    def __init__(self, root):
        super().__init__()
        try:
            self.__dict__.update(self.re_diag_name.match(os.path.basename(root)).groupdict())
        except AttributeError as exc:
            self.logger.error("%s is not a valid Splunk diag directory", os.path.basename(root))
            raise InvalidSplunkDiagError(exception=type(exc), description="'%s' is not a valid Splunk diag directory" % os.path.basename(root), exc_info=sys.exc_info()) from None

        self.root = os.path.abspath(root)

class DiagRepo(SplunkPsToolsBaseClass, Git.Repo):

    INITIAL_BRANCH = 'main'

    GITIGNORE = [
        '*/artifacts/**',
        '/extract_logs/**',
        '/magic_logs/**'
    ]

    SKIP_WORKTREE = [
        '**/.ignore',
        '**/excluded'
    ]

    ASSUME_UNCHANGED = [
        '*.so',
        '*.dll',
        '*.png',
        '*.jp[e]?g'
    ]

    APPS_DIRS = [
        ('etc', 'apps',),
    ]

    PEER_DIRS = [
        ('etc', 'slave-apps',),
        ('etc', 'peer-apps',),
    ]

    MANAGER_DIRS = [
        ('etc', 'master-apps',),
        ('etc', 'manager-apps',),
    ]

    SHC_APPS_DIRS = [
        ('etc', 'shcluster', 'apps'),
    ]

    SHC_USERS_DIRS = [
        ('etc', 'shcluster', 'users'),
    ]

    USER_DIRS = [
        ('etc', 'users',),
    ]

    SYSTEM_DIRS = [
        ('etc', 'system',),
    ]

    ALL_APPS_DIRS = APPS_DIRS + PEER_DIRS + MANAGER_DIRS + SHC_APPS_DIRS
    ALL_USER_DIRS = USER_DIRS + SHC_USERS_DIRS

    ETC_DIRS = []
    for _dirs in [SYSTEM_DIRS, PEER_DIRS, APPS_DIRS, USER_DIRS, MANAGER_DIRS, SHC_APPS_DIRS, SHC_USERS_DIRS]:
        ETC_DIRS.extend(_dirs)

    re_diag_name = re.compile(r"(?P<name>(?:diag|magic)-(?P<host>\S+)-(?P<date>\d{4}-\d{2}-\d{2})_(?P<time>\d{2}-\d{2}-\d{2}))$")
    re_splunk_manifest = re.compile(rf"splunk(?:cloud)?-.*-manifest")
    re_etc_dirs = re.compile("|".join([x+os.sep for x in map(os.sep.join, ETC_DIRS)]))

    _trees = map(os.sep.join, ALL_APPS_DIRS + ALL_USER_DIRS)


    def __enter__(self):
        super().__enter__()
        self.start_branch = self.active_branch
        self.logger.info("Starting on branch %s", self.active_branch)

        if self.is_dirty(untracked_files=True):
            self.logger.info("Repo is dirty")
            self.logger.info("Stashing files")
            result = self.git.stash('push', '-u', '-m', self.__class__.__name__)
            self.logger.info(result)

        # create the required heads
        self.logger.debug(self.heads)
        for name in [self.wip_branch]:
            if name not in self.heads:
                self.logger.info(f"Creating Branch {name}")
                try:
                    self.create_head(name, self.src_branch)
                except BadName:
                    self.create_head(self.src_branch, DiagRepo.INITIAL_BRANCH)
                    self.git.checkout(self.src_branch)
                    self.git.rebase(DiagRepo.INITIAL_BRANCH)
                    self.create_head(name, self.src_branch)

        # checkout the source branch
        result = self.heads[self.wip_branch].checkout()
        self.logger.debug("Checked out branch %s", result)
        self.git.rebase(self.src_branch)
        self.head.reset(index=True, working_tree=True)

        # the repo is now prepared for any work to be performed
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):

        if exc_type is None:
            # do the merge to the initial branch
            self.logger.info("Merging branch %s into %s", self.wip_branch, self.src_branch)
            try:
                self.git.rebase(self.src_branch)
                self.git.checkout(self.src_branch)
                self.git.merge(self.wip_branch)
            except Exception as exc:
                self.logger.error("There are conflicts that must be resolved manually")
                exc_type, exc_val, exc_tb = sys.exc_info()
                return super().__exit__(exc_type, exc_val, exc_tb)

        # hard reset anything not committed
        self.git.add('--all')
        self.git.reset('--hard')

        # restore the original branch
        self.git.checkout(self.start_branch)

        # delete the temporary branch
        self.logger.info("Deleting branch %s", self.wip_branch)
        self.git.branch('-D', self.wip_branch)

        # restore the saved stash to get back to where we started
        if self.git.stash('list'):
            stash_list = self.git.stash('list').split('\n')
            if stash_list[0].split(': ')[2] == self.__class__.__name__:
                self.logger.info("Appling saved stash")
                result = self.git.stash('pop')
                self.logger.debug(result)

        return super().__exit__(exc_type, exc_val, exc_tb)

    def __init__(self, path, wip_branch=str(uuid.uuid4()), src_branch=INITIAL_BRANCH, **kwargs):
        super().__init__(path, search_parent_directories=False, **kwargs)
        self.wip_branch = wip_branch
        self.src_branch = src_branch
        self.author = Git.Actor(self.__class__.__name__, f"{self.__class__.__name__}@{__package__}")

    def _commit_specified(self, subdir):
        pass

    def _get_working_tree_files(self, subdir=''):
        search_path = os.path.join(self.working_dir, subdir)

        working_tree_files = set()

        for root, dirs, files in os.walk(search_path, topdown=True):
            dirs[:] = [d for d in dirs if d not in ['.git']]
            for file in files:
                working_tree_files.add(os.path.relpath(os.path.join(root, file), self.working_dir))

        return working_tree_files
    
    def _name(self, x, y):

        return os.sep.join(x.split(os.sep)[:y + 1])

    def system_dirs(self, entries, subdir=''):

        return {self._name(x, 2) for x in entries if re.match(rf"{os.path.join(subdir, 'etc', 'system')}", x)}
    
    def apps_dirs(self, entries, tree, subdir=''):

        len_t = len(os.path.join(subdir, tree).split(os.sep))

        return {self._name(x, len_t) for x in entries if x.startswith(os.path.join(subdir, tree)) and os.path.isdir(os.path.join(self.working_dir, self._name(x, len_t)))}

    def commit_changes(self, subdir=''):

        _name = lambda x,y: os.sep.join(x.split(os.sep)[:y + 1])

        _work = os.path.join(self.working_dir, subdir)

        _index = self.index
        _index_entries = {entry.path for entry in _index.entries.values() if entry.path.startswith(subdir)}
        _working_files = self._get_working_tree_files(subdir)
        _untracked = {f for f in self.untracked_files if f.startswith(subdir)}
        _all_files = _index_entries.union(_working_files)

        # add any splunk manifests at the root of the diag
        _index.add([x for x in _all_files if DiagRepo.re_splunk_manifest.search(x)])
        if len(_index.diff('HEAD')) > 0:
            self.logger.info('Add Splunk Manifest Files')
            _index.commit('Add Splunk Manifest Files', author=self.author)

        # add the system app
        self.logger.info("Inspecting etc/system")
        app_index = {_name(x, 2) for x in _index_entries if re.match(rf"{os.path.join(subdir, 'etc', 'system')}", x)}
        for _commit_path in {_name(x, 2) for x in _all_files if re.match(rf"{os.path.join(subdir, 'etc', 'system')}", x)}:
            _commit_unit = os.path.relpath(_commit_path, subdir)
            adds = 0
            dels = 0
            mods = 0

            if _commit_path in app_index:
                commit_msg = f"Modified {_commit_unit}"
            else:
                commit_msg = f"Initial {_commit_unit}"

            for obj in _index.diff(None, _commit_path):
                if obj.deleted_file:
                    _index.remove([obj.a_path])
                    dels += 1
                else:
                    _index.add([obj.b_path])
                    mods += 1

            new_files = sorted([x for x in _all_files if x.startswith(_commit_path) and x in _untracked])

            if new_files:
                self.logger.debug("Adding untracked files %s", new_files)
                _index.add(new_files)
                adds = len(new_files)

            if len(_index.diff('HEAD')) > 0:
                self.logger.info(f"Committing {commit_msg} +{adds} ~{mods} -{dels}")
                self.index.commit(f"{commit_msg} +{adds} ~{mods} -{dels}", author=self.author)

        for tree in DiagRepo._trees:
            # len_t = len(os.path.join(subdir, tree).split(os.sep))
            # _tree_dir = os.path.join(_work, tree)
            self.logger.info("Inspecting %s", tree)
            # check the index to see if this is the first time we've seen this 'unit'
            # build a list of all the 'units' in the index
            # app_index = {_name(x, len_t) for x in _index_entries if x.startswith(os.path.join(subdir, tree)) and os.path.isdir(os.path.join(self.working_dir, _name(x, len_t)))}
            app_index = self.apps_dirs(_index_entries, tree, subdir)
            for _commit_path in self.apps_dirs(_all_files, tree, subdir):
                _commit_unit = os.path.relpath(_commit_path, subdir)
                adds = 0
                dels = 0
                mods = 0

                if _commit_path in app_index:
                    commit_msg = f"Modified {_commit_unit}"
                else:
                    commit_msg = f"Initial {_commit_unit}"

                for obj in _index.diff(None, _commit_path):
                    if obj.deleted_file:
                        _index.remove([obj.a_path])
                        dels += 1
                    else:
                        _index.add([obj.b_path])
                        mods += 1

                new_files = sorted([x for x in _all_files if x.startswith(_commit_path) and x in _untracked])

                if new_files:
                    self.logger.debug("Adding untracked files %s", new_files)
                    _index.add(new_files)
                    adds = len(new_files)

                if len(_index.diff('HEAD')) > 0:
                    self.logger.info(f"Committing {commit_msg} +{adds} ~{mods} -{dels}")
                    self.index.commit(f"{commit_msg} +{adds} ~{mods} -{dels}", author=self.author)

    def do_stuff(self, *args, **kwargs):
        self.logger.info("(not) doing stuff")

