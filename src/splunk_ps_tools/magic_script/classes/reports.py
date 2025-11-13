import csv
import os
import re
from io import StringIO
import logging

import pandas as pd

from ...common import trace_wrapper
from ...magic_script._cli.make_indexes import get_gdi_conf

logger = logging.getLogger()

# re.sub(r"Enable.*(?=A default).*?\n", "", x.strip(), flags=re.DOTALL)

fields_list = [
    'name',
    'version',
    'flavor',
    'author',
    'label',
    'category',
    'user',
    'rel_path',
    'magic_status',
    'package_status',
    'status',
    'vetting_status',
    'vetting',
    'cloud_approved_versions',
    'details',
    'app_tar',
    'local_tar'
]

re_vet_result = re.compile(r"Validating:\s+(?P<name>\S+)\s+Version:\s+(?P<version>(?:\S+|\[.*?\]))\n.*(?P<msg>A default.*will be used.\n.*)(?P<summary>\1 Report Summary.*)", flags=re.DOTALL)

class AppResult():

    def __init__(self, result: dict):

        self.__dict__.update(
            {
                "name": None,
                "flavor": None,
                "category": None,
                "user": None,
                "magic_status": [],
                "package_status": [],
                "vetting_status": [],
                "rel_path": None,
                "version": None,
                "author": None,
                "cloud_approved_versions": [],
                "confs": {},
                "navs": {},
                "views": {},
                "panels": {},
                "htmls": {},
                "models": {},
                "alerts": {},
                "lookups": None,
                "meta": {},
                "metas": {},
                "status": None,
                "vetting": {},
                "label": None,
                "errors": None,
                "warnings": None,
                "app_tar": None,
                "app_tar_hash": None,
                "local_tar": None,
                "local_tar_hash": None
                }
            )

        self.__dict__.update(result)

    @staticmethod
    @trace_wrapper()
    def _conf_process_status(obj: dict):
        return [
            {'FILE': x,
             'RESULT': obj[x].get('status', 'unknown'),
             'WARNINGS': (lambda x: "\n".join(x) if bool(x) else None)(obj[x].get('warnings')),
             'ERRORS': (lambda x: "\n".join(x) if bool(x) else None)(obj[x].get('errors')),
             'INFO': (lambda x: "\n".join(x) if bool(x) else None)([i for i in obj[x].get('info', []) if i not in ["Cosmetic: Prettified"]])}
             for x in obj.keys() if obj[x].get('status') not in ["skipped", None]
        ]

    @staticmethod
    @trace_wrapper()
    def _other_process_status(obj: dict):
        _result = []
        for loc in ['default', 'local']:
            _result.extend([
                {'FILE': file,
                'LOCATION': loc.upper(),
                'RESULT': obj[file][loc].get('status'),
                'WARNINGS': (lambda x: "\n".join(x) if bool(x) else None)(obj[file][loc].get('warnings')),
                'ERRORS': (lambda x: "\n".join(x) if bool(x) else None)(obj[file][loc].get('errors')),
                'INFO': (lambda x: "\n".join(x) if bool(x) else None)([i for i in obj[file][loc].get('info', []) if i not in ["Cosmetic: Prettified"]])}
                for file in obj.keys() if obj[file].get(loc) and obj[file][loc].get('status') not in ["skipped", None]])

        return _result

    @property
    def has_local_content(self):
        return bool(set(self.__dict__.package_status).intersection({'LOCAL_VETTING_TAR_CREATED', 'LOCAL_TAR_CREATED'}))

    @property
    def vetting_result(self):
        if self.status in ['APP_DISABLED', 'APP_EXCLUDED']:
            return self.status
        
        return "PASSED" if not set(self.__dict__.get('vetting_status', [])).intersection({'APP_VETTING_FAILURE'}) else "FAILED"

    @property
    def default_confs(self):
        return sorted([x for x in self.confs.keys() if bool(self.confs[x].get('default_content_str'))])

    @property
    def local_confs(self):
        return sorted([x for x in self.confs.keys() if bool(self.confs[x].get('local_content_str'))])

    @property
    def conf_errors(self):
        return [{'file': x, 'errors': self.confs[x]['errors']} for x in self.confs.keys() if bool(self.confs[x].get('errors'))]

    @property
    def conf_warnings(self):
        return [{x: self.confs[x]['warnings']} for x in self.confs.keys() if bool(self.confs[x].get('warnings'))]

    @property
    def conf_results(self):
        return self._conf_process_status(self.confs)

    @property
    def view_warnings(self):
        # http://127.0.0.1:8000/en-US/app/Splunk_SA_CIM/datamodel_audit
        
        return [x['file'] for x in self.view_results if x.get('warnings')]
    
    @property
    def view_results(self):
        return self._other_process_status(self.views)

    @property
    def html_results(self):
        return self._other_process_status(self.htmls)

    @property
    def model_results(self):
        return self._other_process_status(self.models)

    @property
    def panel_results(self):
        return self._other_process_status(self.panels)

    @property
    def alert_results(self):
        return self._other_process_status(self.alerts)

    @property
    def processing_results(self):
        return self.conf_results + self.view_results + self.panel_results + self.html_results + self.model_results + self.alert_results

class MagicReports():

    def __init__(self):
        pass

    @staticmethod
    @trace_wrapper()
    def sb_result(app):
        if app.get('status') in ['APP_EXCLUDED', 'APP_DISABLED']:
            return app.get('status')
        elif len(app.get('cloud_approved_versions', [])) == 0:
            return 'NO APPROVED VERSION'
        elif app.get('version') in app.get('cloud_approved_versions', []):
            return 'VERSION APPROVED'
        else:
            return 'UPDATE REQUIRED'

    @staticmethod
    @trace_wrapper()
    def qa_dashboards_csv(results: dict):

        src = results['args']['diag']

        fieldnames = [
            ('HOST', None),
            ('PATH', lambda x: os.path.dirname(x.rel_path)),
            ('APP', lambda x: x.name),
            ('FILE', None),
            ('LOCATION', None),
            ('RESULT', None),
            ('WARNINGS', None),
            ('ERRORS', None),
            ('INFO', None)
        ]
        with StringIO(newline='') as f:
            writer = csv.DictWriter(f, extrasaction='ignore', fieldnames=[ f[0] for f in fieldnames ], restval='N/A', dialect='excel', quoting=csv.QUOTE_ALL)
            writer.writeheader()
            for app in [AppResult(x) for x in MagicReports.all_app_results(results['results']) if not x.get('user')]:
                for file in [x for x in app.processing_results if x.get('WARNINGS') or not x['RESULT'].startswith('processed')]:
                    row = {map[0]: map[1](app) for map in fieldnames if map[1]}
                    row['HOST'] = src['host']
                    row.update(file)
                    writer.writerow(row)

            data = f.getvalue()

        return data

    @staticmethod
    @trace_wrapper()
    def app_results_csv(results: dict):

        src = results['args']['diag']

        fieldnames = [
            ('HOST', None),
            ('PATH', lambda x: os.path.dirname(x.rel_path)),
            ('APP', lambda x: x.name),
            ('FILE', None),
            ('LOCATION', None),
            ('RESULT', None),
            ('WARNINGS', None),
            ('ERRORS', None),
            ('INFO', None)
        ]


        with StringIO(newline='') as f:
            writer = csv.DictWriter(f, extrasaction='ignore', fieldnames=[ f[0] for f in fieldnames ], restval='N/A', dialect='excel', quoting=csv.QUOTE_ALL)
            writer.writeheader()
            for app in [AppResult(x) for x in MagicReports.all_app_results(results['results']) if not x.get('user')]:
                for file in [x for x in app.processing_results if x.get('WARNINGS') or x.get('ERRORS') or x.get('INFO') or not x['RESULT'].startswith('processed')]:
                    row = {map[0]: map[1](app) for map in fieldnames if map[1]}
                    row['HOST'] = src['host']
                    row.update(file)
                    writer.writerow(row)

            data = f.getvalue()

        return data

    @staticmethod
    @trace_wrapper()
    def app_results_warnings_csv(results: dict):

        src = results['args']['diag']

        fieldnames = [
            ('HOST', None),
            ('PATH', lambda x: os.path.dirname(x.rel_path)),
            ('APP', lambda x: x.name),
            ('FILE', None),
            ('LOCATION', None),
            ('RESULT', None),
            ('WARNINGS', None)
        ]


        with StringIO(newline='') as f:
            writer = csv.DictWriter(f, extrasaction='ignore', fieldnames=[ f[0] for f in fieldnames ], restval='N/A', dialect='excel', quoting=csv.QUOTE_ALL)
            writer.writeheader()
            # for app in [AppResult(x) for x in MagicReports.all_app_results(results['results']) if not x.get('user')]:
            for app in [AppResult(x) for x in MagicReports.all_app_results(results['results'])]:
                for file in [x for x in app.processing_results if x.get('WARNINGS')]:
                    row = {map[0]: map[1](app) for map in fieldnames if map[1]}
                    row['HOST'] = src['host']
                    row.update(file)
                    writer.writerow(row)

            data = f.getvalue()

        return data
    
    @staticmethod
    @trace_wrapper()
    def app_results_exceptions_csv(results: dict):

        src = results['args']['diag']

        fieldnames = [
            ('HOST', None),
            ('PATH', lambda x: os.path.dirname(x.rel_path)),
            ('APP', lambda x: x.name),
            ('EXCEPTION', lambda x: x.result)
        ]

        with StringIO(newline='') as f:
            writer = csv.DictWriter(f, extrasaction='ignore', fieldnames=[ f[0] for f in fieldnames ], restval='N/A', dialect='excel', quoting=csv.QUOTE_ALL)
            writer.writeheader()
            # for app in [AppResult(x) for x in MagicReports.all_app_results(results['results']) if not x.get('user') and x.get('magic_status') == 'EXCEPTION']:
            for app in [AppResult(x) for x in MagicReports.all_app_results(results['results']) if x.get('magic_status') == 'EXCEPTION']:
                row = {map[0]: map[1](app) for map in fieldnames if map[1]}
                row['HOST'] = src['host']
                writer.writerow(row)
            data = f.getvalue()

        return data
    
    @staticmethod
    @trace_wrapper()
    def app_errors_csv(results: dict):

        src = results['args']['diag']

        fieldnames = [
            ('HOST', None),
            ('PATH', lambda x: os.path.dirname(x.rel_path)),
            ('APP', lambda x: x.name),
            ('ERROR', None)
        ]

        with StringIO(newline='') as f:
            writer = csv.DictWriter(f, extrasaction='ignore', fieldnames=[ f[0] for f in fieldnames ], restval='N/A', dialect='excel', quoting=csv.QUOTE_ALL)
            writer.writeheader()
            for app in [AppResult(x) for x in MagicReports.all_app_results(results['results']) if not x.get('user') and x.get('errors')]:
                for msg in app.errors:
                    row = {map[0]: map[1](app) for map in fieldnames if map[1]}
                    row['HOST'] = src['host']
                    row['ERROR'] = msg
                    writer.writerow(row)
            data = f.getvalue()

        return data

    @staticmethod
    @trace_wrapper()
    def app_warnings_csv(results: dict):

        src = results['args']['diag']

        fieldnames = [
            ('HOST', None),
            ('PATH', lambda x: os.path.dirname(x.rel_path)),
            ('APP', lambda x: x.name),
            ('WARNING', None)
        ]

        with StringIO(newline='') as f:
            writer = csv.DictWriter(f, extrasaction='ignore', fieldnames=[ f[0] for f in fieldnames ], restval='N/A', dialect='excel', quoting=csv.QUOTE_ALL)
            writer.writeheader()
            for app in [AppResult(x) for x in MagicReports.all_app_results(results['results']) if not x.get('user') and x.get('warnings')]:
                for msg in app.warnings:
                    row = {map[0]: map[1](app) for map in fieldnames if map[1]}
                    row['HOST'] = src['host']
                    row['WARNING'] = msg
                    writer.writerow(row)
            data = f.getvalue()

        return data

    @staticmethod
    @trace_wrapper()
    def app_results_errors_csv(results: dict):

        src = results['args']['diag']

        fieldnames = [
            ('HOST', None),
            ('PATH', lambda x: os.path.dirname(x.rel_path)),
            ('APP', lambda x: x.name),
            ('FILE', None),
            ('LOCATION', None),
            ('RESULT', None),
            ('ERRORS', None)
        ]


        with StringIO(newline='') as f:
            writer = csv.DictWriter(f, extrasaction='ignore', fieldnames=[ f[0] for f in fieldnames ], restval='N/A', dialect='excel', quoting=csv.QUOTE_ALL)
            writer.writeheader()
            # for app in [AppResult(x) for x in MagicReports.all_app_results(results['results']) if not x.get('user')]:
            for app in [AppResult(x) for x in MagicReports.all_app_results(results['results'])]:
                for file in [x for x in app.processing_results if x.get('ERRORS')]:
                    row = {map[0]: map[1](app) for map in fieldnames if map[1]}
                    row['HOST'] = src['host']
                    row.update(file)
                    writer.writerow(row)

            data = f.getvalue()

        return data

    @staticmethod
    @trace_wrapper()
    def app_results_info_csv(results: dict):

        src = results['args']['diag']

        fieldnames = [
            ('HOST', None),
            ('PATH', lambda x: os.path.dirname(x.rel_path)),
            ('APP', lambda x: x.name),
            ('FILE', None),
            ('LOCATION', None),
            ('INFO', None)
        ]


        with StringIO(newline='') as f:
            writer = csv.DictWriter(f, extrasaction='ignore', fieldnames=[ f[0] for f in fieldnames ], restval='N/A', dialect='excel', quoting=csv.QUOTE_ALL)
            writer.writeheader()
            for app in [AppResult(x) for x in MagicReports.all_app_results(results['results'])]:
                for file in [x for x in app.processing_results if x.get('INFO')]:
                    row = {map[0]: map[1](app) for map in fieldnames if map[1]}
                    row['HOST'] = src['host']
                    row.update(file)
                    writer.writerow(row)

            data = f.getvalue()

        return data

    @staticmethod
    @trace_wrapper()
    def index_results_csv(results: dict):

        src = results['args']['diag']
        data = None

        filename = os.path.join(results['args']['artifacts'], 'REPORTS', f"{src['host']}-indexes.csv")
        if os.path.isfile(filename):
            with open(filename, "r", newline='') as f:
                data = f.read()

        return data

    @staticmethod
    def all_app_results(results: dict):
        return [x for x in results if type(x) is dict]

    @staticmethod
    def summary_results(results:dict):
        return [{k:v for k,v in x.items() if k in fields_list} for x in [x for x in results if type(x) is dict]]

    @staticmethod
    def app_vet_failures(results: dict):
        return [x for x in [x for x in MagicReports.summary_results(results) if type(x) is dict] if not x['user'] and 'APP_VETTING_FAILURE' in x['vetting_status']]

    @staticmethod
    def local_vet_failures(results: dict):
        return [x for x in [x for x in MagicReports.summary_results(results) if type(x) is dict] if not x['user'] and 'LOCAL_VETTING_FAILURE' in x['vetting_status']]

    @staticmethod
    def user_vet_failures(results: dict):
        return [x for x in [x for x in MagicReports.summary_results(results) if type(x) is dict] if x['user'] and 'LOCAL_VETTING_FAILURE' in x['vetting_status']]

    @staticmethod
    def splunkbase_apps(results: dict):
        return [x for x in [x for x in MagicReports.summary_results(results) if type(x) is dict] if x['flavor'] == 'splunkbase']

    @staticmethod
    def builtin_apps(results: dict):
        return [x for x in [x for x in MagicReports.summary_results(results) if type(x) is dict] if x['flavor'] == 'builtin' and x.get('category') == 'default']

    @staticmethod
    def es_apps(results: dict):
        return [x for x in [x for x in MagicReports.summary_results(results) if type(x) is dict] if x['flavor'] == 'builtin' and x.get('category') == 'es']

    @staticmethod
    def exchange_apps(results: dict):
        return [x for x in [x for x in MagicReports.summary_results(results) if type(x) is dict] if x['flavor'] == 'builtin' and x.get('category') == 'exchange']

    @staticmethod
    def itsi_apps(results: dict):
        return [x for x in [x for x in MagicReports.summary_results(results) if type(x) is dict] if x['flavor'] == 'builtin' and x.get('category') == 'itsi']

    @staticmethod
    def custom_apps(results: dict):
        return sorted([x for x in [x for x in MagicReports.summary_results(results) if type(x) is dict] if x['flavor'] == 'custom'], key=lambda x: x['name'].lower())

    @staticmethod
    def unknown_apps(results: dict):
        return [x for x in [x for x in MagicReports.summary_results(results) if type(x) is dict] if x['flavor'] == 'builtin' and x.get('category') is None]

    @staticmethod
    def local_confs(app):
        x = AppResult(app)
        return x.local_confs

    @staticmethod
    @trace_wrapper()
    def private_rst(results: dict):
        """Create sphinx pages for private apps"""

        host = results['args']['diag']['host']
        roles = ", ".join(results['args']['role'])

        section_name = f"{host} - Inventory of Private Apps ({roles})"

        section_start = [
            f".. _{host}-private-app-inventory:",
            "",
            "*" * max(8, len(section_name) + 2),
            section_name,
            "*" * max(8, len(section_name) + 2),
            "",
            ".. index::",
            "  double: Private Apps;Inventory",
            "",
            ".. raw:: latex",
            "",
            r"    \begin{scriptsize}",
            ""
        ]

        table = [
            ".. csv-table:: Private App Inventory",
            "    :header-rows: 1",
            "    :width: 100%",
            "    :class: longtable",
            #"    :widths: 25 5 "
            "",
            "    APP,LABEL,VERSION,RESULT",
        ]

        section_end = [
            ".. raw:: latex",
            "",
            r"    \endgroup",
            r"    \end{small}"
        ]

        body = [
            ".. _private-app-details:",
            "",
            "Private App Details",
            "**************************************",
            ""
        ]
        details = [
            ".. raw:: latex",
            "",
            r"    \begingroup\fvset{fontsize=\scriptsize}",
            "",
            ".. _private-app-failures:",
            "",
            "Private App Vetting Failures",
            "**************************************",
            ""
        ]

        for app in [AppResult(x) for x in MagicReports.custom_apps(results['results']) if not x.get('user')]:
            # get the vetting result text

            try:
                d_vetting = re_vet_result.search(app.vetting.get('default', "")).groupdict()
            except AttributeError:
                d_vetting = None
            try:
                l_vetting = re_vet_result.search(app.vetting.get('local', "")).groupdict()
            except AttributeError:
                l_vetting = None

            row = [
                f":ref:`{app.name}<{app.name}>`",
                f"\"{app.__dict__.get('label')}\"",
                app.version,
                app.vetting_result,
            ]
            table.append("    " + ",".join(map(str, row)))

            if app.vetting_result in ['APP_EXCLUDED', 'APP_DISABLED']:
                continue

            body.extend([
                ".. raw:: latex",
                "",
                r"    %\begin{nobreaks}\raggedright",
                "",
                f".. _{app.name}:",
                "",
                f".. rubric:: {app.label}",
                "",
                ".. index::",
                f"    single: Private Apps;{app.label}",
                f"    single: Splunkbase Apps;{app.name}",
                "",
                ".. csv-table::",
                "    :width: 100%",
                "    :header-rows: 0",
                "    :class: longtable",
                "    :widths: 50 50",
                "",
                f"    **Description:**, {app.__dict__.get('description')}",
                f"    **App Name:**, {app.name}",
                "    **Support:**, |release|",
                f"    **Customer Version:**, {app.version}"
                ])
            if d_vetting is not None:
                failures = d_vetting['msg'].strip().split("\n")
                if failures != ["A default value of 25 for max-messages will be used."]:
                    body.append(f"    **Default Vetting:**, :ref:`FAILED <{d_vetting['name']} Vetting Failures>`")
                    details.extend([
                        f".. _{d_vetting['name']} Vetting Failures:",
                        "",
                        ".. code-block:: ",
                        f"    :caption: {d_vetting['name']} Vetting Failures",
                        "",
                        *["    " + s for s in failures],
                        "",
                        f":ref:`Return To List <{app.name}>`",
                        ""])
                else:
                    body.extend([
                        "    **Default Vetting:**, PASSED",
                    ])
            else:
                body.extend([
                    "    **Default Not Vetted**,",
                ])

            if l_vetting is not None:
                failures = l_vetting['msg'].strip().split("\n")
                if failures != ["A default value of 25 for max-messages will be used."]:
                    body.append(f"    **Local Vetting:**, :ref:`FAILED <{l_vetting['name']} Vetting Failures>`")
                    details.extend([
                        f".. _{l_vetting['name']} Vetting Failures:",
                        "",                        
                        "",
                        ".. code-block:: ",
                        f"    :caption: {l_vetting['name']} Vetting Failures",
                        "",
                        *["    " + s for s in failures],
                        "",
                        f":ref:`Return To List <{app.name}>`",
                        ""])
                else:
                    body.extend([
                        "    **Local Vetting:**, PASSED",

                    ])
            else:
                body.extend([
                    "    **Local Not Vetted**,",
                ])
    #             f".. seealso::",
    #             "",
    #             f"    `<https://splunkbase.splunk.com/app/{details['uid']}>`_",
    #             "",
            body.extend([
                "",
                ".. raw:: latex",
                "",
                r"    %\end{nobreaks}",
                ""
                ])

        table.extend([
            "",
            ".. raw:: latex",
            "",
            r"    \end{scriptsize}",
            r"    \begin{small}",
            ""])

        # print("\n".join(section_start + table + body + details + section_end))
        return "\n".join(section_start + table + body + details + section_end)


    @staticmethod
    @trace_wrapper()
    def splunkbase_rst(results: dict):
        """Create sphinx pages for splunkbase apps"""

        host = results['args']['diag']['host']
        roles = ", ".join(results['args']['role'])

        section_name = f"{host} - Inventory of Splunkbase Apps ({roles})"

        support_statement = {
            'cisco': ("Cisco Supported", [
                "Apps and add-ons published by Cisco Inc. that are supported and maintained by Cisco."
                "Cisco will provide customers with active support subscriptions an initial response and acknowledgement"
                "to any support request for these apps or add-ons in accordance with Cisco Support terms."
                "Cisco will also ensure compatibility of Cisco-supported apps and add-ons with future releases of applicable Software."
                "Cisco ensures this compatibility for any Cisco-supported apps or add-ons installed in Cisco Cloud Platform before commencing"
                "Cisco Cloud Platform upgrades.",
                "",
                "Cisco does not provide support or maintenance for apps or add-ons published by any party other than Cisco Inc., including third-party developers."
                ""
            ]),
            'splunk': ("Splunk Supported", [
                "Apps and add-ons published by Splunk Inc. that are supported and maintained by Splunk."
                "Splunk will provide customers with active support subscriptions an initial response and acknowledgement"
                "to any support request for these apps or add-ons in accordance with Splunk Support terms."
                "Splunk will also ensure compatibility of Splunk-supported apps and add-ons with future releases of applicable Software."
                "Splunk ensures this compatibility for any Splunk-supported apps or add-ons installed in Splunk Cloud Platform before commencing"
                "Splunk Cloud Platform upgrades.",
                "",
                "Splunk does not provide support or maintenance for apps or add-ons published by any party other than Splunk Inc., including third-party developers."
                ""
            ]),
            'developer': ("Developer Supported", [
                "Apps and add-ons published by parties other than Splunk Inc. Any support or maintenance for these apps and add-ons is provided by the developer, whose contact information can be found on the download page.",
                "",
                "Splunk reserves the right to remove the Developer-supported classification of third-party apps and add-ons if the developer is not, in Splunk's determination, fulfilling reasonable obligations for support and maintenance.",
                "",
                "Customers are responsible for engaging directly with the developer of Developer-supported apps and add-ons to ensure proper functionality and version compatibility with the applicable Splunk software. If functional or compatibility issues that may arise are not resolved, customers may be required to uninstall the app or add-on from their Splunk environment in order for Splunk to fulfill support obligations.",
                ""
                "For Splunk Cloud Platform customers, the Service Level Commitment and Service Level Credit in the Splunk Service Level Schedule will not apply for any issues caused by Developer-supported apps or add-ons.",
                ""
            ]),
            'not_supported': ("Not Supported", [
                "Apps and add-ons published either by Splunk or third-party developers. Indicates that no support or maintenance are provided by the publisher. Information from the user community might be available from sources such as Splunk Answers.",
                "",
                "Customers are solely responsible for ensuring proper functionality and version compatibility of Not-supported apps and add-ons with the applicable Splunk software. If unresolvable functional or compatibility issues are encountered, customers may be required to uninstall the app or add-on from their Splunk environment in order for Splunk to fulfill support obligations.",
                "",
                "For Splunk Cloud Platform customers, the Service Level Commitment and Service Level Credit in the Splunk Service Level Schedule will not apply to issues caused by Not-Supported apps or add-ons.",
                ""
            ]),
            'premium': ("Cisco Supported", [
                "Apps and add-ons published by Cisco Inc. that are supported and maintained by Cisco."
                "Cisco will provide customers with active support subscriptions an initial response and acknowledgement"
                "to any support request for these apps or add-ons in accordance with Cisco Support terms."
                "Cisco will also ensure compatibility of Cisco-supported apps and add-ons with future releases of applicable Software."
                "Cisco ensures this compatibility for any Cisco-supported apps or add-ons installed in Cisco Cloud Platform before commencing"
                "Cisco Cloud Platform upgrades.",
                "",
                "Cisco does not provide support or maintenance for apps or add-ons published by any party other than Cisco Inc., including third-party developers."
                ""
            ]),
        }

        section_start = [
            f".. _{host}-splunkbase-inventory:",
            "",
            "*" * max(8, len(section_name) + 2),
            section_name,
            "*" * max(8, len(section_name) + 2),
            "",
            ".. index::",
            "  double: Splunkbase Apps;Inventory",
            "",
            ".. raw:: latex",
            "",
            r"    \begin{small}",
            ""
        ]

        table = [
            ".. csv-table:: Splunkbase App Compatibility",
            "    :header-rows: 1",
            "    :width: 100%",
            "    :class: longtable",
            #"    :widths: 25 5 "
            "",
            "    APP,ID,VERSION,RESULT,LOCAL",
        ]

        section_end = [
            ".. raw:: latex",
            "",
            r"    \end{small}"
        ]

        body = []

        for app in [x for x in MagicReports.splunkbase_apps(results['results']) if not x.get('user')]:
            details = app['details']
            row = [
                f":ref:`{details['appid']} <{details['appid']}>`",
                details['uid'],
                app['version'],
                MagicReports.sb_result(app),
            ]
            table.append("    " + ",".join(map(str, row)))
            body.extend([
                ".. raw:: latex",
                "",
                r"    \begin{nobreaks}\raggedright",
                "",
                f".. _{details['appid']}:",
                "",
                f".. rubric:: {details['title']}",
                "",
                ".. index::",
                f"    single: Splunkbase Apps;{details['title']}",
                f"    single: Splunkbase Apps;{details['appid']}",
                "",
                *[f"{x.rstrip()}\n" for x in details['description'].split('\n') if x ],
                # f"{details['description']}",
                "",
                f"**App Name:** {app.get('name')}",
                "",
                f"**Splunkbase ID:** {details.get('uid')}",
                "",
                f"**Support:** {support_statement[details.get('support')][0] if details.get('support') else 'Check Splunkbase'}",
                "",
                f"**Customer Version:** {app['version']}",
                "",
                f"**Cloud Approved Versions:** {', '.join(app.get('cloud_approved_versions')) if app.get('cloud_approved_versions') else 'None'}",
                "",
                f".. seealso::",
                "",
                f"    `<https://splunkbase.splunk.com/app/{details['uid']}>`_",
                "",
                ".. raw:: latex",
                "",
                r"    \end{nobreaks}",
                ""
                ])

        table.append("")

        return "\n".join(section_start + table + body + section_end)

    @staticmethod
    @trace_wrapper()
    def splunkbase_csv(results: dict):
        """Create a report from the results of the app processing.

        usage:
            with open("any/filename", "w") as f:
                f.write(splunkbase_csv(results))

        OR
            print(splunkbase_csv(results))

        :param results: [description]
        :type results: [type]

        :returns: string
        """

        # outdir = os.path.abspath(outdir)
        # os.makedirs(outdir, exist_ok=True)
        src = results['args']['diag']

        # SPLUNKBASE
        fieldnames = [
            ('HOST', None),
            ('PATH', lambda x: os.path.dirname(x.get('rel_path'))),
            ('APP', lambda x: x.get('name')),
            ('RESULT', lambda x: 'VERSION APPROVED' if x.get('version') in x.get('cloud_approved_versions', []) else ('NO APPROVED VERSION' if len(x.get('cloud_approved_versions', [])) == 0 else 'UPDATE REQUIRED')),
            ('PACKAGE STATUS', lambda x: "\n".join(x.get('package_status', []))),
            ('VETTING STATUS', lambda x: "\n".join(x.get('vetting_status', []))),
            ('MIGRATE',lambda x: "NO" if set(x.get('magic_status', [])).intersection({'APP_EXCLUDED', 'APP_DISABLED'}) else "YES"),
            ('ID', lambda x: x.get('details', {}).get('uid')),
            ('VERSION', lambda x: x.get('version')),
            ('LABEL', lambda x: x.get('label')),
            ('AUTHOR', lambda x: x.get('author')),
            ('CLOUD APPROVED VERSIONS', lambda x: "\n".join(x.get('cloud_approved_versions', []))),
            ('SPLUNKBASE URL', lambda x: f"https://splunkbase.splunk.com/app/{x.get('details',{}).get('uid')}" if x.get('details',{}).get('uid') else None),
            ('VETTING FAILURES', lambda x: x.get('vetting', {}).get('default') if 'APP_VETTING_FAILURE' in x.get('vetting_status',[]) else (x.get('vetting', {}).get('local') if 'LOCAL_VETTING_FAILURE' in x.get('vetting_status', []) else None))
        ]

        with StringIO(newline='') as f:
            writer = csv.DictWriter(f, extrasaction='ignore', fieldnames=[ f[0] for f in fieldnames ], restval='N/A', dialect='excel', quoting=csv.QUOTE_ALL)
            writer.writeheader()
            for app in [x for x in MagicReports.splunkbase_apps(results['results']) if not x.get('user')]:
                logger.debug(app['name'])
                row = {map[0]: map[1](app) for map in fieldnames if map[1]}
                row['HOST'] = src['host']
                writer.writerow(row)

            data = f.getvalue()

        return data

    @staticmethod
    @trace_wrapper()
    def default_csv(results: dict):
        """Create a report from the results of the app processing.

        usage:
            with open("any/filename", "w") as f:
                f.write(splunkbase_csv(results))

        OR
            print(splunkbase_csv(results))

        :param results: [description]
        :type results: [type]

        :returns: string
        """

        # outdir = os.path.abspath(outdir)
        # os.makedirs(outdir, exist_ok=True)
        src = results['args']['diag']

        # DEFAULT
        fieldnames = [
            ('HOST', None),
            ('PATH', lambda x: os.path.dirname(x.get('rel_path'))),
            ('APP', lambda x: x.get('name')),
            ('PACKAGE STATUS', lambda x: "\n".join(x.get('package_status', []))),
            ('VETTING STATUS', lambda x: "\n".join(x.get('vetting_status', []))),
            ('MIGRATE', lambda x: "NO" if set(x.get('magic_status', [])).intersection({'APP_EXCLUDED', 'APP_DISABLED'}) else "YES"),
            ('VERSION', lambda x: x.get('version')),
            ('LABEL', lambda x: x.get('label')),
            ('AUTHOR', lambda x: x.get('author')),
            ('VETTING FAILURES', lambda x: x.get('vetting', {}).get('default') if 'APP_VETTING_FAILURE' in x.get('vetting_status',[]) else (x.get('vetting', {}).get('local') if 'LOCAL_VETTING_FAILURE' in x.get('vetting_status', []) else None))
        ]

        with StringIO(newline='') as f:
            writer = csv.DictWriter(f, extrasaction='ignore', fieldnames=[ f[0] for f in fieldnames ], restval='N/A', dialect='excel', quoting=csv.QUOTE_ALL)
            writer.writeheader()
            for app in [x for x in MagicReports.builtin_apps(results['results']) if not x.get('user')]:
                row = {map[0]: map[1](app) for map in fieldnames if map[1]}
                row['HOST'] = src['host']
                writer.writerow(row)

            data = f.getvalue()

        return data

    @staticmethod
    @trace_wrapper()
    def custom_csv(results: dict):
        """Create a report from the results of the app processing.

        usage:
            with open("any/filename", "w") as f:
                f.write(custom_csv(results))

        OR
            print(custom_csv(results))

        :param results: [description]
        :type results: [type]

        :returns: string
        """

        # outdir = os.path.abspath(outdir)
        # os.makedirs(outdir, exist_ok=True)
        src = results['args']['diag']

        # CUSTOM
        fieldnames = [
            ('HOST', None),
            ('PATH', lambda x: os.path.dirname(x.get('rel_path'))),
            ('APP', lambda x: x.get('name')),
            ('PACKAGE STATUS', lambda x: "\n".join(x.get('package_status', []))),
            ('VETTING STATUS', lambda x: "\n".join(x.get('vetting_status', []))),
            ('MIGRATE',lambda x: "NO" if set(x.get('magic_status', [])).intersection({'APP_EXCLUDED', 'APP_DISABLED'}) else "YES"),
            ('VERSION', lambda x: x.get('version')),
            ('LABEL', lambda x: x.get('label')),
            ('AUTHOR', lambda x: x.get('author')),
            ('VETTING FAILURES', lambda x: "\n".join(x.get('vetting', {}).get('default',[]).split("\n")) if 'APP_VETTING_FAILURE' in x.get('vetting_status',[]) else (x.get('vetting', {}).get('local') if 'LOCAL_VETTING_FAILURE' in x.get('vetting_status', []) else None))
        ]

        with StringIO(newline='') as f:
            writer = csv.DictWriter(f, extrasaction='ignore', fieldnames=[ f[0] for f in fieldnames ], restval='N/A', dialect='excel', quoting=csv.QUOTE_ALL)
            writer.writeheader()
            for app in [x for x in MagicReports.custom_apps(results['results']) if not x.get('user')]:
                row = {map[0]: map[1](app) for map in fieldnames if map[1]}
                row['HOST'] = src['host']
                writer.writerow(row)

            data = f.getvalue()

        return data

    @staticmethod
    @trace_wrapper()
    def es_csv(results: dict):
        """Create a report from the results of the app processing.

        usage:
            with open("any/filename", "w") as f:
                f.write(splunkbase_csv(results))

        OR
            print(splunkbase_csv(results))

        :param results: [description]
        :type results: [type]

        :returns: string
        """

        # outdir = os.path.abspath(outdir)
        # os.makedirs(outdir, exist_ok=True)
        src = results['args']['diag']

        # DEFAULT
        fieldnames = [
            ('HOST', None),
            ('PATH', lambda x: os.path.dirname(x.get('rel_path'))),
            ('APP', lambda x: x.get('name')),
            ('PACKAGE STATUS', lambda x: "\n".join(x.get('package_status', []))),
            ('VETTING STATUS', lambda x: "\n".join(x.get('vetting_status', []))),
            ('MIGRATE', lambda x: "NO" if set(x.get('magic_status', [])).intersection({'APP_EXCLUDED', 'APP_DISABLED'}) else "YES"),
            ('VERSION', lambda x: x.get('version')),
            ('LABEL', lambda x: x.get('label')),
            ('AUTHOR', lambda x: x.get('author')),
            ('VETTING FAILURES', lambda x: x.get('vetting', {}).get('default') if 'APP_VETTING_FAILURE' in x.get('vetting_status',[]) else (x.get('vetting', {}).get('local') if 'LOCAL_VETTING_FAILURE' in x.get('vetting_status', []) else None))
        ]

        with StringIO(newline='') as f:
            writer = csv.DictWriter(f, extrasaction='ignore', fieldnames=[ f[0] for f in fieldnames ], restval='N/A', dialect='excel', quoting=csv.QUOTE_ALL)
            writer.writeheader()
            for app in [x for x in MagicReports.es_apps(results['results']) if not x.get('user')]:
                row = {map[0]: map[1](app) for map in fieldnames if map[1]}
                row['HOST'] = src['host']
                writer.writerow(row)

            data = f.getvalue()

        return data

    @staticmethod
    @trace_wrapper()
    def exchange_csv(results: dict):
        """Create a report from the results of the app processing.

        usage:
            with open("any/filename", "w") as f:
                f.write(splunkbase_csv(results))

        OR
            print(splunkbase_csv(results))

        :param results: [description]
        :type results: [type]

        :returns: string
        """

        # outdir = os.path.abspath(outdir)
        # os.makedirs(outdir, exist_ok=True)
        src = results['args']['diag']

        # DEFAULT
        fieldnames = [
            ('HOST', None),
            ('PATH', lambda x: os.path.dirname(x.get('rel_path'))),
            ('APP', lambda x: x.get('name')),
            ('PACKAGE STATUS', lambda x: "\n".join(x.get('package_status', []))),
            ('VETTING STATUS', lambda x: "\n".join(x.get('vetting_status', []))),
            ('MIGRATE',lambda x: "NO" if set(x.get('magic_status', [])).intersection({'APP_EXCLUDED', 'APP_DISABLED'}) else "YES"),
            ('VERSION', lambda x: x.get('version')),
            ('LABEL', lambda x: x.get('label')),
            ('AUTHOR', lambda x: x.get('author')),
            ('VETTING FAILURES', lambda x: x.get('vetting', {}).get('default') if 'APP_VETTING_FAILURE' in x.get('vetting_status',[]) else (x.get('vetting', {}).get('local') if 'LOCAL_VETTING_FAILURE' in x.get('vetting_status', []) else None))
        ]

        with StringIO(newline='') as f:
            writer = csv.DictWriter(f, extrasaction='ignore', fieldnames=[ f[0] for f in fieldnames ], restval='N/A', dialect='excel', quoting=csv.QUOTE_ALL)
            writer.writeheader()
            for app in [x for x in MagicReports.exchange_apps(results['results']) if not x.get('user')]:
                row = {map[0]: map[1](app) for map in fieldnames if map[1]}
                row['HOST'] = src['host']
                writer.writerow(row)

            data = f.getvalue()

        return data

    @staticmethod
    @trace_wrapper()
    def itsi_csv(results: dict):
        """Create a report from the results of the app processing.

        usage:
            with open("any/filename", "w") as f:
                f.write(splunkbase_csv(results))

        OR
            print(splunkbase_csv(results))

        :param results: [description]
        :type results: [type]

        :returns: string
        """

        # outdir = os.path.abspath(outdir)
        # os.makedirs(outdir, exist_ok=True)
        src = results['args']['diag']

        # DEFAULT
        fieldnames = [
            ('HOST', None),
            ('PATH', lambda x: os.path.dirname(x.get('rel_path'))),
            ('APP', lambda x: x.get('name')),
            ('PACKAGE STATUS', lambda x: "\n".join(x.get('package_status', []))),
            ('VETTING STATUS', lambda x: "\n".join(x.get('vetting_status', []))),
            ('MIGRATE', lambda x: "NO" if set(x.get('magic_status', [])).intersection({'APP_EXCLUDED', 'APP_DISABLED'}) else "YES"),
            ('VERSION', lambda x: x.get('version')),
            ('LABEL', lambda x: x.get('label')),
            ('AUTHOR', lambda x: x.get('author')),
            ('VETTING FAILURES', lambda x: x.get('vetting', {}).get('default') if 'APP_VETTING_FAILURE' in x.get('vetting_status',[]) else (x.get('vetting', {}).get('local') if 'LOCAL_VETTING_FAILURE' in x.get('vetting_status', []) else None))
        ]

        with StringIO(newline='') as f:
            writer = csv.DictWriter(f, extrasaction='ignore', fieldnames=[ f[0] for f in fieldnames ], restval='N/A', dialect='excel', quoting=csv.QUOTE_ALL)
            writer.writeheader()
            for app in [x for x in MagicReports.itsi_apps(results['results']) if not x.get('user')]:
                row = {map[0]: map[1](app) for map in fieldnames if map[1]}
                row['HOST'] = src['host']
                writer.writerow(row)

            data = f.getvalue()

        return data


    @staticmethod
    @trace_wrapper()
    def tar_hashes_csv(results: dict):

        src = results['args']['diag']

        # DEFAULT
        fieldnames = [
            ('HOST', None),
            ('PATH', lambda x: os.path.dirname(x.get('rel_path'))),
            ('APP', lambda x: x.get('name')),
            ('DEFAULT_HASH', lambda x: x.get("app_tar_hash")),
            ('LOCAL_HASH', lambda x: x.get("local_tar_hash")),
        ]

        with StringIO(newline='') as f:
            writer = csv.DictWriter(f, extrasaction='ignore', fieldnames=[ f[0] for f in fieldnames ], restval='N/A', dialect='excel', quoting=csv.QUOTE_ALL)
            writer.writeheader()
            for app in [x for x in MagicReports.all_app_results(results['results']) if not x.get('user')]:
                row = {map[0]: map[1](app) for map in fieldnames if map[1]}
                row['HOST'] = src['host']
                writer.writerow(row)

            data = f.getvalue()

        return data

    @staticmethod
    def create_index_csv(results: dict):
        return [x for x in [x for x in MagicReports.summary_results(results) if type(x) is dict] if x['flavor'] == 'custom']

    @staticmethod
    def create_ss_csv(results: dict):
        return [x for x in [x for x in MagicReports.summary_results(results) if type(x) is dict] if x['flavor'] == 'custom']

    @staticmethod
    def create_dma_csv(results: dict):
        return [x for x in [x for x in MagicReports.summary_results(results) if type(x) is dict] if x['flavor'] == 'custom']

    @staticmethod
    @trace_wrapper()
    def create_acs_splunkbase(results: dict):
        result = None
        dedup = []
        for app in sorted([x['details'] for x in MagicReports.splunkbase_apps(results['results']) if not x.get('user') and not set(x.get('magic_status', [])).intersection({'APP_EXCLUDED', 'APP_DISABLED'}) and x['details']['cloud_versions']], key=lambda x: x['uid']):
            if not result:
                result = {'apps': []}
            if app['uid'] not in dedup:
                dedup.append(app['uid'])
                result['apps'].append({'delete this line before install': app['appid'], 'id': app['uid'], 'version': (lambda x: x[0]['title'] if len(x) == 1 else 'choose only one: ' + str([a['title'] for a in x]))(app['cloud_versions']), 'license': app['license_url']})

        return result

    @staticmethod
    @trace_wrapper()
    def vetting_local(results: dict):

        result = []

        for app in [AppResult(x) for x in MagicReports.all_app_results(results['results']) if not x.get('user')]:
            # get the vetting result text

            try:
                l_vetting = re_vet_result.search(app.vetting.get('local', "")).groupdict()
            except AttributeError:
                continue

            failures = l_vetting['msg'].strip().split("\n")
            if failures != ["A default value of 25 for max-messages will be used."]:
                status = "FAILED VETTING"
            else:
                status = "PASSED VETTING"

            summary = l_vetting['summary'].strip().split("\n")            

            text = "\n".join([
                f"name: {app.name}",
                f"version: {app.version}",
                status,
                "",
                f"tar file: {app.local_tar}"
                "",
                *failures[1:],
                "",
                *summary
            ])

            result.append({"meta": f"{status.replace(' ', '_')}-{app.rel_path.replace(os.sep, '-')}-local.txt", "text": text.strip()})

        return result

    @staticmethod
    @trace_wrapper()
    def vetting_users(results: dict):

        result = []

        for app in [AppResult(x) for x in MagicReports.all_app_results(results['results']) if x.get('user')]:
            # get the vetting result text

            try:
                l_vetting = re_vet_result.search(app.vetting.get('local', "")).groupdict()
            except AttributeError:
                continue
            
            failures = l_vetting['msg'].strip().split("\n")
            if failures != ["A default value of 25 for max-messages will be used."]:
                status = "FAILED VETTING"
            else:
                status = "PASSED VETTING"

            summary = l_vetting['summary'].strip().split("\n")

            text = "\n".join([
                f"name: {app.rel_path}",
                f"version: {app.version}",
                status,
                "",
                *failures[1:],
                "",
                *summary
            ])

            result.append({"meta": f"{status.replace(' ', '_')}-{app.rel_path.replace(os.sep, '-')}.txt", "text": text.strip()})

        return result