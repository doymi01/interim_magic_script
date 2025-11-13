import logging
import os
import sys
from datetime import datetime
from multiprocessing import cpu_count, get_start_method, set_start_method

from ...common import GLOBAL, baseLoggerConfig, add_default_arguments_and_parse
from ...common.wrappers import trace_wrapper
from ....adapters import SplunkConfParser
from ...magic_script.utils import write_conf


##################################################
# MAKE GDI APP (ONLY FOR WHOLE DIAG)
##################################################
@trace_wrapper()
def main(src_path):
    
    try:
        src = os.path.abspath(os.path.join(src_path, 'README'))
        dest = os.path.abspath(os.path.join(src_path, 'default'))

        gdi_app = os.path.basename(src_path)
        
        dest_confs = ["fields.conf", "inputs.conf", "props.conf", "transforms.conf", "segmenters.conf"]

        for dest_conf in dest_confs:
            gbl_conf = SplunkConfParser()
            # collect all the defaults into the default section so they apply to the rest of the stanzas loaded later
            for file in sorted([ x for x in os.listdir(src) if x.endswith(dest_conf + ".globals")], reverse=False):
                _tmp = SplunkConfParser()
                _tmp.load(os.path.join(src, file))
                gbl_conf.read_dict(_tmp)

            # load each file on top and the defaults will be applied if there are no specific settings
            gdi_conf = SplunkConfParser(defaults=dict(gbl_conf).get('global_defaults'))
            for file in sorted([ x for x in os.listdir(src) if x.endswith(dest_conf)], reverse=True):
                _tmp = SplunkConfParser()
                _tmp.load(os.path.join(src, file))
                gdi_conf.read_dict(_tmp)

            try:
                del gdi_conf[SplunkConfParser.NOSECTION]
            except KeyError:
                pass

            write_conf(gdi_conf.sorted(), os.path.join(dest, dest_conf))

        gdi_app_conf = SplunkConfParser()
        gdi_app_conf.read_dict({'package': {}, 'launcher': {}, 'ui': {}})
        # gdi_app_conf = gdi_app_conf.merged_with_file(os.path.join(gdi_default, "app.conf"))
        gdi_app_conf["package"]["id"] = gdi_app
        version = gdi_app_conf["launcher"].get("version")
        if not version:
            gdi_app_conf["launcher"]["version"] = "1.0.0"
        else:
            ma, mi, pa = map(int, version.split("."))
            pa += 1
            if pa > 9:
                pa = pa % 10
                mi += 1
            if mi > 9:
                mi = mi % 10
                ma += 1
            gdi_app_conf["launcher"]["version"] = ".".join(map(str, [ma, mi, pa]))
        gdi_app_conf["launcher"]['author'] = 'Splunk Professional Services'
        gdi_app_conf["launcher"]['description'] = 'Migrated Index-Time Props and Transforms'
        gdi_app_conf['ui']['label'] = gdi_app
        write_conf(gdi_app_conf.sorted(),  os.path.join(dest, "app.conf"))


        # gdi_meta_conf = SplunkConfParser()
        # gdi_meta_conf.read_dict(t_metadata_conf)
        # gdi_meta_conf["props"] = {"export": "system"}
        # gdi_meta_conf["transforms"] = {"export": "system"}
        # gdi_meta_conf["indexes"] = {"export": "system"}
        # gdi_meta_conf["authorize"] = {"export": "system"}
        # write_conf(gdi_meta_conf.sorted(), os.path.join(gdi_default.replace("default", "metadata"), "default.meta"))

        # # for classic stacks
        # manifest = dict(t_slim_manifest)
        # # app_conf['launcher']['version'] = app_version
        # manifest['info']['title'] = gdi_app_conf.get('ui', 'label')
        # manifest['info']['id']['name'] = gdi_app
        # manifest['info']['id']['version'] = gdi_app_conf.get('launcher', 'version')
        # manifest['info']['author'][0]['name'] = gdi_app_conf.get('launcher', 'author')
        # manifest['info']['description'] = gdi_app_conf.get('launcher', 'description')
        # manifest['targetWorkloads'] = list(set(manifest['targetWorkloads'] + ["_indexers"]))

        # with open(os.path.join(gdi_path, 'app.manifest'), 'w') as f:
        #     json.dump(manifest, f, indent=2)

        # if not preserve_tmp:
        #     shutil.rmtree(gdi_tmp, ignore_errors=True)

    except Exception as e:

        return e

def cli():
    import argparse

    _cli = argparse.ArgumentParser(description="Finalize the A00-CLOUD_MIGRATION_GDI_PROPS app")
    _cli.add_argument('src', metavar='SRC', help="path to the prepared A00-CLOUD_MIGRATION_GDI_PROPS artifact location")

    args = add_default_arguments_and_parse(_cli)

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

    return main(args.src)

if __name__ == "__main__":
    
    sys.exit(cli())
