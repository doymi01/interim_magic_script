import argparse  # noqa: F401
from collections.abc import Callable
import csv  # noqa: F401
import json  # noqa: F401
import logging
import os  # noqa: F401
import re
import shutil
import tarfile
import time  # noqa: F401
from datetime import datetime, timedelta  # noqa: F401
from pathlib import Path  # noqa: F401
from typing import TYPE_CHECKING, Any, Dict, List, Union, Optional  # noqa: F401

from doyles_sdk.cli.apps._base_app import DoyleApp
from magic_script._utilities import MagicUtil

from . import register_cmd

if TYPE_CHECKING:
    logger: logging.Logger  # just for type checkers

logger = logging.getLogger(__name__)

# if you need an API session to a Splunk instance
# or any access that requires retry and connection pooling
# uncomment the following lines

# from doyles_sdk._wrappers import SplunkSession

# _token = None
# session = SplunkSession(token=_token)
#
GITIGNORE = ["*/artifacts/**", "/extract_logs/**", "/magic_logs/**"]

SKIP_WORKTREE = ["**/.ignore", "**/excluded"]

ASSUME_UNCHANGED = ["*.so", "*.dll", "*.png", "*.jp[e]?g"]

APPS_DIRS = [
    (
        "etc",
        "apps",
    ),
]

PEER_DIRS = [
    (
        "etc",
        "slave-apps",
    ),
    (
        "etc",
        "peer-apps",
    ),
]

MANAGER_DIRS = [
    (
        "etc",
        "master-apps",
    ),
    (
        "etc",
        "manager-apps",
    ),
]

SHC_APPS_DIRS = [
    ("etc", "shcluster", "apps"),
]

SHC_USERS_DIRS = [
    ("etc", "shcluster", "users"),
]

USER_DIRS = [
    (
        "etc",
        "users",
    ),
]

SYSTEM_DIRS = [
    (
        "etc",
        "system",
    ),
]

ALL_APPS_DIRS = APPS_DIRS + PEER_DIRS + MANAGER_DIRS + SHC_APPS_DIRS
ALL_USER_DIRS = USER_DIRS + SHC_USERS_DIRS

ETC_DIRS = []
for _dirs in [
    SYSTEM_DIRS,
    PEER_DIRS,
    APPS_DIRS,
    USER_DIRS,
    MANAGER_DIRS,
    SHC_APPS_DIRS,
    SHC_USERS_DIRS,
]:
    ETC_DIRS.extend(_dirs)

bad_patterns = [
    r"^etc\/users\/int_[a-z0-9]{11}\/",
    r"^etc\/users\/[^\/]+\/[^\/]+\/(metadata|default|history)",
    r"^etc\/users\/[^\/]+\/[^\/]+\/local/ui-(prefs|tour)\.conf",
    r"^etc\/users\/[^\/]+\/user-prefs\/",
    r"^etc\/(apps|deployment-apps|slave-apps|master-apps|peer-apps|manager_apps)\.",
    r"^etc\/(apps|deployment-apps|slave-apps|master-apps|peer-apps|manager_apps)\/[^\/]+\/(local|default)\.",
    r"^etc\/shcluster\/users\/",
    r"^etc\/apps\/(apps|default|local|metadata|lookups|bin|appserver|static)\/",
    r"^etc\/apps\/SplunkEnterpriseSecuritySuite\/(install|samples)\/",
    r"__pycache__",
    r"\.py[co]$",
    r"\/\.git",
    r"\.tmp$",
    r"\.sw.$",
    r"\/\._",
    r"\/\.DS_Store$",
    r"\/__MACOSX",
    r"\/\.(so\.\d|dll)$",
    r"\/lookups\/.*\.index\/",
    r"\/lookups\/lookup_file_backups\/",
    r"\/viewstates.conf$",
    r"(\.spl|\.zip|\.tgz|\.tar(\.gz)?)$",
    r"\/Splunk_SA_Scientific_Python_[^\/]+\/bin",
    r"\/all_date_patch_props\/",
    r"\/upgrade_readiness_app\/",
    r"\/splunk_instrumentation\/",
    r"\/splunk_monitoring_console\/",
    r"\/dmc\/",
    r"\/dynamic-data-self-storage-app\/",
    r"\/scsaudit\/",
    r"\/splunk_instance_monitoring\/",
    r"\/splunkclouduf\/",
    r"\/splunk_health_assistant_addon\/",
    r"\/python_upgrade_readiness_app\/",
    r"\/scma\/",
    r"\/framework\/",
    r"\/learned\/",
    r"\/cloud_administration\/",
    r"\/search_artifacts_helper\/",
    r"\/tos\/",
    r"\/introspection_generator_addon\/",
    r"\/appsbrowser\/",
    r"\/journald_input\/",
    r"\/legacy\/",
    r"\/sample_app\/",
    r"\/splunk_archiver\/",
    r"\/splunk_assist\/",
    r"\/splunk_management_console\/",
    r"\/splunk_datapreview\/",
    r"\/splunk_gdi\/",
    r"\/splunk_internal_metrics\/",
    r"\/splunk_rapid_diag\/",
    r"\/splunk_secure_gateway\/",
    r"\/SplunkForwarder\/",
    r"\/SplunkLightForwarder\/",
    r"\/SplunkDeploymentServerConfig\/",
    r"\/prometheus\/",
    r"\/075-cloud",
    r"\/100-cloud",
    r"\/\d\d\d-whisper",
    r"\/100-s2",
    r"\/splunk_essentials",
    r"\/splunk_product_",
    r"\/splunk-rolling-upgrade",
    r"\/splunk-visual-exporter\/bin\/native\/",
]

rename_patterns = [
    "search",
    "launcher",
    "alert_logevent",
    "alert_webhook",
    "appsbrowser",
]

rename_apps = "|".join(rename_patterns)


@register_cmd
class ExtractDiagApp(DoyleApp):
    command_name = "extract_diag"
    mp_safe = False  # Allow multiprocessing
    thread_safe = False  # Allow threads

    re_bad_files = re.compile("|".join(bad_patterns))
    re_splunk_manifest = re.compile(r"splunk(?:cloud)?-.*-manifest")
    re_etc_dirs = re.compile("|".join([x + os.sep for x in map(os.sep.join, ETC_DIRS)]))

    local_str = r"/\1_{token}/local/"
    re_rename_local = re.compile(rf"\/({rename_apps})\/local\/")

    lookups_str = r"/\1_{token}/lookups/"
    re_rename_lookups = re.compile(rf"\/({rename_apps})\/lookups\/(?!geo_)")

    meta_str = r"/\1_{token}/metadata/local.meta"
    re_rename_meta = re.compile(rf"\/({rename_apps})\/metadata/local.meta")

    private_str = r"/\1_{token}/"
    re_private_rename = re.compile(r"\/({pattern})\/")

    @classmethod
    def add_arguments(cls, parser):
        parser.add_argument("src_tar", metavar="SRC_TARFILE")
        parser.add_argument("dest_dir", metavar="DEST_DIR")
        parser.add_argument("--long-host", action="store_true")
        parser.add_argument("--preserve-default-names", action="store_true")
        parser.add_argument(
            "--prefix", help="The prefix you want added to apps that match pattern"
        )
        parser.add_argument(
            "--suffix", help="The suffix you want added to apps that match pattern"
        )
        parser.add_argument(
            "--pattern",
            metavar="VALID_REGEX",
            help="The REXEX pattern that will match the app names you want prefixed",
        )

    @classmethod
    def args_post_process(cls, parser):
        """
        # Validate or transform parsed args.

        **Example:**
            if parser.my_option and not valid(parser.my_option):
                raise ValueError("Invalid option")
        """
        pass

    def _filter(self, member, _token):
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

        logger = self.logger.getChild("_filter")
        if logger.isEnabledFor(logging.DEBUG):
            logger.debug("Prefix: %s", self.args.prefix)
            logger.debug("Suffix: %s", self.args.prefix)
            logger.debug("Rename Pattern: %s", str(self.args.pattern))

        member.name = os.path.relpath(member.name, member.name.split(os.sep)[0])
        if logger.isEnabledFor(logging.DEBUG):
            logger.debug("Original Name: %s", member.name)

        if not self.re_etc_dirs.search(member.name):
            if not self.re_splunk_manifest.search(member.name):
                if logger.isEnabledFor(logging.DEBUG):
                    logger.debug("File Excluded: %s", member.name)
                return None

        if ExtractDiagApp.re_bad_files.search(member.name):
            if logger.isEnabledFor(logging.DEBUG):
                logger.debug("File Excluded: %s", member.name)
            return None

        if member.size == 0:
            if logger.isEnabledFor(logging.DEBUG):
                logger.debug("File Excluded: %s", member.name)
            return None

        logger.info(f"{member.name} is ALLOWED")

        if member.isreg():
            if logger.isEnabledFor(logging.DEBUG):
                logger.debug(f"{member.name} is file")
            if not self.args.preserve_default_names:
                member.name = ExtractDiagApp.re_rename_local.sub(
                    ExtractDiagApp.local_str.format(token=_token), member.name
                )
                member.name = ExtractDiagApp.re_rename_lookups.sub(
                    ExtractDiagApp.lookups_str.format(token=_token), member.name
                )
                member.name = ExtractDiagApp.re_rename_meta.sub(
                    ExtractDiagApp.meta_str.format(token=_token), member.name
                )
            if self.args.pattern is not None:
                pattern = "|".join(self.args.pattern)
                if logger.isEnabledFor(logging.DEBUG):
                    logger.debug(pattern)
                member.name = re.sub(
                    rf"\/({pattern})\/",
                    ExtractDiagApp.private_str.format(token=_token),
                    member.name,
                )
            member.mode = 0o0600
            return member

        elif member.isdir():
            if logger.isEnabledFor(logging.DEBUG):
                logger.debug(f"{member.name} is DIR")
            member.mode = 0o0700
            return member

    @staticmethod
    def do_example_task(arg):
        """
        Example do_* method demonstrating concurrency support.

        logger is automatically injected to all do_* methods

        """
        time.sleep(0.5)
        logger.notice(f"Running task with {arg}")  # noqa: F821  # pyright: ignore[reportAttributeAccessIssue]

    @staticmethod
    def do_extract_diag(item: tuple[argparse.Namespace, Optional[Callable]]):
        # args: argparse.Namespace, filter: Optional[Callable] = None
        args, filter = item

        with tarfile.open(args.src_tar) as tar:
            if entry := tar.next():
                src_diag: str = entry.name.split(os.sep)[0]
            else:
                raise ValueError

            try:
                if result := MagicUtil.validate_diag(src_diag):
                    diag, host, date, time = result
                else:
                    raise ValueError
                # re_diag_name.match(src_diag).groups()
                short_host = host.split(".")[0]
                if args.suffix is None:
                    _token = short_host
                else:
                    _token = args.suffix

                if args.pattern is not None:
                    _rename_pattern = args.pattern

                if not args.long_host:
                    # shorten hostname
                    host = short_host
                host = host.lower()
            except (AttributeError, ValueError):
                logger.error(
                    f"{args.src_tar} does not contain a valid Splunk diag {src_diag}"
                )
                return f"{args.src_tar} does not contain a valid Splunk diag {src_diag}"

            # normalize the diag name by replacing the date and time with zeros
            # self.diag_dir = SplunkDiag.re_date_time_pattern.sub('0000-00-00_00-00-00', self.diag)
            diag_name = f"magic-{host}-0000-00-00_00-00-00"
            diag_dir = os.path.join(args.dest_dir, diag_name)
            logger.notice(  # pyright: ignore[reportAttributeAccessIssue]
                "Extracting: %s from %s to %s",
                src_diag,
                args.src_tar,
                diag_dir,
            )
            if logger.isEnabledFor(logging.DEBUG):
                logger.debug("Creating Dir: %s", diag_dir)
            os.makedirs(diag_dir, exist_ok=True)

            # remove all the files from the working dir
            # so deletes can be detected as well
            if os.path.isdir(os.path.join(diag_dir, "etc")):
                if logger.isEnabledFor(logging.DEBUG):
                    logger.debug("Removing Existing: %s", os.path.join(diag_dir, "etc"))
                shutil.rmtree(os.path.join(diag_dir, "etc"))

            def wrapped_filter(member, path) -> Callable:
                if filter:
                    return filter(member, _token)
                else:
                    return member

            # extract the files from the tar to the normalized directory name
            # for member in tar.getmembers():
            #     tar.extract(member, diag_dir, filter=wrapped_filter)  # pyright: ignore[reportArgumentType]

            tar.extractall(diag_dir, filter=wrapped_filter)  # pyright: ignore[reportArgumentType]

    def run(self):
        args_list = [
            (
                self.args,
                self._filter,
            )
        ]
        self.run_with_workers(self.do_extract_diag, args_list)


# The following is required boilerplate
# DO NOT MODIFY
def cli():
    app = ExtractDiagApp()
    try:
        app.run()
    finally:
        app.shutdown_logging()


if __name__ == "__main__":
    import sys

    sys.exit(cli())
