import argparse
import json
import logging
import os
import re
import sys
from datetime import datetime
from multiprocessing import cpu_count, get_start_method, set_start_method

from ...common import (GLOBAL, add_default_arguments_and_parse,
                                    baseLoggerConfig)
from ...common.wrappers import trace_wrapper
from ....adapters import SplunkConfParser
from ...magic_script.utils import write_conf

"""
resource "scp_roles" "role-1" {
  name                          = "role-1"
  capabilities                  = ["accelerate_search"]
  cumulative_rt_srch_jobs_quota = 50
  cumulative_srch_jobs_quota    = 100
  default_app                   = "search"
  imported_roles                = ["user"]
  rt_srch_jobs_quota            = 6
  srch_jobs_quota               = 3
  srch_disk_quota               = 100
  srch_filter                   = "*"
  srch_time_earliest            = -1
  srch_time_win                 = -1
  federated_search_manage_ack   = "Y"
  lifecycle {
    prevent_destroy = true
  }
}
"""
"""
	schemaKeyName                      = "name"
	schemaKeyCapabilities              = "capabilities"
	schemaKeyCumulativeRTSrchJobsQuota = "cumulative_rt_srch_jobs_quota"
	schemaKeyCumulativeSrchJobsQuota   = "cumulative_srch_jobs_quota"
	schemaKeyDefaultApp                = "default_app"
	schemaKeyImportedRoles             = "imported_roles"
	schemaKeyRTSrchJobsQuota           = "rt_srch_jobs_quota"
	schemaKeySrchJobsQuota             = "srch_jobs_quota"
	schemaKeySrchDiskQuota             = "srch_disk_quota"
	schemaKeySrchFilter                = "srch_filter"
	schemaKeySrchIndexesAllowed        = "srch_indexes_allowed"
	schemaKeySrchIndexesDefault        = "srch_indexes_default"
	schemaKeySrchTimeEarliest          = "srch_time_earliest"
	schemaKeySrchTimeWin               = "srch_time_win"
	schemaKeyFederatedSearchManageAck  = "federated_search_manage_ack"
"""
scp_roles_mapping = {
    'importRoles': ('imported_roles', lambda x: x.split(';')),
    'grantableRoles': (None, lambda x: x.split(';')),
    'srchFilter': ('srch_filter', lambda x: x.split(';')),
    # 'fieldFilter-<fieldname>': (None, '<option>'),
    'fieldFilterLimit': (None, str),
    'srchTimeWin': ('srch_time_win', int),
    'srchTimeEarliest': ('srch_time_earliest', int),
    'srchDiskQuota': ('srch_disk_quota', int),
    'srchJobsQuota': ('srch_jobs_quota', int),
    'rtSrchJobsQuota': ('rt_srch_jobs_quota', int),
    'srchMaxTime': (None, str),
    'srchIndexesDefault': ('srch_indexes_default', lambda x: x.split(';')),
    'srchIndexesAllowed': ('srch_indexes_allowed', lambda x: x.split(';')),
    'srchIndexesDisallowed': (None, lambda x: x.split(';')),
    'deleteIndexesAllowed': (None, lambda x: x.split(';')),
    'cumulativeSrchJobsQuota': ('cumulative_srch_jobs_quota', int),
    'cumulativeRTSrchJobsQuota': ('cumulative_rt_srch_jobs_quota', int),
    'kvstore_create.deny_list': (None, lambda x: x.split(';')),
    'kvstore_create.implicit_deny_list': (None, lambda x: x.split(';')),
    'kvstore_update.deny_list': (None, lambda x: x.split(';')),
    'kvstore_update.implicit_deny_list': (None, lambda x: x.split(';')),
    'kvstore_delete.deny_list': (None, lambda x: x.split(';')),
    'kvstore_delete.implicit_deny_list': (None, lambda x: x.split(';')),
}


@trace_wrapper()
def make_tf(confObj):
    IN = " " * 2
    page = []
    for section in [x for x in confObj.sections() if x.startswith('role_')]:
        capabilities = set()
        name = re.sub(r'^role_', '', section)
        page.append(f"""resource "scp_roles" "{name}" {{""")
        page.append(f'{IN}name = "{name}"')
        for k,v in confObj.items(section):
            if k in scp_roles_mapping.keys():
                if scp_roles_mapping[k][0] is not None:
                    key, func = scp_roles_mapping[k]
                    page.append(f'{IN}{key} = {json.dumps(func(v))}')
                else:
                    continue
            elif v == 'enabled':
                capabilities.update({k})
        if capabilities:
            page.append(f'{IN}capabilities = {json.dumps([x for x in capabilities])}')
        page.append(f'{IN}lifecycle {{')
        page.append(f'{IN * 2}prevent_destroy = true')
        page.append(f'{IN}}}')
        page.append('}')
        
    print("\n".join(page), file=sys.stderr)


@trace_wrapper()
def main(src_path):

    try:
        src = os.path.abspath(os.path.join(src_path, 'README'))
        dest = os.path.abspath(os.path.join(src_path, 'default'))

        dest_confs = ["authentication.conf", "authorize.conf"]

        for conf in dest_confs:
            gbl_conf = SplunkConfParser()
            for file in sorted([ x for x in os.listdir(src) if x.endswith(conf + ".globals")], reverse=False):
                _tmp = SplunkConfParser()
                _tmp.load(os.path.join(src, file))
                gbl_conf.read_dict(_tmp)


            auth_conf = SplunkConfParser(defaults=dict(gbl_conf).get('global_defaults'))
            dest_conf = os.path.join(dest, conf)

            # get the global settings and plug them into the actual stanzas
            # gbl_conf = SplunkConfParser()
            for file in sorted([ os.path.join(src, x) for x in os.listdir(src) if x.endswith(conf) ], reverse=True):
                _tmp = SplunkConfParser()
                _tmp.load(file)
                auth_conf.read_dict(_tmp)
            write_conf(auth_conf.sorted(), dest_conf)

            # added to create the terraform for the roles
            make_tf(auth_conf.sorted())


    except Exception as e:

        return e

def cli():

    _cli = argparse.ArgumentParser(description="Finalize the A00-CLOUD_MIGRATION_ROLES app")
    _cli.add_argument('src', metavar='SRC', help="path to the prepared A00-CLOUD_MIGRATION_ROLES artifact location")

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