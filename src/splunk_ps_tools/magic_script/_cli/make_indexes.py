import csv
import json
import logging
import math
import os
import sys
from datetime import datetime
from multiprocessing import cpu_count, get_start_method, set_start_method

from ...common import GLOBAL, baseLoggerConfig, add_default_arguments_and_parse
from ...common.wrappers import trace_wrapper
from ....adapters import SplunkConfParser
from ...magic_script.utils import write_conf


##################################################
# MAKE INDEXES (ONLY FOR WHOLE DIAG)
##################################################
@trace_wrapper()
def get_gdi_conf(conf_file, src_path):

    gbl_conf = SplunkConfParser()
    # collect all the defaults into the default section so they apply to the rest of the stanzas loaded later
    for file in sorted([ x for x in os.listdir(src_path) if x.endswith(conf_file + ".globals")], reverse=True):
        _tmp = SplunkConfParser()
        _tmp.load(os.path.join(src_path, file))
        gbl_conf.read_dict(_tmp)

    # load each file on top and the defaults will be applied if there are no specific settings
    gdi_conf = SplunkConfParser(defaults=dict(gbl_conf).get('global_defaults'))
    for file in sorted([ x for x in os.listdir(src_path) if x.endswith(conf_file)], reverse=True):
        _tmp = SplunkConfParser()
        _tmp.load(os.path.join(src_path, file))
        gdi_conf.read_dict(_tmp)

    try:
        del gdi_conf[SplunkConfParser.NOSECTION]
    except KeyError:
        pass

    return gdi_conf

@trace_wrapper()
def create_acs(confObj):

    acs_create_json = {"indexes": []}
    acs_update_json = {"indexes": []}
    acs_delete_json = {"indexes": []}
    for section in confObj.sorted().sections():
        # if frozenTimePeriodInSecs is not defined it will get the default from system/local which is 6 years
        searchable_days = math.ceil(int(dict(confObj[section]).get('frozenTimePeriodInSecs', 188697600)) / 86400)
        datatype = dict(confObj[section]).get('datatype', 'event')
        # searchable_days = math.ceil(int(dict(gdi_conf[section]).get('frozenTimePeriodInSecs', 94694400)) / 86400)
        acs_create_json["indexes"].append({"name": section, "datatype": datatype, "SearchableDays": searchable_days})
        # for term, search, archive in [('90d_1y', 90, 365), ('1y_3y', 365, 1096), ('3y_6y', 1096, 2192)]:
        acs_update_json["indexes"].append({"name": section, "SearchableDays": 90, "SplunkArchivalRetentionDays": 365})
        acs_delete_json["indexes"].append({"name": section})

    return acs_create_json, acs_update_json, acs_delete_json

@trace_wrapper()
def main(src_path, artifact_path=None, sphinx_path=None, host=None):

    try:
        src = os.path.abspath(os.path.join(src_path, 'README'))
        dest = os.path.abspath(os.path.join(src_path, 'default'))

        if artifact_path:
            acs_path = os.path.abspath(os.path.join(artifact_path, 'ACS_CLI', 'INDEXES'))
            report_path = os.path.abspath(os.path.join(artifact_path, 'REPORTS'))
        else:
            acs_path = None
            report_path = None

        gdi_app = os.path.basename(src_path)

        dest_conf = "indexes.conf"

        gdi_conf = get_gdi_conf(dest_conf, src)
        acs_create_json, acs_update_json, acs_delete_json = create_acs(gdi_conf)

        write_conf(gdi_conf.sorted(), os.path.join(dest, dest_conf))

        if acs_path:
            for action, data, fname, text in [
                ('create', acs_create_json, "acs_bulk_create_indexes.json", "# these values reflect the current customer settings\n"),
                ('update', acs_update_json, "acs_bulk_update_indexes_90d_1y.json", "# this must be run ONLY AFTER creating the indexes\n\n# these values reflect 90d searchable, and 1y DDAA retention periods\n# adjust as appropriate for your customer\n"),
                ('delete', acs_delete_json, "acs_bulk_delete_indexes.json", "# this file is provided as a courtesy to delete the indexes if needed\n")]:
                os.makedirs(acs_path, exist_ok=True)
                with open(os.path.join(acs_path, fname), 'w', encoding='utf-8') as f:
                    json.dump(data, f, indent=2)

                with open(os.path.join(acs_path, fname.replace('.json', '.README')), 'w', encoding='utf-8') as f:
                    f.write(f'# This file was created to use with:\n\t\tacs indexes bulk-{action} --file /path/to/{fname}\n\n')
                    f.write(text)
                    f.write('\n')
                    f.write('# for full documentations see: https://docs.splunk.com/Documentation/SplunkCloud/latest/Config/ACSCLI\n')

        if report_path:
            os.makedirs(report_path, exist_ok=True)
            if host:
                filename = host + "-indexes.csv"
            else:
                filename = "indexes.csv"

            with open(os.path.join(report_path, filename), 'w', newline='', encoding='utf-8') as f:
                writer = csv.DictWriter(f, extrasaction='ignore', fieldnames=acs_create_json['indexes'][0].keys(), restval='N/A', dialect='excel')
                writer.writeheader()
                for row in acs_create_json['indexes']:
                    writer.writerow(row)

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
        gdi_app_conf["launcher"]['description'] = 'Migrated indexes for Classic Experience'
        gdi_app_conf['ui']['label'] = gdi_app
        write_conf(gdi_app_conf.sorted(),  os.path.join(dest, "app.conf"))

        with open(os.path.join(src, 'indexes.conf.spec'), 'w', encoding='utf-8') as f:
            f.write('@placement search-head, indexer\n')
            f.write('[index_name]\n')
            f.write('disabled = true|false\n')
            f.write('datatype = event|metric\n')
            f.write('\n')

            f.write('@placement indexer\n')
            f.write('deleted = true\n')
            f.write('homePath = <path on index server>\n')
            f.write('coldPath = <path on index server>\n')
            f.write('thawedPath = <path on index server>\n')
            f.write('frozenTimePeriodInSecs = <nonnegative integer>\n')

    except Exception as e:

        return e
    
    else:

        return acs_create_json

def cli():
    import argparse

    _cli = argparse.ArgumentParser(description="Finalize the A00-CLOUD_MIGRATION_GDI_INDEXES app, and create the ACS bulk indexes json")
    _cli.add_argument('src', metavar='SRC', help="path to the prepared A00-CLOUD_MIGRATION_GDI_INDEXES artifact location")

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
