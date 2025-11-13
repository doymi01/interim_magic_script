import argparse  # noqa: F401
import csv  # noqa: F401
import json  # noqa: F401
import logging
import os  # noqa: F401
import time  # noqa: F401
from datetime import datetime, timedelta  # noqa: F401
from pathlib import Path  # noqa: F401
from typing import TYPE_CHECKING, Any, Dict, List, Union  # noqa: F401

from doyles_sdk.cli.apps._base_app import DoyleApp

from magic_script._classes import discover_apps
from magic_script._utilities import MagicUtil
from magic_script.factories import app_factory

from . import register_cmd

if TYPE_CHECKING:
    logger: logging.Logger  # just for type checkers

# if you need an API session to a Splunk instance
# or any access that requires retry and connection pooling
# uncomment the following lines

# from doyles_sdk._wrappers import SplunkSession

# _token = None
# session = SplunkSession(token=_token)


@register_cmd
class ProcessShApp(DoyleApp):
    """
    Process a Splunk diag from a Search Head
    """

    command_name = "process_sh"
    mp_safe = True  # Allow multiprocessing
    thread_safe = False  # Allow threads

    @classmethod
    def add_arguments(cls, parser):
        # common and required
        parser.set_defaults(prog=cls.command_name)
        parser.set_defaults(write_inventory=True)
        parser.set_defaults(app_mapping=True)
        parser.add_argument(
            "src",
            metavar="DIAG_DIR",
            help="Path to the diag. Defaults to the current directory.",
            nargs="?",
            default=os.getcwd(),
        )
        parser.add_argument(
            "dst",
            metavar="DEST_DIR",
            help="Path to output the results",
        )
        parser.add_argument(
            "-r",
            "--role",
            choices=["indexer", "idx-peer", "searchhead", "deployer", "cm", "one"],
            help="The role of the server this diag came from",
            action="append",
        )
        parser.add_argument(
            "--classic",
            help="if the target is a classic (not Victoria) stack",
            action="store_true",
        )

        # user mappings
        parser.add_argument(
            "--user-mapping-file",
            help="CSV file with the mapping of current owner to new owner",
        )
        parser.add_argument(
            "--user-mapping-key-field",
            help="The name of the column with the original owner values",
            default="old_value",
        )
        parser.add_argument(
            "--user-mapping-value-field",
            help="The name of the column with the new owner values",
            default="new_value",
        )

        # app mappings
        parser.add_argument(
            "--app-mapping-file",
            help="CSV file with the mapping of current app name to new app name",
        )
        parser.add_argument(
            "--app-mapping-key-field",
            help="The name of the column with the original app values",
            default="old_value",
        )
        parser.add_argument(
            "--app-mapping-value-field",
            help="The name of the column with the new app values",
            default="new_value",
        )

        # opposite "no" type parameters (e.g. --no-appinspect)
        parser.add_argument(
            "--no-inventory", dest="write_inventory", action="store_false"
        )
        parser.add_argument("--no-mapping", dest="app_mapping", action="store_false")
        parser.add_argument(
            "--appinspect",
            dest="appinspect",
            help="Vet the apps with appinspect",
            action=argparse.BooleanOptionalAction,
            default=True,
        )
        parser.add_argument(
            "--fix",
            help="Use MAGIC to fix these apps",
            action=argparse.BooleanOptionalAction,
            default=True,
        )
        parser.add_argument(
            "--package",
            help="Create tar files",
            action=argparse.BooleanOptionalAction,
            default=True,
        )
        parser.add_argument(
            "--sort",
            help=argparse.SUPPRESS,
            action=argparse.BooleanOptionalAction,
            default=True,
        )

        # parameters for tweaking the behavior and output
        parser.add_argument(
            "--keep-sched",
            help="app locals will contain enabled searches. Special use cases only",
            action="store_true",
        )
        parser.add_argument(
            "--keep-dma",
            help="app locals will contain enabled DMA. Special use cases only",
            action="store_true",
        )
        parser.add_argument(
            "--assume-valid",
            help="override the logic to validate the diag name",
            action="store_true",
        )
        parser.add_argument(
            "--processes",
            "-p",
            help=argparse.SUPPRESS,
            type=int,
            default=cls.__cpu_count__,
        )
        parser.add_argument("--include", help=argparse.SUPPRESS, action="append")

    def args_post_process(self, parser):
        if not self.args.role and not self.args.include:
            parser.print_help()
            raise SystemExit("You must specify either --role or --include")
        elif not self.args.include:
            _include = []
            _roles = set(self.args.role)
            if {"one", "all"}.intersection(_roles):
                _include = ["apps", "system", "peer-apps", "deployment-apps", "users"]
            if {"deployer"}.intersection(_roles):
                _include.extend(["shcluster-apps"])
            if {"cm"}.intersection(_roles):
                _include.extend(["master-apps", "manager-apps"])
            if {"indexer"}.intersection(_roles):
                _include.extend(["apps", "system"])
            if {"idx-peer"}.intersection(_roles):
                _include.extend(["apps", "slave-apps", "peer-apps", "system"])
            if {"searchhead"}.intersection(_roles):
                _include.extend(["apps", "system", "users"])
            self.args.include = list(set(_include))

        self.args.src = os.path.abspath(self.args.src.rstrip(os.sep))
        self.args.start_time = (
            datetime.today().isoformat(sep="T", timespec="seconds").replace(":", "-")
        )
        self.args.artifacts = Path(self.args.src) / "artifacts" / self.args.start_time

        if not self.args.log_dir:
            self.args.log_dir = self.args.artifacts

        if self.args.appinspect:
            self.args.package = True

        # global_program_name_var.set(parser.prog)
        diag_name = Path(self.args.src).name
        if not self.args.assume_valid:
            self.args.diag = MagicUtil.extract_diag_info(diag_name)
            if self.args.diag is None:
                parser.print_help()
                raise SystemExit("Invalid diag path provided") from None
        else:
            self.args.diag = {
                "host": diag_name,
                "date": "0000-00-00",
                "time": "00-00-00",
            }

    def _worker_exception_handler(self, future, exc, item):
        app_name, data, output_path = item
        # self.logger.error("Error processing %s: %s", app_name, exc)

    def _system_default_confs(self, path: Union[str, os.PathLike, None] = None) -> list:
        path = path or Path(self.args.src) / "etc" / "system" / "README"
        return [
            x.replace(".spec", "") for x in os.listdir(path) if x.endswith(".conf.spec")
        ]

    def flatten_to_csv(self, item: dict, path: Path):
        pass

    def write_json(self, item: dict, path: Path):
        os.makedirs(path.parent, exist_ok=True)
        with open(path, "w") as f:
            json.dump(item, f, indent=4)

    def result_hook(self, result, item):
        return super().result_hook(result, item)

    def run(self):
        _start_time = time.perf_counter()
        args = self.args
        # '/opt/work/customers/wellsfargo/diags/diag-hpcs-sicp0228.wellsfargo.net-2025-05-28_12-29-22'
        apps = discover_apps(self.args.src)

        if args.write_inventory:
            self.write_json(
                apps,
                args.artifacts
                / f"{args.diag.get('short_host', args.diag['host'])}-inventory.json",
            )

        if args.app_mapping:
            self.flatten_to_csv(
                apps,
                args.artifacts
                / f"{args.diag.get('short_host', args.diag['host'])}-app_mapping.csv",
            )

        # run time assertions for validation
        try:
            assert apps.get("system", {}).get("system") is not None
        except AssertionError:
            raise SystemExit(
                "The diag provided is missing the etc/system app which is required for processing"
            ) from None

        results = (
            self.run_with_workers(
                self.do_magic,
                [(k, v, self.args.dst) for k, v in apps["apps"].items()],
                max_workers=self.args.processes,
                exception_handler=self._worker_exception_handler,
            )
            or []
        )

        _runtime = time.perf_counter() - _start_time

        # print(set(apps["system"].keys()) - set([x[0] for x in results]))
        if len(results) == len(apps["apps"]):
            log = self.logger.notice
        else:
            log = self.logger.error

        log(
            "Processed %d of %d apps in: %s",
            len(results),
            len(apps["apps"]),
            timedelta(seconds=_runtime),
        )

    @staticmethod
    def do_magic(item):
        """Main processing logic"""

        debug = logger.getChild("do_magic")
        app_name, data, output_path = item
        result = {"app_name": app_name}
        logger.notice(
            "Processing %s with %d users", app_name, len(data.get("users", []))
        )

        app = app_factory(app_name=app_name, variant=data["variant"])
        try:
            app.load_app(
                app_name=app_name, root_path=data["path"], user_list=data["users"]
            )
        except Exception as e:
            logger.error(e)
            result["result"] = e

        return result


# The following is required boilerplate
# DO NOT MODIFY
def cli():
    app = ProcessShApp()
    try:
        app.run()
    finally:
        app.shutdown_logging()


if __name__ == "__main__":
    import sys

    sys.exit(cli())
