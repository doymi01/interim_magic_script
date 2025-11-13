import json
import logging
import os
import sys
from io import StringIO
from multiprocessing import (Manager, Process, cpu_count, current_process,
                             get_start_method, set_start_method)

import pandas as pd

from ...common import (GLOBAL, add_default_arguments_and_parse,
                                    baseLoggerConfig, trace_wrapper)
from ...magic_script.classes.reports import MagicReports

@trace_wrapper()
def default_package(result):
    if 'DEFAULT_TAR_CREATED' in result['package_status']:
        return 'SUCCESS'
    else:
        return result['package_status']

@trace_wrapper()
def default_vetting(result):
    if 'DEFAULT_VETTING_SUCCESS' in result['vetting_status']:
        return 'PASSED'
    elif 'DEFAULT_VETTING_FAILURE' in result['vetting_status']:
        return 'FAILED'
    else:
        return 'N/A'

@trace_wrapper()
def local_vetting(result):
    if 'LOCAL_VETTING_SUCCESS' in result['vetting_status']:
        return 'PASSED'
    elif 'LOCAL_SKIPPED' in result['vetting_status'] and 'LOCAL_IS_EMPTY' in result['package_status']:
        return 'LOCAL_IS_EMPTY'
    elif 'LOCAL_VETTING_FAILURE' in result['vetting_status']:
        return 'FAILED'
    else:
        return ":".join(sorted(list(set(result['vetting_status']))))

@trace_wrapper()
def main(results, outdir):

    outdir = os.path.abspath(outdir)
    os.makedirs(outdir, exist_ok=True)

    # import sys
    # print(MagicReports.private_rst(results))
    # sys.exit()

    excel_writer = pd.ExcelWriter(os.path.join(outdir, results['args']['diag']['host'] + '-results.xlsx'), engine='xlsxwriter', mode='w', engine_kwargs={'options': {'strings_to_numbers': False}})

    splunkbase_inv_csv = MagicReports.splunkbase_csv(results)
    builtin_inv_csv = MagicReports.default_csv(results)
    custom_inv_csv = MagicReports.custom_csv(results)
    es_inv_csv = MagicReports.es_csv(results)
    itsi_inv_csv = MagicReports.itsi_csv(results)
    app_details_csv =  MagicReports.app_results_csv(results)
    app_errors_csv = MagicReports.app_errors_csv(results)
    app_warnings_csv = MagicReports.app_warnings_csv(results)
    file_errors_csv = MagicReports.app_results_errors_csv(results)
    app_exceptions_csv = MagicReports.app_results_exceptions_csv(results)
    file_warnings_csv = MagicReports.app_results_warnings_csv(results)
    app_info_csv = MagicReports.app_results_info_csv(results)
    index_info_csv = MagicReports.index_results_csv(results)
    tar_hash_csv = MagicReports.tar_hashes_csv(results)

    # sphinx pages
    rst_private_apps = MagicReports.private_rst(results)
    rst_splunkbase_apps = MagicReports.splunkbase_rst(results)

    # vetting success pages
    vetting_local = MagicReports.vetting_local(results)
    vetting_users = MagicReports.vetting_users(results)

    # the mapping of (csv results, csv output file suffix, excel sheet name)
    sheets =  [
            (app_exceptions_csv, '-exceptions.csv', 'Magic Script Exceptions'),
            (app_errors_csv, '-app-err.csv', 'Errors'),
            (file_errors_csv, '-errors.csv', 'Magic Script Errors'),
            (splunkbase_inv_csv, '-splunkbase.csv', 'splunkbase apps'),
            (custom_inv_csv, '-custom.csv', 'custom apps'),
            (builtin_inv_csv, '-builtin.csv', 'builtin apps'),
            (es_inv_csv, '-es.csv', 'ES apps'),
            (itsi_inv_csv, '-itsi.csv', 'ITSI apps'),            
            (tar_hash_csv, '-hashes.csv', 'App Hashes'),
            (app_details_csv, '-magic.csv', None),           
            (file_warnings_csv, '-warnings.csv', 'Magic Script Warnings'),
            (app_info_csv, '-info.csv', 'Magic Script Info'),            
            (app_warnings_csv, '-app-warn.csv', 'Warnings'),

            # (user_inv_csv, 'user private'),
            # (xml_errors_csv, 'xml processing errors'),
            # (dma_csv, 'accelerated datamodels'),
            # (ss_csv, 'scheduled searches')
        ]

    for csv_content, csv_suffix, sheet in sheets:
        with open(os.path.join(outdir, results['args']['diag']['host'] + csv_suffix), 'w', encoding='utf-8') as f:
            f.write(csv_content)

        if sheet:
            df = pd.read_csv(StringIO(csv_content), dtype=str)
            df.to_excel(excel_writer, index=False, sheet_name=sheet)

        # for column in df.columns:
        #     column_length = max(df[column].astype(str).map(len).max(), len(column))
        #     col_idx = df.columns.get_loc(column)
        #     writer.sheets[sheet].set_column(col_idx, col_idx, column_length)

    if index_info_csv:
        df = pd.read_csv(StringIO(index_info_csv), dtype=str)
        df.to_excel(excel_writer, index=False, sheet_name="Indexes")

    excel_writer.close()

    with open(os.path.join(outdir, results['args']['diag']['host'] + '-sb_apps.rst'), 'w', encoding='utf-8') as f:
        f.write(rst_splunkbase_apps)

    with open(os.path.join(outdir, results['args']['diag']['host'] + '-private_apps.rst'), 'w', encoding='utf-8') as f:
        f.write(rst_private_apps)

    for v in vetting_local:
        outfile = os.path.join(outdir, "vetting", v['meta'])
        os.makedirs(os.path.dirname(outfile), exist_ok=True)
        with open(outfile, 'w', encoding='utf-8') as f:
            f.write(v['text'])

    for v in vetting_users:
        outfile = os.path.join(outdir, "vetting", v['meta'])
        os.makedirs(os.path.dirname(outfile), exist_ok=True)
        with open(outfile, 'w', encoding='utf-8') as f:
            f.write(v['text'])

    # with open(os.path.join(outdir, results['args']['diag']['host'] + '-custom.csv'), 'w') as f:
    #     f.write(custom_inv_csv)

    # with open(os.path.join(outdir, results['args']['diag']['host'] + '-es.csv'), 'w') as f:
    #     f.write(es_inv_csv)

    # with open(os.path.join(outdir, results['args']['diag']['host'] + '-itsi.csv'), 'w') as f:
    #     f.write(itsi_inv_csv)

    # with open(os.path.join(outdir, results['args']['diag']['host'] + '-file_results.csv'), 'w') as f:
    #     f.write(app_details_csv)

    # writer = pd.ExcelWriter(os.path.join(outdir, results['args']['diag']['host'] + '-results.xlsx'), engine='xlsxwriter', mode='w', engine_kwargs={'options': {'strings_to_numbers': False}})

    # sheets =  [
    #         (splunkbase_inv_csv, 'splunkbase apps'),
    #         (custom_inv_csv, 'custom apps'),
    #         (builtin_inv_csv, 'builtin apps'),
    #         (es_inv_csv, 'ES apps'),
    #         (itsi_inv_csv, 'ITSI apps'),
    #         (app_details_csv, 'App Changes and Errors'),
    #         # (user_inv_csv, 'user private'),
    #         # (xml_errors_csv, 'xml processing errors'),
    #         # (dma_csv, 'accelerated datamodels'),
    #         # (ss_csv, 'scheduled searches')
    #     ]

    # # Reading the csv file
    # for csv_file, sheet in sheets:

    #     df = pd.read_csv(StringIO(csv_file), dtype=str)

    #     df.to_excel(writer, index=False, sheet_name=sheet)

    #     for column in df.columns:
    #         column_length = max(df[column].astype(str).map(len).max(), len(column))
    #         col_idx = df.columns.get_loc(column)
    #         writer.sheets[sheet].set_column(col_idx, col_idx, column_length)

    # writer.close()

def cli():
    import argparse

    _cli = argparse.ArgumentParser(description="Create reports from a magic script results file")

    _cli.add_argument('src', help="Results file")
    _cli.add_argument('dest', help="Destination directory to create the reports")

    args = add_default_arguments_and_parse(_cli)

    # postprocess arg stuff here
    args.src = os.path.abspath(args.src)
    args.dest = os.path.abspath(args.dest)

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

    with open(args.src, "r") as f:
        data = json.load(f)

    return main(data, args.dest)

if __name__ == "__main__":
    import sys
    sys.exit(cli())