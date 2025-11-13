import sys
import logging
import os
from .. import trace_wrapper, LOGGER, add_default_arguments_and_parse
from ._factory import ConfFactory
from . import *
from .classes._splunk_app import BaseApp

@trace_wrapper()
def main(args):

    for t_name, t_len in [(os.path.join(args.src, x), y) for x,y in app_trees]:
        if not os.path.isdir(t_name): continue
        if os.path.basename(t_name) == 'system':
            pass
        elif os.path.basename(t_name) == 'users':
            pass
        else:
            # this is the top of the app dirs
            for app_name, app_path, full_path in [(an, os.path.relpath(os.path.join(t_name, an), args.src), os.path.join(t_name, an)) for an in os.listdir(t_name) if os.path.isdir(os.path.join(t_name, an))]:
                if {'excluded','.ignore'}.intersection(set(os.listdir(full_path))):
                    logger.warning(f'{app_name} has been excluded')
                    continue
                app = BaseApp(app_name, full_path)
                logger = logging.getLogger(app.name)
                if app.disabled:
                    _msg = f'App {app.name} {app.version} is disabled'
                    app.warnings.update({_msg})
                    logger.warning(_msg)
                    continue
                else:
                    app.load()

                app._fix_for_cloud()
                # print(app.name)
                # print(app.info)
                # print(app.warnings)
                # print('savedsearches.conf' in app.confs)
                # print(app.app.merged_str)
                # print(app.app.default_str)
                # print(app.app.local_str)
                print(app.version)
                for name, conf in app.confs.items():
                    print(conf.__class__)
                    print(conf.process())
                    print(conf.global_str)
                
                
                for _msg in app.info:
                    logger.info(_msg)
                        # print(x.default_str)
    #             for root, dirs, files in os.walk(full_path):
    #                 for name, f_path in [(file, os.path.join(root, file)) for file in files]:
    #                     print(name, f_path)
    #                     x = ConfFactory().create_conf(name, f_path).load()
    # # x.load()
    #                     if x:
    #                         print(x.default_str)
    #                         print(x.local_str)
    #                         print(x.merged_str)

@trace_wrapper()
def cli():
    import argparse
    from .. import baseLoggerConfig

    _cli = argparse.ArgumentParser(description="The Magic Script")
    _cli.add_argument('src', metavar='SOURCE')
    args = add_default_arguments_and_parse(_cli)

    baseLoggerConfig(log_level=args.log_level, prog=_cli.prog, log_dir=args.log_dir, verbose=args.verbose)
    
    logger = logging.getLogger(_cli.prog)

    return main(args)
