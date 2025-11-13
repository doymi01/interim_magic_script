import json
import logging
import os
import shutil
import sys
import time
from argparse import Namespace
from concurrent.futures import (ProcessPoolExecutor, ThreadPoolExecutor,
                                as_completed)
from datetime import datetime, timedelta
from multiprocessing import (Manager, Process, cpu_count, current_process,
                             get_start_method, set_start_method, Lock)
from typing import TYPE_CHECKING

from ... import common
from ...common import (GLOBAL, baseLoggerConfig, logListenerProcess,
                       logProducerConfig, trace_wrapper)
from .. import constraints, exceptions, utils
from ..classes.splunk_app import SplunkApp

if TYPE_CHECKING:
    from argparse import Namespace
    from multiprocessing import Lock, Queue
    from multiprocessing.synchronize import Lock as LockType


    from ...common import GLOBAL, trace_wrapper

@trace_wrapper()
def init_worker(log_queue, prog, log_level):
    import signal

    from ...common import GLOBAL
    signal.signal(signal.SIGINT, signal.SIG_IGN)

    GLOBAL.prog = prog
    logProducerConfig(log_queue, log_level)
    logger = logging.getLogger(GLOBAL.prog)
    logger.debug("Worker Starting")
    return current_process(), os.getpid()

@trace_wrapper()
def mp_helper(x, args):
    """A wrapper for multiprocessing SplunkApp classes

    Args:
        x (_type_): _description_
        args (_type_): _description_

    Returns:
        _type_: _description_
    """
    import logging
    import os
    import time
    from datetime import timedelta

    from ...common.exceptions import PSCommonBaseError
    from ..classes.splunk_app import SplunkApp

    # logger = logging.getLogger(os.path.join(*x[1], x[0]))
    logger = logging.getLogger(GLOBAL.prog)
    logger.debug("Starting")
    start_t = time.perf_counter()
    try:
        app = SplunkApp(x, args=args)
        _result = app.run()
    except PSCommonBaseError as e:
        # logger.error("Failed: %s", vars(e))
        raise e from e
    except Exception as e:
        logger.debug("Raising exception %s", repr(e))
        raise e from e

    # if set(_result.get('status', [])).intersection({'APP_UNCHANGED', 'APP_DISABLED', 'APP_EXCLUDED'}):
    #     return None

    # for app precedence
    if app.app_name == 'system':
        mod_app_name = '_system'
    else:
        mod_app_name = app.app_name

    if set(args.role).intersection({'indexer', 'idx-peer', 'one', 'cm'}) and not app.user:
        for file, content in app.gdi_stanzas():
            if file in ['props.conf', 'transforms.conf', 'fields.conf', 'segmenters.conf']:
                dest_app = 'A00-CLOUD_MIGRATION_GDI_PROPS'
            elif file in ['inputs.conf']:
                dest_app = 'A00-CLOUD_MIGRATION_GDI_INPUTS'
            elif file in ['indexes.conf']:
                dest_app = 'A00-CLOUD_MIGRATION_GDI_INDEXES'
            else:
                dest_app = 'A00-CLOUD_MIGRATION_GDI_MISC'

            dest_path = os.path.join(args.artifacts, dest_app, 'README', f"{mod_app_name}-{file}")
            os.makedirs(os.path.dirname(dest_path), exist_ok=True)

            with open(os.path.join(args.artifacts, dest_app, 'README', f"{mod_app_name}-{file}"), 'w', encoding='utf-8') as f:
                f.write(content)

        for file, content in app.fwd_stanzas():
            dest_app = 'A00-CLOUD_MIGRATION_EVENT_BREAKERS'
            dest_path = os.path.join(args.artifacts, dest_app, 'README', f"{mod_app_name}-{file}")
            os.makedirs(os.path.dirname(dest_path), exist_ok=True)

            with open(os.path.join(args.artifacts, dest_app, 'README', f"{mod_app_name}-{file}"), 'w', encoding='utf-8') as f:
                f.write(content)

        # globals
        for file, content in app.global_stanzas():
            if file in ['props.conf', 'transforms.conf', 'fields.conf', 'segmenters.conf']:
                dest_app = 'A00-CLOUD_MIGRATION_GDI_PROPS'
            elif file in ['inputs.conf']:
                dest_app = 'A00-CLOUD_MIGRATION_GDI_INPUTS'
            elif file in ['indexes.conf']:
                dest_app = 'A00-CLOUD_MIGRATION_GDI_INDEXES'
            else:
                dest_app = 'A00-CLOUD_MIGRATION_GDI_MISC'

            dest_path = os.path.join(args.artifacts, dest_app, 'README', f"{mod_app_name}-{file}.globals")
            os.makedirs(os.path.dirname(dest_path), exist_ok=True)

            with open(dest_path, 'w', encoding='utf-8') as f:
                f.write(content)

        for file, content in app.index_stanzas():
            dest_app = 'A00-CLOUD_MIGRATION_GDI_INDEXES'

            dest_path = os.path.join(args.artifacts, dest_app, 'README', f"{mod_app_name}-{file}")
            os.makedirs(os.path.dirname(dest_path), exist_ok=True)

            with open(dest_path, 'w', encoding='utf-8') as f:
                f.write(content)
            # logger.warning("%s: %s", file, content)

    if set(args.role).intersection({'searchhead', 'one'}):
        for file, content in app.search_stanzas():
            if file in ['authentication.conf', 'authorize.conf'] and not app.user:
                dest_app = 'A00-CLOUD_MIGRATION_ROLES'
            else:
                continue

            dest_path = os.path.join(args.artifacts, dest_app, 'README', f"{mod_app_name}-{file}")
            os.makedirs(os.path.dirname(dest_path), exist_ok=True)

            with open(os.path.join(args.artifacts, dest_app, 'README', f"{mod_app_name}-{file}"), 'w', encoding='utf-8') as f:
                f.write(content)


        enabled = app.postinstall_savedsearches()
        if enabled:
            dest_path = os.path.join(args.artifacts, 'REST', 'SAVEDSEARCHES', f"{'-'.join(app.path_from_etc.split(os.sep))}-enable_saved.sh")
            os.makedirs(os.path.dirname(dest_path), exist_ok=True)
            header = ["#!/bin/bash",
                      "TARGET=127.0.0.1:8089",
                      "SLEEP=1",
                      "echo -n Username: ",
                      "read STACK_USERNAME",
                      "echo -n Password: ",
                      "read -r -s STACK_PASSWORD",
                      ""
            ]
            with open(dest_path, 'w', encoding='utf-8') as f:
                f.write("\n".join(header))
                f.write("\nsleep ${SLEEP}\n".join(enabled))

        dma = app.postinstall_dma()
        if dma:
            dest_path = os.path.join(args.artifacts, 'REST', 'DMA', f"{'-'.join(app.path_from_etc.split(os.sep))}-enable_dma.sh")
            os.makedirs(os.path.dirname(dest_path), exist_ok=True)
            header = ["#!/bin/bash",
                      "TARGET=127.0.0.1:8089",
                      "SLEEP=1",
                      "echo -n Username: ",
                      "read STACK_USERNAME",
                      "echo -n Password: ",
                      "read -r -s STACK_PASSWORD",
                      ""
            ]
            with open(dest_path, 'w', encoding='utf-8') as f:
                f.write("\n".join(header)) 
                f.write("\nsleep ${SLEEP}\n".join(dma))

    delta_t = timedelta(seconds=time.perf_counter() - start_t)
    logger.info("%s Completed in %s", app.path_from_etc, delta_t)

    # create the docs for this app
    # sphinx_path = os.path.join(args.artifacts, 'MAGIC', app.path_from_etc + '.rst')
    # os.makedirs(os.path.dirname(sphinx_path), exist_ok=True)
    # with open(sphinx_path, 'w') as f:
    #     f.write(app.sphinx())

    return _result

@trace_wrapper()  # noqa: F405
def main(args: 'Namespace', work_queue: 'Queue', log_queue: 'Queue', lock: 'LockType'):
    logger = logging.getLogger(GLOBAL.prog)  # noqa: F405
    logger.debug(args)

    start_t = time.perf_counter()

    logger.info("Searching diag for apps...")
    logger.info("Checking Splunkbase...")
    logger.info("This takes longer at the top of the hour...")
    logger.info("If it crashes here just run it again...")
    _apps, args.etc = utils.discover_apps(args.src, args.include)

    apps_list = [ a for a in _apps if a[1][0] != 'users' and a[0] != 'system']
    user_list = [ a for a in _apps if a[1][0] == 'users' and a[0] != 'system']
    system = [ a for a in _apps if a[0] == 'system' ]

    try:
        with ProcessPoolExecutor(
            max_workers = args.processes,
            initializer = init_worker,
            initargs = (log_queue, GLOBAL.prog, args.log_level)
        ) as pool:            
            _results = {
                'summary': {
                },
                'args': vars(args),
                'results': [],
            }
            for i, j in [(apps_list, 'apps'), (user_list, 'user apps'), (system, 'system')]:
                logger.info("Processing %s %s...", len(i), j)

                completed = 0
                success = 0
                disabled = 0
                excluded = 0
                errors = 0

                futures_data = {pool.submit(mp_helper, x, args):(x, args) for x in i}
                logger.debug(futures_data)

                while completed < len(i):
                    for future in as_completed(futures_data):
                        logger.debug(future)
                        try:
                            result = future.result()
                            status = result.get('magic_status', [])
                            if 'APP_DISABLED' in status:
                                disabled += 1
                                logger.debug(future.result())
                            elif 'APP_EXCLUDED' in status:
                                excluded += 1
                                logger.debug(future.result())
                            else:
                                success += 1
                                logger.debug(future.result())

                            _results['results'].append(result)

                        # except exceptions.AppDisabledError as e:
                        #     disabled += 1
                        #     _results['results'].append(repr(future.exception()))
                        #     logger.warning(e.msg)

                        # except exceptions.AppExcludedError as e:
                        #     excluded += 1
                        #     _results['results'].append(repr(future.exception()))
                        #     logger.warning(e.msg)

                        except Exception as e:
                            data = futures_data[future][0]
                            app_name = data[0]
                            version = data[2].get("version")
                            flavor = data[2].get("flavor")
                            category = data[2].get("category")
                            details = data[2].get("details")
                            rel_path = os.path.join(*data[1], app_name)
                            user = data[1][0] == "users"
                            logger.error("APP app=%s, flavor=%s, category=%s, rel_path=%s, exception=%s", app_name, flavor, category, rel_path, str(future.exception()), exc_info=True)
                            errors += 1
                            _results['results'].append({'name': app_name, 
                                                        'flavor': flavor,
                                                        'category': category,
                                                        'details': details,
                                                        'user': user,
                                                        'rel_path': rel_path,
                                                        'version': version,
                                                        'magic_status': 'EXCEPTION',
                                                        'result': str(future.exception())})

                        finally:
                            completed += 1
                            futures_data.pop(future)
                            logger.info("Processed %s of %s, Success=%s, Errors=%s, Disabled=%s, Excluded=%s", completed, len(i), success, errors, disabled, excluded)
                            
                _results['summary'][j] = {'total': completed, 'success': success, 'excluded': excluded, 'disabled': disabled, 'errors': errors}

    except Exception as e:
        logger.error("Unhandled Exception")
        logger.error(e)
        pool.shutdown(True, cancel_futures=True)
        raise SystemExit() from e

    logger.info("Completed %s apps and %s user apps in %s", len(apps_list), len(user_list), timedelta(seconds=time.perf_counter() - start_t))

    dest_path = os.path.join(args.artifacts, "-".join([args.diag['host'], 'results.json']))
    os.makedirs(os.path.dirname(dest_path), exist_ok=True)

    # apps = sorted(_results.get('results', []), key=lambda x: x.get('name'))
    # _results.update({'results': apps})
    
    with open(dest_path, 'w', encoding='utf-8') as f:
        json.dump(_results, f, indent=2)
    
    if set(args.role).intersection({'indexer', 'idx-peer', 'one', 'cm'}):
        from ...magic_script._cli import make_gdi, make_indexes

        make_indexes.main(os.path.join(args.artifacts, 'A00-CLOUD_MIGRATION_GDI_INDEXES'), 
                          artifact_path=args.artifacts, 
                          sphinx_path=os.path.join(args.artifacts, 'MAGIC', 'appendices'),
                          host=args.diag['host'])
        make_gdi.main(os.path.join(args.artifacts, 'A00-CLOUD_MIGRATION_GDI_PROPS'))
        make_gdi.main(os.path.join(args.artifacts, 'A00-CLOUD_MIGRATION_EVENT_BREAKERS'))

    if set(args.role).intersection({'searchhead', 'one', 'deployer'}):
        from ...magic_script._cli import make_auth
        make_auth.main(os.path.join(args.artifacts, 'A00-CLOUD_MIGRATION_ROLES'))


    from ...magic_script._cli import make_reports
    make_reports.main(_results, os.path.join(args.artifacts, 'REPORTS'))

    from ...magic_script._cli import make_splunkbase_acs
    make_splunkbase_acs.main(_results, os.path.join(args.artifacts, "ACS_CLI", "SPLUNKBASE"))

    return dest_path

def cli():
    import argparse
    set_start_method("spawn", force=True)

    _cli = argparse.ArgumentParser(description='Use to process a customer-provided diag for migration to Splunk Cloud')
    # common and required
    _cli.add_argument('src', metavar='DIAG_DIR', help='Path to the diag. Defaults to the current directory.', nargs='?', default=os.getcwd())
    _cli.add_argument('-r', '--role', choices=['indexer', 'idx-peer', 'searchhead', 'deployer', 'cm', 'one'], help='The role of the server this diag came from', action='append')
    _cli.add_argument('-V', '--version', help='returns the installed version', action='version', version=f'{_cli.prog} {GLOBAL.__version__}')
    _cli.add_argument('--classic', help='if the target is a classic (not Victoria) stack', action='store_true')
    # logging
    _cli.add_argument('-l', '--log_level', help='set the log level', choices=list(logging._nameToLevel.keys()), default=logging.INFO)
    _cli.add_argument('-f', '--log_dir', help='set the log file')
    _cli.add_argument('-v', '--verbose', help='increase the verbosity of logging', action='store_true')
    _cli.add_argument('-d', '--debug', help='sets debug logging', action='store_true')
    # opposite "no" type parameters (e.g. --no-appinspect)
    _cli.add_argument('--appinspect', dest='appinspect', help='Vet the apps with appinspect', action=argparse.BooleanOptionalAction, default=True)
    _cli.add_argument('--fix', help="Use MAGIC to fix these apps", action=argparse.BooleanOptionalAction, default=True)
    _cli.add_argument('--package', help='Create tar files', action=argparse.BooleanOptionalAction, default=True)
    _cli.add_argument('--sort', help=argparse.SUPPRESS, action=argparse.BooleanOptionalAction, default=True)
    # parameters for tweaking the behavior and output
    _cli.add_argument('--keep-sched', help="app locals will contain enabled searches. Special use cases only", action='store_true')
    _cli.add_argument('--keep-dma', help="app locals will contain enabled DMA. Special use cases only", action='store_true')
    _cli.add_argument('--assume-valid', help="override the logic to validate the diag name", action='store_true')
    _cli.add_argument('--processes', '-p', help=argparse.SUPPRESS, type=int, default=cpu_count())
    _cli.add_argument('--include', help=argparse.SUPPRESS, action='append')

    args = _cli.parse_args()

    # argument post-processing

    if args.debug:
          args.log_level = logging.DEBUG

    if not args.role and not args.include:
        _cli.print_help()
        return 'You must specify either --role or --include'
    elif not args.include:
        _include = []
        _roles = set(args.role)
        if {'one', 'all'}.intersection(_roles):
            _include = ['apps', 'system', 'peer-apps', 'deployment-apps', 'users']
        if {'deployer'}.intersection(_roles):
            _include.extend(['shcluster-apps'])
        if {'cm'}.intersection(_roles):
            _include.extend(['master-apps', 'manager-apps'])
        if {'indexer'}.intersection(_roles):
            _include.extend(['apps', 'system'])
        if {'idx-peer'}.intersection(_roles):
            _include.extend(['apps', 'slave-apps', 'peer-apps', 'system'])
        if {'searchhead'}.intersection(_roles):
            _include.extend(['apps', 'system', 'users'])
        args.include = list(set(_include))

    args.src=os.path.abspath(args.src.rstrip(os.sep))
    args.start_time = datetime.today().isoformat(sep='T', timespec='seconds').replace(':','-')
    args.artifacts = os.path.join(args.src, 'artifacts', args.start_time)

    if not args.log_dir:
        args.log_dir = args.artifacts

    if args.appinspect:
        args.package = True

    GLOBAL.prog = _cli.prog

    if not args.assume_valid:
        try:
            args.diag = utils.validate_diag(args.src)
        except exceptions.InvalidDiagError as e:
            _cli.print_help()
            return e
    else:
        args.diag = {'host': os.path.basename(args.src), 'date': '0000-00-00', 'time': '00-00-00'}
    try:
        # prepare for multiprocessing logging
        manager = Manager()
        work_queue = manager.Queue()
        log_queue = manager.Queue()
        lock = manager.Lock()

        # start the logging process
        log_listener = Process(group=None, target=logListenerProcess, name="LogListener", args=(log_queue, GLOBAL.prog, args.log_level, args.log_dir, args.verbose))
        log_listener.start()
        # the following lets the process initialize before proceeding to keep the log timestamps in order
        log_listener.join(timeout=0.1)
        assert log_listener.is_alive()

        logProducerConfig(log_queue, args.log_level)
        # baseLoggerConfig(log_level=args.log_level, log_dir=args.log_dir, verbose=args.verbose)

        logger = logging.getLogger(GLOBAL.prog)
        logger.info("%s Version: %s", GLOBAL.prog, GLOBAL.__version__)
        logger.info("Python: %s", GLOBAL.__python__)
        logger.info("Platform: %s", GLOBAL.__platform__)
        logger.info("Start Method: %s", get_start_method())
        logger.info("CPU Count: %s", cpu_count())
        logger.info("Total Memory: %s", GLOBAL.__mem_total)
        logger.info("Available Memory: %s", GLOBAL.__mem_avail)

        result = main(args, work_queue, log_queue, lock)

    except Exception as e:
        logger.debug(e, stack_info=True, exc_info=True)
        logger.error(e)
        result = None

    finally:
        log_queue.put(None)
        log_listener.join()
        manager.shutdown()

    return result

if __name__ == "__main__":
        import sys
        sys.exit(cli())