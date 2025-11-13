import hashlib
import json
import logging
import os
import re
import shutil

from splunk_ps_tools.common import GLOBAL, trace_wrapper
from splunk_ps_tools.common.utils import dir_checksum
from splunk_ps_tools.magic_script.classes.conf_parser import SplunkConfParser
from splunk_ps_tools.magic_script.confs import *  # noqa: F403
from splunk_ps_tools.magic_script.constraints import (
    DIR_MODE,
    FILE_MODE,
    disallowed_conf_files,
    re_garbage_meta_stanzas,
)
from splunk_ps_tools.magic_script.utils import nullif, write_conf

from ._exceptions import *

logger = logging.getLogger(__name__)
debug = logger.debug

class AppResult():
    
    @trace_wrapper()
    def __init__(self, name, flavor, category, user):
        self.__dict__.update({
            "name": name,
            "flavor": flavor,
            "category": category,
            "user": user,
        })
        
    def update(self, value : dict):
        self.__dict__.update(value)
        
    @property
    def is_user(self):
        return self.__dict__.get('user')
    
    @property
    def is_splunkbase(self):
        return self.__dict__.get('flavor') == 'splunkbase'
    
    @property
    def is_private(self):
        return self.__dict__.get('flavor') in ['custom', 'private']
    
    @property
    def is_default(self):
        return self.__dict__.get('flavor') == 'builtin' and 'category' == 'default'
    
    @property
    def is_premium(self):
        return self.__dict__.get('flavor') == 'builtin' and 'category' != 'default'
    
    @property
    def is_es(self):
        return self.is_premium
    
    def __getattribute__(self, name):
        return self.__dict__.get(name)
    

class AppMagic:
    from splunk_ps_tools.splunkbase import Splunkbase

    sb_session = Splunkbase()

    views = ["data", "ui", "views"]
    panels = ["data", "ui", "panels"]
    html = ["data", "ui", "html"]
    nav = ["data", "ui", "nav"]
    alerts = ["data", "ui", "alerts"]
    models = ["data", "models"]

    SAVEDSEARCHES_REST = r"""curl -X POST -k -u ${{STACK_USERNAME}}:${{STACK_PASSWORD}} https://${{TARGET}}/servicesNS/{username}/{appname}/saved/searches/{searchname} -d is_scheduled=1"""
    DATAMODEL_REST = r"""curl -X POST -k -u ${{STACK_USERNAME}}:${{STACK_PASSWORD}} https://${{TARGET}}/servicesNS/{username}/{appname}/datamodel/model/{modelname} --data-urlencode acceleration='{values}' """
    # DIGEST = hashlib.blake2b
    DIGEST = hashlib.md5

    @trace_wrapper()
    def __init__(self, data, args):
        self.data = data
        self.args = args
        self.etc = args.etc
        self.classic = args.classic
        self.start_time = args.start_time
        self.package = args.package
        self.appinspect = args.appinspect
        self.write_default = bool(
            (self.flavor == "custom" or self.category == "archived_splunkbase")
            and not self.user
        )
        if os.path.isfile(os.path.join(self.etc, self.path_from_etc, ".hash")):
            with open(os.path.join(self.etc, self.path_from_etc, ".hash"), "r") as f:
                self.old_hash = f.read()
        else:
            self.old_hash = None

        self.start_hash = dir_checksum(
            os.path.join(self.etc, self.path_from_etc), AppMagic.DIGEST
        )
        self.end_hash = self.start_hash
        self.rest_dma = []
        self.rest_ss = []
        self.rest_role = []

        self.__dict__.update(
            {
                "result": {
                    "name": self.app_name,
                    "flavor": self.flavor,
                    "category": self.category,
                    "user": self.user,
                    "magic_status": [],
                    "package_status": [],
                    "vetting_status": [],
                    "rel_path": self.path_from_etc,
                    "version": None,
                    "author": None,
                    "cloud_approved_versions": [x[0] for x in self.cloud_versions],
                    "confs": {k: {} for k in self.all_confs},
                    "navs": {k: {} for k in self.all_navs},
                    "views": {k: {} for k in self.all_views},
                    "panels": {k: {} for k in self.all_panels},
                    "htmls": {k: {} for k in self.all_htmls},
                    "models": {k: {} for k in self.all_models},
                    "alerts": {k: {} for k in self.all_alerts},
                    "lookups": None,
                    "meta": {},
                    "metas": {k: {} for k in self.all_metas},
                    "status": None,
                    "vetting": {}
                }
            }
        )
        if self.details:
            self.result['details'] = self.details

        debug(self.__str__())

    ##################################################
    # STATIC METHODS
    ##################################################

    @staticmethod
    @trace_wrapper()
    def create_app_tar(
        src_path: str,
        dest_path: str,
        app_name: str,
        app_version: str,
        path_from_etc: str
    ):
        import os
        import tarfile

        warnings = set()
        errors = set()
        info = set()

        # if hash:
        #     suffix = f".{hash[:8]}.tgz"
        # else:
        #     suffix = ".tgz"

        hash = dir_checksum(src_path, AppMagic.DIGEST)

        suffix = ".tgz"

        tarfile_name = "-".join([*path_from_etc.split(os.sep),
                                app_version, hash[:6]]) + suffix
        debug(tarfile_name)

        vet_tar = os.path.join(dest_path, tarfile_name)
        with tarfile.open(vet_tar, "w:gz") as f:
            try:
                f.add(src_path, arcname=app_name, recursive=True)
            except FileNotFoundError:
                pass

        if os.path.isfile(vet_tar):
            # with tarfile.open(vet_tar, "r:gz") as f:
            #     for file in f.getnames():
            #         debug(file)

            # shutil.copyfile(vet_tar, os.path.basename(vet_tar))

            return vet_tar, hash
        
    @staticmethod
    def create_victoria_tar(
        app_name: str,

    ):
        pass

    @staticmethod
    @trace_wrapper()
    def fix_rbac(d_conf, l_conf):
        re_access = re.compile(
            r"(?:read\s*:\s*\[(?P<read>[^\]]*)\])|(?:write\s*:\s*\[(?P<write>[^\]]*)\])"
        )

        l_conf = d_conf + l_conf

        for confObj in [d_conf, l_conf]:
            for section in [
                s for s in confObj.sections() if confObj.has_option(s, "access")
            ]:
                access = [
                    m.groupdict()
                    for m in re_access.finditer(confObj.get(section, "access"))
                ]
                if access:
                    try:
                        read = next(
                            a["read"] for a in access if a.get("read") is not None
                        )
                    except StopIteration:
                        read = None

                    if read:
                        read = [x.strip() for x in read.strip().split(",")]
                        # if set(read).difference({'admin', 'sc_admin'}):
                        #     # remove redundant admin and sc_admin from read
                        #     # unless they are the only roles allowed
                        #     read = set(read).difference({'admin', 'sc_admin'})
                        # elif :
                        if "admin" in read:
                            read = sorted(set(read).union(
                                {"admin", "sc_admin"}))
                        else:
                            read = sorted(set(read))
                        if "*" in read:
                            read = ["*"]
                        read_str = f"read : [ {', '.join(read)} ]"
                    else:
                        read_str = None

                    try:
                        write = next(
                            a["write"] for a in access if a.get("write") is not None
                        )
                    except StopIteration:
                        write = None

                    if write:
                        write = [x.strip() for x in write.strip().split(",")]
                        if section == "app" or "admin" in write:
                            write = sorted(set(write).union(
                                {"admin", "sc_admin"}))
                        else:
                            write = sorted(set(write))
                        if "*" in write:
                            write = ["*"]
                        write_str = f"write : [ {', '.join(write)} ]"
                    else:
                        write_str = None

                    confObj.set(
                        section,
                        "access",
                        ", ".join([x for x in [read_str, write_str] if x]),
                    )

                else:
                    confObj.remove_option(section, access)
                    continue

        l_conf = l_conf - d_conf

        return d_conf, l_conf

    @staticmethod
    @trace_wrapper()
    def fix_other(path: str, user=False):
        warnings = set()
        errors = set()
        info = set()  # noqa: F841

        result = {}

        for full_path, basedir in [(os.path.join(path, d), d) for d in os.listdir(path) if os.path.isdir(os.path.join(path, d))]:

            debug(f"found {basedir}")
            if (os.stat(full_path).st_mode & DIR_MODE) != DIR_MODE:
                warnings = warnings.union(
                    {f"Incorrect Directory Permissions: '{basedir}' corrected"}
                )
                os.chmod(full_path, DIR_MODE)

            if basedir in ["appserver", "static"]:
                debug("processing %s", basedir)
                if user:
                    warnings = warnings.union(
                        {f"Unexpected User Directory: '{basedir}' removed"}
                    )
                    shutil.rmtree(full_path)
                    continue

                for root, dirs, files in os.walk(full_path):
                    for dir in [os.path.join(root, d) for d in dirs]:
                        if (os.stat(dir).st_mode & DIR_MODE) != DIR_MODE:
                            warnings = warnings.union(
                                {f"Incorrect Directory Permissions: '{dir}' corrected"}
                            )
                            os.chmod(dir, DIR_MODE)

                    for file in [os.path.join(root, f) for f in files]:
                        if (os.stat(file).st_mode & FILE_MODE) != FILE_MODE:
                            warnings = warnings.union(
                                {f"Incorrect File Permissions: '{file}' corrected"}
                            )
                            os.chmod(dir, FILE_MODE)

            elif basedir in ["lookups"]:
                debug("processing lookups")
                for file, filename in [(os.path.join(full_path, f), f) for f in os.listdir(full_path)]:
                    if os.path.isdir(file):
                        warnings = warnings.union(
                            {f"Prohibited Directory: '{os.path.join(basedir, filename)}' removed"}
                        )
                        shutil.rmtree(file)

                    else:
                        filestats = os.stat(file)
                        file_mode = filestats.st_mode
                        file_size_mb = filestats.st_size / (1024 * 1024)

                        if (file_mode & FILE_MODE) != FILE_MODE:
                            warnings = warnings.union(
                                {f"Incorrect File Permissions: '{filename}' corrected"}
                            )
                            os.chmod(file, FILE_MODE)

                        extension = filename.split('.')[-1]
                        if extension == filename:
                            extension = None

                        if extension not in ['csv', 'mlmodel']:
                            warnings = warnings.union(
                                {f"Unexpected File: '{filename}' found with extension '{extension}'"}
                            )
                        if file_size_mb > 2000:
                            warnings = warnings.union(
                                {f"Ginormous Lookup File: '{filename}' with size '{file_size_mb:,.0f} MB' found"}
                            )
                        elif file_size_mb > 1000:
                            warnings = warnings.union(
                                {f"Massive Lookup File: '{filename}' with size '{file_size_mb:,.0f} MB' found"}
                            )
                        elif file_size_mb > 500:
                            warnings = warnings.union(
                                {f"Sizable Lookup File: '{filename}' with size '{file_size_mb:.0f} MB' found"}
                            )
                        elif filestats.st_size == 0:
                            warnings = warnings.union(
                                {f"Empty Lookup File: '{filename}' with size '0 Bytes' found"}
                            )

            elif basedir in ["bin", "lib"]:
                debug("processing %s", basedir)
                if user:
                    warnings = warnings.union(
                        {f"Unexpected User Directory: '{basedir}' removed"}
                    )
                    shutil.rmtree(full_path)
                    continue

                for root, dirs, files in os.walk(full_path):
                    for dir in [os.path.join(root, d) for d in dirs]:
                        if (os.stat(dir).st_mode & DIR_MODE) != DIR_MODE:
                            warnings = warnings.union(
                                {f"Incorrect Directory Permissions: '{dir}' corrected"}
                            )
                            os.chmod(dir, DIR_MODE)

                    for file in [os.path.join(root, f) for f in files]:
                        if (os.stat(file).st_mode & FILE_MODE) != FILE_MODE:
                            warnings = warnings.union(
                                {f"Incorrect File Permissions: '{file}' corrected"}
                            )
                            # fix permissions, but keep the executable bit if present
                            os.chmod(
                                file, (os.stat(file).st_mode | FILE_MODE) & 0o700)

            elif re.match(r"readme", basedir, flags=re.IGNORECASE):
                if os.path.isfile(full_path):
                    errors = errors.union(
                        {f"Possible Conflict: '{basedir}' is a file, should be a directory"}
                    )

            else:
                debug("processing %s", basedir)
                for root, dirs, files in os.walk(full_path):
                    for dir in [os.path.join(root, d) for d in dirs]:
                        if (os.stat(dir).st_mode & DIR_MODE) != DIR_MODE:
                            warnings = warnings.union(
                                {f"Incorrect Directory Permissions: '{dir}' corrected"}
                            )
                            os.chmod(dir, DIR_MODE)

                    for file in [os.path.join(root, f) for f in files]:
                        if (os.stat(file).st_mode & FILE_MODE) != FILE_MODE:
                            warnings = warnings.union(
                                {f"Incorrect File Permissions: '{file}' corrected"}
                            )
                            os.chmod(dir, FILE_MODE)

        if warnings:
            result.update({"warnings": sorted(warnings)})

        if errors:
            result.update({"errors": sorted(errors)})

        return result

    @staticmethod
    @trace_wrapper()
    def repair_xml(root):
        from lxml import etree as ET

        import splunk_ps_tools.magic_script.dashboards as db

        warnings = set()
        errors = set()
        info = set({"Cosmetic: Prettified"})
        keys = set()
        index_ref = set()

        xml_result = [
            "Processed by The Magic Script",
            f"Version: {GLOBAL.__version__}",
        ]

        # root.insert(0, ET.Comment(f"Processed by The Magic Script"))
        # root.insert(1, ET.Comment(f"Version: {GLOBAL.__version__}"))

        warnings, errors, info = map(
            lambda x, y: x.union(y), db.fix_version(root), [
                warnings, errors, info]
        )
        warnings, errors, info = map(
            lambda x, y: x.union(y),
            db.process_afterLabel(root),
            [warnings, errors, info],
        )
        warnings, errors, info = map(
            lambda x, y: x.union(y),
            db.process_beforeLabel(root),
            [warnings, errors, info],
        )
        warnings, errors, info = map(
            lambda x, y: x.union(y), db.process_height(root), [
                warnings, errors, info]
        )
        warnings, errors, info = map(
            lambda x, y: x.union(y),
            db.process_populatingSearch(root),
            [warnings, errors, info],
        )
        warnings, errors, info = map(
            lambda x, y: x.union(y),
            db.process_searchName(root),
            [warnings, errors, info],
        )
        warnings, errors, info = map(
            lambda x, y: x.union(y),
            db.process_searchPostProcess(root),
            [warnings, errors, info],
        )
        warnings, errors, info = map(
            lambda x, y: x.union(y),
            db.process_searchString(root),
            [warnings, errors, info],
        )
        warnings, errors, info = map(
            lambda x, y: x.union(y),
            db.process_searchTemplate(root),
            [warnings, errors, info],
        )
        warnings, errors, info = map(
            lambda x, y: x.union(y), db.process_seed(root), [
                warnings, errors, info]
        )
        warnings, errors, info = map(
            lambda x, y: x.union(y),
            db.process_refresh_auto_interval(root),
            [warnings, errors, info],
        )
        warnings, errors, info = map(
            lambda x, y: x.union(y), db.comment_options(root), [
                warnings, errors, info]
        )
        warnings, errors, info = map(
            lambda x, y: x.union(y), db.fix_earliest(root), [
                warnings, errors, info]
        )
        warnings, errors, info = map(
            lambda x, y: x.union(y), db.fix_latest(root), [
                warnings, errors, info]
        )
        warnings, errors, info = map(
            lambda x, y: x.union(y), db.comment_modules(root), [
                warnings, errors, info]
        )

        warnings, errors, info, index_ref, keys = map(
            lambda x, y: x.union(y),
            db.all_searches(root),
            [warnings, errors, info, index_ref, keys],
        )

        for element in [
            x for x in root.iter() if x.tail and not nullif(x.tail.strip(), "")
        ]:
            element.tail = None

        # for element in [ x for x in root.iter() if x.text is None ]:
        #     element.text = ''

        if warnings:
            xml_result.append("Warnings:")
            for line in sorted(warnings):
                xml_result.append(f"{' ' * 2}{line.replace('--', '&#45;&#45;')}")
        if errors:
            xml_result.append("Errors:")
            for line in sorted(errors):
                xml_result.append(f"{' ' * 2}{line.replace('--', '&#45;&#45;')}")
        if info:
            xml_result.append("Info:")
            for line in sorted(info):
                xml_result.append(f"{' ' * 2}{line.replace('--', '&#45;&#45;')}")

        # include the messages as comments in the actual xml document
        root.insert(0, ET.Comment("\n".join(["\n", *xml_result, "\n"])))

        result = {"status": f"processed by {__name__}"}

        if warnings:
            result.update({"warnings": sorted(warnings)})
        if errors:
            result.update({"errors": sorted(errors)})
        if info:
            result.update({"info": sorted(info)})
        if index_ref:
            result.update({"index_ref": sorted(index_ref)})
        if keys:
            result.update({"keys": sorted(keys)})

        return result

    @staticmethod
    @trace_wrapper()
    def url_trim(section):
        from urllib.parse import quote, unquote

        @trace_wrapper()
        def safe_quote(string):
            return quote(string, safe="")

        return "/".join(
            map(safe_quote, [x.strip()
                for x in map(unquote, section.split("/"))])
        )

    def __str__(self):
        return str(self.__dict__)

    def create_merged_tar(self):
        pass

    def create_local_tar(self):
        pass

    # APP CONF
    # @trace_wrapper()
    # def get_all_app_confs(self, locals_only=False):

    #     return sorted(
    #         [
    #             x
    #             for x in list(
    #                 set(self.get_default_app_conf()).intersection(
    #                     self.get_local_app_conf()
    #                 )
    #             )
    #             if x == "app.conf"
    #         ]
    #     )

        # if locals_only:
        # return sorted(
        #     [
        #         x
        #         for x in list(
        #             set(self.get_default_app_conf()).intersection(
        #                 self.get_local_app_conf()
        #             )
        #         )
        #         if x == "app.conf"
        #     ]
        # )
        # else:
        #     return sorted(
        #         [
        #             x
        #             for x in list(
        #                 set(self.get_default_app_conf()).union(
        #                     self.get_local_app_conf()
        #                 )
        #             )
        #             if x == "app.conf"
        #         ]
        #     )

    @trace_wrapper()
    def get_default_app_conf(self):
        if os.path.isfile(self.app_conf_default_path):
            return SplunkConfParser().load(self.app_conf_default_path, source=os.path.join('default', 'app.conf'))
        else:
            return SplunkConfParser()
        # try:
        #     return [
        #         (x, "local", os.path.join(self.app_conf_default_path, x))
        #         for x in os.listdir(self.app_conf_default_path)
        #         if os.path.isfile(os.path.join(self.app_conf_default_path, x))
        #         and x == "app.conf"
        #     ]
        # except FileNotFoundError:
        #     return []

    @trace_wrapper()
    def get_local_app_conf(self):
        if os.path.isfile(self.app_conf_local_path):
            return SplunkConfParser().load(self.app_conf_local_path, source=os.path.join('local', 'app.conf'))
        else:
            return SplunkConfParser()

        #     return SplunkConfParser().load(os.path.join(self.app_conf_local_path, "app.conf"))
        #         (x, "local", os.path.join(self.app_conf_local_path, x))
        #         for x in os.listdir(self.app_conf_local_path)
        #         if os.path.isfile(os.path.join(self.app_conf_local_path, x))
        #         and x == "app.conf"
        #     ]
        # except FileNotFoundError:
        #     return []

    # METAS
    @property
    def all_metas(self):
        if "metas" not in self.__dict__:
            self.get_all_metas(
                locals_only=self.user or self.app_name == "system")

        return self.metas.keys()

    @trace_wrapper()
    def get_all_metas(self, locals_only=False):
        if "metas" not in self.__dict__:
            self.__dict__.update({"metas": {}})

        if locals_only:
            for name, key, path in sorted(
                [x for x in self.get_local_meta() if x[0].endswith(".meta")],
                key=lambda a: a[0],
            ):
                if name in self.metas:
                    self.metas[name].update(
                        {key: SplunkConfParser().load(path, source=os.path.join(key, name))})
                else:
                    self.metas[name] = {key: SplunkConfParser().load(path, source=os.path.join(key, name))}
        else:
            for name, key, path in sorted(
                [
                    x
                    for x in list(
                        set(self.get_default_meta()).union(
                            self.get_local_meta())
                    )
                    if x[0].endswith(".meta")
                ],
                key=lambda a: a[0],
            ):
                if name in self.metas:
                    self.metas[name].update(
                        {key: SplunkConfParser().load(path, source=os.path.join(key, name))})
                else:
                    self.metas[name] = {key: SplunkConfParser().load(path, source=os.path.join(key, name))}

    @trace_wrapper()
    def get_default_meta(self):
        try:
            return [
                (x, "default", os.path.join(self.default_meta_path, x))
                for x in os.listdir(self.default_meta_path)
                if os.path.isfile(os.path.join(self.default_meta_path, x))
                and x == "default.meta"
            ]
        except FileNotFoundError:
            return []

    def get_local_meta(self):
        try:
            return [
                (x, "local", os.path.join(self.local_meta_path, x))
                for x in os.listdir(self.local_meta_path)
                if os.path.isfile(os.path.join(self.local_meta_path, x))
                and x == "local.meta"
            ]
        except FileNotFoundError:
            return []

    # CONFS
    @property
    def all_confs(self):
        if "confs" not in self.__dict__:
            self.get_all_confs(
                locals_only=self.user or self.app_name == "system")

        return self.confs.keys()

    # @parsing_wrapper
    def get_all_confs(self, locals_only=False):
        if "confs" not in self.__dict__:
            self.__dict__.update({"confs": {}})

        if locals_only:
            for name, key, path in sorted(
                [x for x in self.get_local_confs() if x[0].endswith(".conf")],
                key=lambda a: a[0],
            ):
                if name in self.confs:
                    allow_no_value = name == "app.conf"
                    self.confs[name].update(
                        {
                            key: SplunkConfParser(allow_no_value=allow_no_value).load(
                                path, source=os.path.join(key, name)
                            )
                        }
                    )
                else:
                    allow_no_value = name == "app.conf"
                    self.confs[name] = {
                        key: SplunkConfParser(
                            allow_no_value=allow_no_value).load(path, source=os.path.join(key, name))
                    }
        else:
            for name, key, path in sorted(
                [
                    x
                    for x in list(
                        set(self.get_default_confs()).union(
                            self.get_local_confs())
                    )
                    if x[0].endswith(".conf")
                ],
                key=lambda a: a[0],
            ):
                if name in self.confs:
                    allow_no_value = name == "app.conf"
                    self.confs[name].update(
                        {
                            key: SplunkConfParser(allow_no_value=allow_no_value).load(
                                path, source=os.path.join(key, name)
                            )
                        }
                    )
                else:
                    allow_no_value = name == "app.conf"
                    self.confs[name] = {
                        key: SplunkConfParser(
                            allow_no_value=allow_no_value).load(path, source=os.path.join(key, name))
                    }

    def get_default_confs(self):
        try:
            return [
                (x, "default", os.path.join(self.app_default_path, x))
                for x in os.listdir(self.app_default_path)
                if os.path.isfile(os.path.join(self.app_default_path, x))
            ]
        except FileNotFoundError:
            return []

    def get_local_confs(self):
        try:
            return [
                (x, "local", os.path.join(self.app_local_path, x))
                for x in os.listdir(self.app_local_path)
                if os.path.isfile(os.path.join(self.app_local_path, x))
            ]
        except FileNotFoundError:
            return []

    # VIEWS

    @property
    def all_views(self):
        if "views" not in self.__dict__:
            self.get_all_views(
                locals_only=self.user or self.app_name == "system")

        return self.views.keys()

    def get_all_views(self, locals_only=False):
        if "views" not in self.__dict__:
            self.__dict__.update({"views": {}})

        if locals_only:
            for name, key, path in sorted(
                [x for x in self.get_local_views() if x[0].endswith(".xml")]
            ):
                if name in self.views:
                    self.views[name].update({key: path})
                else:
                    self.views[name] = {key: path}
        else:
            for name, key, path in sorted(
                [
                    x
                    for x in list(
                        set(self.get_default_views()).union(
                            self.get_local_views())
                    )
                    if x[0].endswith(".xml")
                ]
            ):
                if name in self.views:
                    self.views[name].update({key: path})
                else:
                    self.views[name] = {key: path}

    def get_default_views(self):
        path = os.path.join(self.app_default_path, *AppMagic.views)
        try:
            return [
                (x, "default", os.path.join(path, x))
                for x in os.listdir(path)
                if os.path.isfile(os.path.join(path, x))
            ]
        except FileNotFoundError:
            return []

    def get_local_views(self):
        path = os.path.join(self.app_local_path, *AppMagic.views)
        try:
            return [
                (x, "local", os.path.join(path, x))
                for x in os.listdir(path)
                if os.path.isfile(os.path.join(path, x))
            ]
        except FileNotFoundError:
            return []

    # MODELS

    @property
    def all_models(self):
        if "models" not in self.__dict__:
            self.get_all_models(
                locals_only=self.user or self.app_name == "system")

        return self.models.keys()

    def get_all_models(self, locals_only=False):
        if "models" not in self.__dict__:
            self.__dict__.update({"models": {}})

        if locals_only:
            for name, key, path in sorted(
                [x for x in self.get_local_models() if x[0].endswith(".json")]
            ):
                if name in self.views:
                    self.models[name].update({key: path})
                else:
                    self.models[name] = {key: path}
        else:
            for name, key, path in sorted(
                [
                    x
                    for x in list(
                        set(self.get_default_models()).union(
                            self.get_local_models())
                    )
                    if x[0].endswith(".json")
                ]
            ):
                if name in self.views:
                    self.models[name].update({key: path})
                else:
                    self.models[name] = {key: path}

    def get_default_models(self):
        path = os.path.join(self.app_default_path, *AppMagic.models)
        try:
            return [
                (x, "default", os.path.join(path, x))
                for x in os.listdir(path)
                if os.path.isfile(os.path.join(path, x))
            ]
        except FileNotFoundError:
            return []

    def get_local_models(self):
        path = os.path.join(self.app_local_path, *AppMagic.models)
        try:
            return [
                (x, "local", os.path.join(path, x))
                for x in os.listdir(path)
                if os.path.isfile(os.path.join(path, x))
            ]
        except FileNotFoundError:
            return []

    # PANELS
    @property
    def all_panels(self):
        if "panels" not in self.__dict__:
            self.get_all_panels(
                locals_only=self.user or self.app_name == "system")

        return self.panels.keys()

    def get_all_panels(self, locals_only=False):
        if "panels" not in self.__dict__:
            self.__dict__.update({"panels": {}})

        if locals_only:
            for name, key, path in sorted(
                [x for x in self.get_local_panels() if x[0].endswith(".xml")]
            ):
                if name in self.panels:
                    self.panels[name].update({key: path})
                else:
                    self.panels[name] = {key: path}
        else:
            for name, key, path in sorted(
                [
                    x
                    for x in list(
                        set(self.get_default_panels()).union(
                            self.get_local_panels())
                    )
                    if x[0].endswith(".xml")
                ]
            ):
                if name in self.panels:
                    self.panels[name].update({key: path})
                else:
                    self.panels[name] = {key: path}

    def get_default_panels(self):
        path = os.path.join(self.app_default_path, *AppMagic.panels)
        try:
            return [
                (x, "default", os.path.join(path, x))
                for x in os.listdir(path)
                if os.path.isfile(os.path.join(path, x)) and x.endswith(".xml")
            ]
        except FileNotFoundError:
            return []

    def get_local_panels(self):
        path = os.path.join(self.app_local_path, *AppMagic.panels)
        try:
            return [
                (x, "local", os.path.join(path, x))
                for x in os.listdir(path)
                if os.path.isfile(os.path.join(path, x))
            ]
        except FileNotFoundError:
            return []

    # HTML
    @property
    def all_htmls(self):
        if "htmls" not in self.__dict__:
            self.get_all_htmls(
                locals_only=self.user or self.app_name == "system")

        return self.htmls.keys()

    def get_all_htmls(self, locals_only=False):
        if "htmls" not in self.__dict__:
            self.__dict__.update({"htmls": {}})

        if locals_only:
            for name, key, path in sorted(
                [x for x in self.get_local_htmls() if x[0].endswith(".html")]
            ):
                if name in self.htmls:
                    self.htmls[name].update({key: path})
                else:
                    self.htmls[name] = {key: path}
        else:
            for name, key, path in sorted(
                [
                    x
                    for x in list(
                        set(self.get_default_htmls()).union(
                            self.get_local_htmls())
                    )
                    if x[0].endswith(".html")
                ]
            ):
                if name in self.htmls:
                    self.htmls[name].update({key: path})
                else:
                    self.htmls[name] = {key: path}

    def get_default_htmls(self):
        path = os.path.join(self.app_default_path, *AppMagic.html)
        try:
            return [
                (x, "default", os.path.join(path, x))
                for x in os.listdir(path)
                if os.path.isfile(os.path.join(path, x)) and x.endswith(".html")
            ]
        except FileNotFoundError:
            return []

    def get_local_htmls(self):
        path = os.path.join(self.app_local_path, *AppMagic.html)
        try:
            return [
                (x, "local", os.path.join(path, x))
                for x in os.listdir(path)
                if os.path.isfile(os.path.join(path, x))
            ]
        except FileNotFoundError:
            return []

    # NAV
    @property
    def all_navs(self):
        if "navs" not in self.__dict__:
            self.get_all_navs(
                locals_only=self.user or self.app_name == "system")

        return self.navs.keys()

    def get_all_navs(self, locals_only=False):
        if "navs" not in self.__dict__:
            self.__dict__.update({"navs": {}})

        if locals_only:
            for name, key, path in sorted(
                [x for x in self.get_local_nav() if x[0] == "default.xml"]
            ):
                if name in self.navs:
                    self.navs[name].update({key: path})
                else:
                    self.navs[name] = {key: path}
        else:
            for name, key, path in sorted(
                [
                    x
                    for x in list(
                        set(self.get_default_nav()).union(self.get_local_nav())
                    )
                    if x[0] == "default.xml"
                ]
            ):
                if name in self.navs:
                    self.navs[name].update({key: path})
                else:
                    self.navs[name] = {key: path}

    def get_default_nav(self):
        path = os.path.join(self.app_default_path, *AppMagic.nav)
        try:
            return [
                (x, "default", os.path.join(path, x))
                for x in os.listdir(path)
                if os.path.isfile(os.path.join(path, x)) and x == "default.xml"
            ]
        except FileNotFoundError:
            return []

    def get_local_nav(self):
        path = os.path.join(self.app_local_path, *AppMagic.nav)
        try:
            return [
                (x, "local", os.path.join(path, x))
                for x in os.listdir(path)
                if os.path.isfile(os.path.join(path, x)) and x == "default.xml"
            ]
        except FileNotFoundError:
            return []

    # ALERTS
    @property
    def all_alerts(self):
        if "alerts" not in self.__dict__:
            self.get_all_alerts(
                locals_only=self.user or self.app_name == "system")

        return self.navs.keys()

    def get_all_alerts(self, locals_only=False):
        if "alerts" not in self.__dict__:
            self.__dict__.update({"navs": {}})

        if locals_only:
            return sorted(
                [
                    x
                    for x in list(
                        set(self.get_default_alerts()).intersection(
                            self.get_local_alerts()
                        )
                    )
                    if x[0].endswith("html")
                ]
            )
        else:
            return sorted(
                [
                    x
                    for x in list(
                        set(self.get_default_alerts()).union(
                            self.get_local_alerts())
                    )
                    if x[0].endswith(".html")
                ]
            )

    def get_default_alerts(self):
        path = os.path.join(self.app_default_path, *AppMagic.alerts)
        try:
            return [
                (x, "default", os.path.join(path, x))
                for x in os.listdir(path)
                if os.path.isfile(os.path.join(path, x)) and x.endswith(".html")
            ]
        except FileNotFoundError:
            return []

    def get_local_alerts(self):
        path = os.path.join(self.app_local_path, *AppMagic.alerts)
        try:
            return [
                (x, "local", os.path.join(path, x))
                for x in os.listdir(path)
                if os.path.isfile(os.path.join(path, x))
            ]
        except FileNotFoundError:
            return []

    def persist_checksum(self, which):
        path = os.path.join(self.etc, self.path_from_etc)
        with open(os.path.join(path, ".hash"), "w") as f:
            f.write(which)

    def postinstall_savedsearches(self):
        return (
            self.result.get("confs", {})
            .get("savedsearches.conf", {})
            .get("scheduled", [])
        )

    def postinstall_dma(self):
        return (
            self.result.get("confs", {})
            .get("datamodels.conf", {})
            .get("accelerated", [])
        )

    def fwd_stanzas(self):
        return [
            (f, s)
            for f, s in [
                (k, self.result["confs"][k].get("fwd_content_str", None))
                for k in [x for x in self.result["confs"].keys()]
            ]
            if s
        ]

    def gdi_stanzas(self):
        return [
            (f, s)
            for f, s in [
                (k, self.result["confs"][k].get("gdi_content_str", None))
                for k in [x for x in self.result["confs"].keys()]
            ]
            if s
        ]

    def global_stanzas(self):
        return [
            (f, s)
            for f, s in [
                (k, self.result["confs"][k].get("global_content_str", None))
                for k in [x for x in self.result["confs"].keys()]
            ]
            if s
        ]

    def search_stanzas(self):
        return [
            (f, s)
            for f, s in [
                (
                    k,
                    self.result.get("confs", {})
                    .get(k, {})
                    .get("search_content_str", None),
                )
                for k in [x for x in self.result["confs"].keys()]
            ]
            if s
        ]
        # [ x for x in [ {k:v for k,v in [ x for x in data['apps'][0].get('confs', {}).items() ] if k=='search_content_str'}] ]

    def index_stanzas(self):
        return [
            (f, s)
            for f, s in [
                (
                    k,
                    self.result.get("confs", {})
                    .get(k, {})
                    .get("merged_content_str", None),
                )
                for k in ["indexes.conf"]
            ]
            if s
        ]

    def role_user_settings(self):
        return (
            self.result.get("confs", {})
            .get("authorize.conf", {})
            .get("post_install_str", [])
        )

    # def global_stanzas(self):
    #     return self.get('confs', {}).get(conf, {}).get('global_content_str')
    #     global_content_str

    @trace_wrapper()
    # @process_app_wrapper
    def process(self, target="cloud"):
        from splunk_ps_tools.magic_script.confs.app import process_app_conf

        warnings = set()
        errors = set()
        info = set()  # noqa: F841

        logger = logging.getLogger(GLOBAL.prog)

        # permanently delete user app directories
        # if the actual app path does not exist
        # (apps were present at one time, but orphaned user directories still exist)
        if self.local_path and self.user:
            if not os.path.isdir(self.full_path):
                logger.warning('APP app=%s, msg="Orphaned User App removed"', self.app_name)
                shutil.rmtree(self.local_path)
                self.result.update(
                    {"status": "NO_PARENT", "result": "deleted"})
                self.result['magic_status'].append("NO_PARENT")
                self.args.package = False
                return self.result

        # we need the actual merged from the app even if
        # this is a user to get the correct enabled state.
        # d_app_conf = self.confs.get("app.conf", {}).get(
        #     "default", SplunkConfParser())
        # l_app_conf = self.confs.get("app.conf", {}).get(
        #     "local", SplunkConfParser())
        d_app_conf = self.get_default_app_conf()
        l_app_conf = self.get_local_app_conf()
        m_app_conf = d_app_conf + l_app_conf

        if not self.changed:
            self.result['magic_status'].append("APP_UNCHANGED")
            if self.args.package:
                self.args.fix = False
                self.result['magic_status'].append("FORCE_PACKAGE")
                bump_version = False
            else:
                process_app_conf(self)
                return self.result
        else:
            self.result['magic_status'].append("APP_CHANGED")
            bump_version = True

        ##################################################
        # SKIP EXCLUDED APPS (touch excluded in app dir)
        ##################################################
        if os.path.isfile(os.path.join(self.full_path, "excluded")):
            debug("app is excluded")
            self.result.update(
                {
                    "status": "APP_EXCLUDED",
                    "result": "skipped",
                    "warnings": ["App is excluded and will not be processed."]
                }
            )
            self.result['magic_status'].append("APP_EXCLUDED")
            self.args.package = False
            return
            # raise exceptions.AppExcludedError(
            #     msg="App is excluded and will not be processed.", **self.result
            # ) from None

        ##################################################
        # SKIP DISABLED APPS
        ##################################################
        if m_app_conf.has_option("install", "state"):
            if re.match("disabled", m_app_conf.get("install", "state"), re.I):
                self.result.update(
                    {
                        "status": "APP_DISABLED",
                        "result": "skipped",
                        "warnings": ["App is disabled and will not be processed."]})
                self.result['magic_status'].append("APP_DISABLED")
                self.args.package = False
                return
                # raise exceptions.AppDisabledError(
                #     msg="App is disabled and will not be processed.", **self.result
                # ) from None

        ##################################################
        # SKIP VETTED APPS (touch vetted in app dir)
        ##################################################
        if os.path.isfile(os.path.join(self.full_path, "vetted")):
            debug("app is vetted")
            self.result.update(
                {
                    "status": "PASSED_VETTING",
                    "result": "skipped",
                    "warnings": ["App is already vetted and will not be processed."]
                }
            )
            self.args.package = False
            self.result['magic_status'].append("APP_VETTED")
            return
            # raise exceptions.AppExcludedError(
            #     msg="App is already vetted and will not be processed.", **self.result
            # ) from None

        ##################################################
        # SKIP EMPTY APPS (no content apps)
        ##################################################
        if not (
            self.confs
            or self.views
            or self.panels
            or self.models
            or self.alerts
            or self.navs
        ):
            debug("app is empty")
            self.result.update(
                {
                    "status": "APP_EMPTY",
                    "result": "skipped",
                    "warnings": ["App is empty and will not be processed."]
                }
            )
            self.result['magic_status'].append("APP_EMPTY")
            self.args.package = False
            return
            # self.result.update({"magic_status": "APP_EMPTY", "result": "skipped"})
            # raise exceptions.EmptyAppError(
            #     msg="App is empty and will not be processed.", **self.result
            # ) from None

        d_app_conf, l_app_conf, errors, warnings = process_app_conf(
            self, bump_version=bump_version)

        for msg in errors:
            logger.error('CONF file=%s, msg="%s"', 'app.conf', msg)

        for msg in warnings:
            logger.warning('CONF file=%s, msg="%s"', 'app.conf', msg)

        self.result['confs']['app.conf'].update({'warnings': list(warnings), 'errors': list(errors)})

        if self.args.fix or bump_version:
            if self.write_default:
                self.result['magic_status'].append("APP_VERSION_UPDATED")
                write_conf(d_app_conf, os.path.join(
                    self.app_default_path, "app.conf"))

            write_conf(l_app_conf, os.path.join(
                self.app_local_path, "app.conf"))

        #################################################
        ##########                             ##########
        ##########          METADATA           ##########
        ##########                             ##########
        #################################################

        from splunk_ps_tools.magic_script.confs.meta import process_metadata

        d_meta_conf, l_meta_conf, _result = process_metadata(self)

        self.result["meta"] = _result

        # write the new metas
        if self.args.fix:
            if self.write_default:
                write_conf(
                    d_meta_conf, os.path.join(
                        self.default_meta_path, "default.meta")
                )
            write_conf(l_meta_conf, os.path.join(
                self.local_meta_path, "local.meta"))
            
            self.process_other()

        self.process_confs()
        
        if self.args.fix:           
            self.process_xml()
            self.result.update({"status": "APP_REPAIRED"})
            self.result['magic_status'].append("APP_REPAIRED")

        else:
            self.result.update({"status": "APP_NOT_REPAIRED"})
            self.result['magic_status'].append("APP_NOT_REPAIRED")

        self.end_hash = dir_checksum(
            os.path.join(self.etc, self.path_from_etc), AppMagic.DIGEST
            )
        self.persist_checksum(self.end_hash)
        self.result['magic_status'].append("APP_HASH_UPDATED")

        self.create_acs_splunkbase()
        if self.args.role in ["one", "searchhead"]:
            self.create_roles()
            # self.create_postinstall_rest()
        if self.args.role in ["one", "indexer", "idx-peer"]:
            self.create_index_time()
            self.create_acs_indexes()

        return self.result

    # TODO
    @trace_wrapper()
    def create_acs_splunkbase(self):
        pass

    # TODO
    @trace_wrapper()
    def create_roles(self):
        pass

    # TODO
    @trace_wrapper()
    def create_index_time(self):
        pass

    # TODO
    @trace_wrapper()
    def create_acs_indexes(self):
        pass

    @trace_wrapper()
    def process_confs(self):
        from splunk_ps_tools.magic_script.confs.alert_actions import (
            process_alert_actions_conf,
        )
        from splunk_ps_tools.magic_script.confs.any import process_any_conf
        from splunk_ps_tools.magic_script.confs.authentication import (
            process_authentication_conf,
        )
        from splunk_ps_tools.magic_script.confs.authorize import process_authorize_conf
        from splunk_ps_tools.magic_script.confs.collections import (
            process_collections_conf,
        )
        from splunk_ps_tools.magic_script.confs.datamodels import (
            process_datamodels_conf,
        )
        from splunk_ps_tools.magic_script.confs.distsearch import (
            process_distsearch_conf,
        )
        from splunk_ps_tools.magic_script.confs.eventtypes import (
            process_eventtypes_conf,
        )
        from splunk_ps_tools.magic_script.confs.fields import process_fields_conf
        from splunk_ps_tools.magic_script.confs.indexes import process_indexes_conf
        from splunk_ps_tools.magic_script.confs.macros import process_macros_conf
        from splunk_ps_tools.magic_script.confs.props import process_props_conf
        from splunk_ps_tools.magic_script.confs.savedsearches import (
            process_savedsearches_conf,
        )
        from splunk_ps_tools.magic_script.confs.server import process_server_conf
        from splunk_ps_tools.magic_script.confs.transforms import (
            process_transforms_conf,
        )
        from splunk_ps_tools.magic_script.confs.web import process_web_conf

        conf_list = [
            ("alert_actions.conf", process_alert_actions_conf),
            ("authentication.conf", process_authentication_conf),
            ("authorize.conf", process_authorize_conf),
            ("collections.conf", process_collections_conf),
            ("datamodels.conf", process_datamodels_conf),
            ("distsearch.conf", process_distsearch_conf),
            ("eventtypes.conf", process_eventtypes_conf),
            ("fields.conf", process_fields_conf),
            ("indexes.conf", process_indexes_conf),
            ("inputs.conf", process_any_conf),
            ("macros.conf", process_macros_conf),
            ("props.conf", process_props_conf),
            ("savedsearches.conf", process_savedsearches_conf),
            ("server.conf", process_server_conf),
            ("tags.conf", process_any_conf),
            ("transforms.conf", process_transforms_conf),
            ("web.conf", process_web_conf),
        ]

        for conf_file in [c for c in self.all_confs if c != "app.conf"]:
            if conf_file in disallowed_conf_files and self.args.fix:
                # empty parsers cause the removal of the file
                d_conf = SplunkConfParser()
                l_conf = SplunkConfParser()
                _result = {
                    "status": "deleted",
                    "warnings": [f"Prohibited File: '{conf_file}' removed"],
                }

            else:
                d_conf = self.confs.get(conf_file, {}).get(
                    "default", SplunkConfParser()
                )
                l_conf = self.confs.get(conf_file, {}).get(
                    "local", SplunkConfParser())
                _result = None

                for fn in [c[1] for c in conf_list if c[0] == conf_file]:
                    logger.debug("%s %s", conf_file, repr(fn))
                    d_conf, l_conf, _result = fn(
                        d_conf,
                        l_conf,
                        self.args.fix,
                        self.flavor,
                        self.category,
                        sort=self.args.sort,
                    )

                if not _result and conf_file:
                    d_conf, l_conf, _result = process_any_conf(
                        d_conf, l_conf, self.args.fix, self.flavor, self.category
                    )

                if (
                    conf_file == "savedsearches.conf"
                    and "post_install_content_str" in _result
                ):
                    from urllib.parse import quote

                    _tmp = []
                    _conf = SplunkConfParser()
                    _conf.loads(_result["post_install_content_str"], source=conf_file)

                    for section in _conf.sections():
                        _out = AppMagic.SAVEDSEARCHES_REST.format(
                            username=self.username,
                            appname=self.app_name,
                            searchname=quote(section, safe=""),
                        )

                        if _conf.has_option(section, "allow_skew"):
                            _out = _out + r""" -d allow_skew={}""".format(
                                quote(_conf.get(section, "allow_skew"), safe="")
                            )
                        if _conf.has_option(section, "cron_schedule"):
                            _out = _out + r""" -d cron_schedule={}""".format(
                                quote(_conf.get(section, "cron_schedule"), safe="")
                            )

                        _tmp.append(_out)

                    _result["scheduled"] = _tmp

                elif (
                    conf_file == "datamodels.conf"
                    and "post_install_content_str" in _result
                ):
                    from urllib.parse import quote
                    from splunk_ps_tools.magic_script.utils import truth

                    _tmp = []
                    _conf = SplunkConfParser()
                    _conf.loads(_result["post_install_content_str"], source=conf_file)
                    for section in _conf.sections():
                        if _conf.has_option(section, "acceleration"):
                            _this = {"enabled": truth(_conf.get(section, "acceleration"))}
                        else:
                            _this = {"enabled": False}
                        # _this = {"enabled": True}
                        if _conf.has_option(section, "acceleration.allow_skew"):
                            _this.update(
                                {
                                    "allow_skew": _conf.get(
                                        section, "acceleration.allow_skew"
                                    )
                                }
                            )
                        if _conf.has_option(section, "acceleration.cron_schedule"):
                            _this.update(
                                {
                                    "cron_schedule": _conf.get(
                                        section, "acceleration.cron_schedule"
                                    )
                                }
                            )

                        _out = AppMagic.DATAMODEL_REST.format(
                            username=self.username,
                            appname=self.app_name,
                            modelname=section,
                            values=json.dumps(_this),
                        )

                        _tmp.append(_out)

                    _result["accelerated"] = _tmp

                elif (
                    conf_file == "inputs.conf"
                    and "hec_content_str" in _result
                ):
                    from urllib.parse import quote
                    from splunk_ps_tools.magic_script.utils import truth

                    pass

            err_logger = logging.getLogger(GLOBAL.prog)

            for msg in _result.get("warnings", []):
                err_logger.warning('CONF app=%s, file=%s, msg="%s"', self.app_name, conf_file, msg)

            for msg in _result.get("errors", []):
                err_logger.error('CONF app=%s, file=%s, msg="%s"', self.app_name, conf_file, msg)

            self.result["confs"][conf_file] = _result

            if self.args.fix:
                if self.write_default:
                    write_conf(d_conf, os.path.join(
                        self.app_default_path, conf_file))
                write_conf(l_conf, os.path.join(
                    self.app_local_path, conf_file))

    def process_other(self):
        if self.user:
            _result = self.fix_other(self.local_path, self.user)
        else:
            _result = self.fix_other(self.full_path, self.user)

        err_logger = logging.getLogger(GLOBAL.prog)

        for msg in _result.get("warnings", []):
            err_logger.warning('APP app=%s, msg="%s"', self.app_name, msg)

        for msg in _result.get("errors", []):
            err_logger.error('APP app=%s, msg="%s"', self.app_name, msg)

        self.result.update(_result)

    @trace_wrapper()
    def process_xml(self):
        from lxml import etree as ET

        # import splunk_ps_tools.magic_script.dashboards as db

        logger = logging.getLogger(GLOBAL.prog)
        debug = logger.debug

        debug("processing views")
        for loc in ["default", "local"]:
            for file, path in [
                (f, self.views.get(f, {}).get(loc))
                for f in self.all_views
                if self.views.get(f, {}).get(loc)
            ]:
                if loc == "default" and not self.write_default:
                    self.result["views"][file]["default"] = {
                        "status": "skipped",
                        "info": [f"Default Skipped: '{self.flavor}'"],
                    }
                    continue

                err_logger = logging.getLogger(GLOBAL.prog)
                try:
                    xml_src = ET.parse(
                        path,
                        parser=ET.XMLParser(
                            collect_ids=False,
                            strip_cdata=False,
                            recover=True,
                            remove_blank_text=True,
                            ns_clean=True,
                            encoding="utf-8",
                        ),
                    )
                except ET.ParseError as e:
                    logger.error(
                        "VIEW app=%s, file=%s, msg=\"Invalid XML File: '%s'\"", self.app_name, file, repr(
                            e)
                    )

                xml_doc = xml_src.getroot()
                try:
                    _result = self.repair_xml(xml_doc)
                except Exception as e:
                    raise InvalidXMLError(type='VIEW', file=file, location=loc, error=str(e)) from e

                xml_src.write(
                    path,
                    encoding="utf-8",
                    method="xml",
                    xml_declaration=False,
                    pretty_print=True,
                )

                err_logger = logging.getLogger(GLOBAL.prog)

                for msg in _result.get("warnings", []):
                    err_logger.warning('VIEW app=%s, file=%s, msg="%s"', self.app_name, file, msg)

                for msg in _result.get("errors", []):
                    err_logger.error('VIEW app=%s, file=%s, msg="%s"', self.app_name, file, msg)

                self.result["views"][file][loc] = _result

        debug("processing panels")
        for loc in ["default", "local"]:
            for file, path in [
                (f, self.panels.get(f, {}).get(loc))
                for f in self.all_panels
                if self.panels.get(f, {}).get(loc)
            ]:
                if loc == "default" and not self.write_default:
                    self.result["panels"][file] = {
                        "status": "skipped",
                        "info": [f"Default Skipped: '{self.flavor}'"],
                    }
                    continue

                err_logger = logging.getLogger(GLOBAL.prog)
                try:
                    xml_src = ET.parse(
                        path,
                        parser=ET.XMLParser(
                            strip_cdata=False,
                            recover=True,
                            remove_blank_text=True,
                            ns_clean=True,
                            encoding="utf-8",
                        ),
                    )
                except ET.ParseError as e:
                    logger.error(
                        "PANEL app=%s, file=%s, msg=\"Invalid XML File: '%s'\"", self.app_name, file, repr(
                            e)
                    )

                xml_doc = xml_src.getroot()
                try:
                    _result = self.repair_xml(xml_doc)
                except Exception as e:
                    raise InvalidXMLError(type='VIEW', file=file, location=loc, error=str(e)) from e

                xml_src.write(
                    path,
                    encoding="utf-8",
                    method="xml",
                    xml_declaration=False,
                    pretty_print=True,
                )

                err_logger = logging.getLogger(GLOBAL.prog)

                for msg in _result.get("warnings", []):
                    err_logger.warning('PANEL file=%s, msg="%s"', file, msg)

                for msg in _result.get("errors", []):
                    err_logger.error('PANEL file=%s, msg="%s"', file, msg)

                self.result["panels"][file][loc] = _result

        debug("processing html -- will be deleted")
        for loc in ["default", "local"]:
            for file, path in [
                (f, self.htmls.get(f, {}).get(loc))
                for f in self.all_htmls
                if self.htmls.get(f, {}).get(loc)
            ]:
                if loc == "default" and not self.write_default:
                    self.result["htmls"][file] = {
                        "status": "skipped",
                        "info": [f"Default Skipped: '{self.flavor}'"],
                    }
                    continue

                err_logger = logging.getLogger(GLOBAL.prog)
                err_logger.error(
                    'HTML file=%s, msg="%s"',
                    file,
                    "Prohibited HTML Dashboard: Not Supported",
                )
                self.result["htmls"][file] = {
                    "status": "deleted",
                    "errors": ["Prohibited HTML Dashboard: Not Supported"],
                }

        debug("processing datamodels")
        for loc in ["default", "local"]:
            for file, path in [
                (f, self.models.get(f, {}).get(loc))
                for f in self.all_models
                if self.models.get(f, {}).get(loc)
            ]:
                if loc == "default" and not self.write_default:
                    self.result["models"][file] = {
                        "status": "skipped",
                        "info": [f"Default Skipped: '{self.flavor}'"],
                    }
                    continue

                _result = {"status": f"processed by {__name__}"}
                with open(path, "r", encoding="utf-8-sig") as f:
                    try:
                        json.load(f)
                    except json.JSONDecodeError as e:
                        _result = {
                            "status": f"processed by {__name__}",
                            "errors": {f"Invalid JSON: '{repr(e)}"},
                        }
                    else:
                        _result = {"status": f"processed by {__name__}"}

                err_logger = logging.getLogger(GLOBAL.prog)

                # for msg in _warnings:
                #     err_logger.warning("MODEL file=%s, msg=\"%s\"", file, msg)

                for msg in _result.get("errors", []):
                    err_logger.error('MODEL file=%s, msg="%s"', file, msg)

                self.result["models"][file][loc] = _result

    @trace_wrapper()
    def package_app(self):
        from tempfile import TemporaryDirectory

        from splunk_ps_tools.magic_script.classes.vetting import AppVet, VettingResult

        logger = logging.getLogger(GLOBAL.prog)

        warnings = set()
        errors = set()
        info = set()

        if not set(self.result["magic_status"]).intersection([
            "APP_PROCESSED",
            "APP_VERSION_UPDATED",
            "APP_REPAIRED",
        ]) and not self.args.package:
            warnings = warnings.union(
                {f"App Not Packaged: '{self.result.get('magic_status')}'"}
            )
            return warnings, errors, info

        default_empty = True
        local_empty = True

        if self.write_default:
            # vet the app defaults if not builtin or splunkbase
            with TemporaryDirectory() as tmp_dir:
                app_dir = os.path.join(tmp_dir, self.app_name)
                os.makedirs(app_dir)

                for conf_file in [
                    f
                    for f in self.result["confs"]
                    if self.result["confs"][f].get("default_content_str")
                ]:
                    if conf_file != "app.conf":
                        default_empty = False

                    dest_dir = os.path.join(app_dir, "default")
                    os.makedirs(dest_dir, exist_ok=True)
                    dest = os.path.join(dest_dir, conf_file)
                    with open(dest, "w", encoding='utf-8') as f:
                        f.write(self.result["confs"]
                                [conf_file]["default_content_str"])

                meta = self.result.get("meta", {}).get("default_content_str")
                if meta:
                    # default_empty = False
                    dest_dir = os.path.join(app_dir, "metadata")
                    os.makedirs(dest_dir, exist_ok=True)
                    dest = os.path.join(dest_dir, "default.meta")
                    with open(dest, "w", encoding='utf-8') as f:
                        f.write(self.result["meta"]["default_content_str"])

                # item_list = [
                #     (self.get_default_views, AppMagic.views)
                # ]
                for file, key, src_path in self.get_default_views():
                    default_empty = False
                    dest_path = os.path.join(
                        app_dir, key, *AppMagic.views, file)
                    os.makedirs(
                        os.path.dirname(dest_path), mode=DIR_MODE, exist_ok=True
                    )
                    shutil.copyfile(src_path, dest_path)

                for file, key, src_path in self.get_default_panels():
                    default_empty = False
                    dest_path = os.path.join(
                        app_dir, key, *AppMagic.panels, file)
                    os.makedirs(
                        os.path.dirname(dest_path), mode=DIR_MODE, exist_ok=True
                    )
                    shutil.copyfile(src_path, dest_path)

                for file, key, src_path in self.get_default_htmls():
                    warnings = warnings.union({f"HTML File Excluded: '{file}'"})

                for file, key, src_path in self.get_default_models():
                    default_empty = False
                    dest_path = os.path.join(
                        app_dir, key, *AppMagic.models, file)
                    os.makedirs(
                        os.path.dirname(dest_path), mode=DIR_MODE, exist_ok=True
                    )
                    shutil.copyfile(src_path, dest_path)

                for file, key, src_path in self.get_default_nav():
                    dest_path = os.path.join(
                        app_dir, key, *AppMagic.nav, file)
                    os.makedirs(
                        os.path.dirname(dest_path), mode=DIR_MODE, exist_ok=True
                    )
                    shutil.copyfile(src_path, dest_path)

                for file, key, src_path in self.get_default_alerts():
                    default_empty = False
                    dest_path = os.path.join(
                        app_dir, key, *AppMagic.alerts, file)
                    os.makedirs(
                        os.path.dirname(dest_path), mode=DIR_MODE, exist_ok=True
                    )
                    shutil.copyfile(src_path, dest_path)

                for dir in ["lookups", "bin", "appserver", "static", "lib"]:
                    if os.path.isdir(os.path.join(self.full_path, dir)):
                        default_empty = False
                        shutil.copytree(
                            os.path.join(self.full_path, dir),
                            os.path.join(app_dir, dir),
                        )

                if self.classic:
                    from importlib.resources import files

                    from ..resources.slim import cloud_readme
                    from ..utils import (
                        create_slim_manifest,
                    )
                    self.result['package_status'].append(
                        "CREATE_SLIM_MANIFEST")
                    with open(os.path.join(app_dir, "app.manifest"), "w", encoding='utf-8') as f:
                        json.dump(
                            create_slim_manifest(
                                self.app_name,
                                self.result["label"],
                                self.result["version"],
                            ),
                            f,
                            indent=4,
                        )

                    readme = os.path.join(
                        files(cloud_readme),
                        "README",
                    )
                    shutil.copytree(
                        readme, os.path.join(app_dir, "README"), dirs_exist_ok=True
                    )

                    for file in os.listdir(os.path.join(app_dir, "README")):
                        os.chmod(os.path.join(
                            app_dir, "README", file), FILE_MODE)

                if default_empty:
                    # create a fake file to allow the app to be installed even if actuall empty

                    dest_dir = os.path.join(app_dir, "default")
                    os.makedirs(dest_dir, exist_ok=True)
                    dest = os.path.join(dest_dir, "props.conf")
                    with open(dest, "w", encoding='utf-8') as f:
                        f.write("# Autogenerated file\n# required to satisfy\n# the installer\n")

                    default_empty = False

                if not default_empty:

                    tarfile, hash = self.create_app_tar(
                        app_dir,
                        tmp_dir,
                        self.app_name,
                        self.result["version"],
                        self.path_from_etc
                    )

                    if tarfile:
                        self.result['package_status'].append(
                            "DEFAULT_TAR_CREATED")
                        if self.args.appinspect:
                            _vetting, warnings, errors, info = AppVet.vet(
                                tarfile)
                            if _vetting is not None:
                                if _vetting:
                                    self.result.update(
                                        {"status": "APP_VETTING_SUCCESS"})
                                    self.result['vetting_status'].append(
                                        "DEFAULT_VETTING_SUCCESS")
                                    self.result["vetting"].update(
                                        {"default": str(_vetting)}
                                    )
                                    os.makedirs(os.path.join(
                                        self.args.artifacts, '_vetted', 'ACS_SSAI'), mode=DIR_MODE, exist_ok=True)
                                    shutil.copyfile(
                                        tarfile,
                                        os.path.join(
                                            self.args.artifacts, '_vetted', 'ACS_SSAI', os.path.basename(
                                                tarfile)
                                        ),
                                    )
                                    self.result.update(
                                        {"app_tar": os.path.basename(tarfile),
                                         "app_tar_hash": hash})
                                    logger.info(
                                        f"App Vetting Success: {self.app_name} {self.result['version']}"
                                    )
                                else:
                                    # vetting failure
                                    logger.error(
                                        "App Vetting Failure: %s %s\n%s",
                                        self.app_name,
                                        self.result['version'],
                                        _vetting
                                    )
                                    self.result.update(
                                        {"status": "APP_VETTING_FAILURE"})
                                    self.result['vetting_status'].append(
                                        "APP_VETTING_FAILURE")
                                    self.result["vetting"].update(
                                        {"default": str(_vetting)}
                                    )
                                    return
                            else:
                                # appinspect error
                                self.result['vetting_status'].append(
                                    "APPINSPECT_FAILURE")
                                if warnings:
                                    logger.warning(warnings)
                                if errors:
                                    logger.error(errors)
                                pass
                        else:
                            # unvetted
                            self.result['vetting_status'].append("NOT_VETTED")
                            self.result['package_status'].append(
                                "VETTING_SKIPPED")
                            os.makedirs(os.path.join(
                                self.args.artifacts, "_not_vetted", "ACS_SSAI"), mode=DIR_MODE, exist_ok=True)
                            shutil.copyfile(
                                tarfile,
                                os.path.join(
                                    self.args.artifacts, "_not_vetted", "ACS_SSAI", os.path.basename(
                                        tarfile)
                                ),
                            )
                            self.result.update({"app_tar": os.path.basename(tarfile)})
                    else:
                        # no tar
                        self.result.update({"status": "APP_TAR_FAILURE"})
                        self.result['package_status'].append(
                            "DEFAULT_TAR_FAILED")
                        pass
                else:
                    # default is empty
                    # it cannot be vettted or installed this way
                    # stop processing here
                    self.result['status'] = 'APP_IS_EMPTY'
                    self.result['package_status'].append("DEFAULT_IS_EMPTY")
                    return
          
        # splunkbase or builtin apps
        else:
            self.result['vetting_status'].append("DEFAULT_NOT_VETTED")
            self.result['package_status'].append(
                "NOT_PACKAGED")


        if self.args.appinspect:
            from splunk_ps_tools.magic_script.constraints import (
                pre_defined_triggers,
            )

            """**ONLY USED TO VET LOCAL**"""

            # for this we need to merge all the locals into
            # the defaults and put the merged content into
            # default as if it were the full app. Splunkbase
            # and builtin apps are a real PITA.
            # Luckily, we only need to worry about local,
            # lookups, and local.meta

            # as of appinspect 2.37.0 default apps will fail on the name (e.g. search, launcher)
            # "private" apps, which in our case includes locals for default and splunkbase,
            # now explicitly require check_for_updates = False in app.conf
            # so we have to rename the app so it is not detected as a default app, and then
            # add an artificial check_for_updates = False for all default and splunkbase apps
            # even though we are actually never going to install the apps using those files.

            # additionally, many of the triggers defined in the ES apps will fail vetting, so they
            # must be removed from the merged tar for vetting despite the fact that they will actually
            # still be present in the defaults that are installed on the stack.

            # some ES apps have alert action scripts that are built as part of correlation searches. These
            # will also fail vetting unless they are removed. I'm not sure what to do about this case.

            # finally, at least one ES app has a [default] stanza in props.conf. It's part of the app as shipped
            # and as installed on the destination stack. No clue why this should fail vetting, but I will have
            # to work around this one as well... My work is never done.

            # another case where appinspect "knows better" and forces us to jump through hoops just
            # to get our jobs done. No human is ever going to remember all these rules and vet apps
            # in a timely fashion. This is killing me.

            with TemporaryDirectory() as tmp_dir:
                arcname = self.app_name + "_local"
                app_dir = os.path.join(tmp_dir, arcname)
                os.makedirs(app_dir)

                # for local we need the app.conf regardless, but we don't want to vet an app
                # that only has app.conf, so we don't update empty
                app = (
                    self.result.get("confs", {})
                    .get("app.conf", {})
                    .get("merged_content_str")
                )

                logger.debug(app)

                if app:
                    l_conf = SplunkConfParser()
                    dest_dir = os.path.join(app_dir, "default")
                    os.makedirs(dest_dir, exist_ok=True)
                    dest = os.path.join(dest_dir, "app.conf")

                    # get the merged content
                    l_conf.loads(
                        self.result["confs"]["app.conf"]["merged_content_str"],
                        source='app.conf'
                    )

                    # fix the stuff
                    l_conf.set("package", "id", arcname)
                    l_conf.set("package", "check_for_updates", "0")

                    # fix the id if it exists
                    if l_conf.has_option("id", "name"):
                        l_conf.set("id", "name", arcname)

                    # add a triggers stanza
                    if not l_conf.has_section("triggers"):
                        l_conf.add_section('triggers')

                    # get all the custom conf files
                    _triggers = l_conf.options('triggers')

                    # check for custom confs and predefined triggers
                    for conf in [x.removesuffix('.conf') for x in self.all_confs]:
                        _reload = f"reload.{conf}"
                        if _reload in pre_defined_triggers:
                            l_conf.remove_option('triggers', _reload)
                        elif _reload not in _triggers:
                            l_conf.set('triggers', _reload, 'simple')

                    # if 'reload.user-prefs' not in l_conf['triggers']:
                    #     l_conf.set('triggers', 'reload.user-prefs', 'simple')

                    # self.all_confs

                    # remove references to pre defined triggers
                    # for option in [
                    #     x
                    #     for x, y in l_conf.items("triggers")
                    #     if x in pre_defined_triggers
                    # ]:
                    #     l_conf.remove_option("triggers", option)

                    with open(dest, "w", encoding='utf-8') as f:
                        l_conf.dump(f)

                # only get confs that have a local, but actually vet the merged.
                for conf_file in [
                    f
                    for f in self.result["confs"]
                    if (
                        self.result["confs"][f].get("local_content_str")
                        and f != "app.conf"
                    )
                ]:
                    local_empty = False
                    dest_dir = os.path.join(app_dir, "default")
                    os.makedirs(dest_dir, exist_ok=True)
                    dest = os.path.join(dest_dir, conf_file)
                    with open(dest, "w", encoding='utf-8') as f:
                        f.write(self.result["confs"]
                                [conf_file]["merged_content_str"])

                # only get confs that have a local, but actually vet the merged.
                meta = self.result.get("meta", {}).get("local_content_str")
                if meta:
                    if not self.user:
                        local_empty = False
                    dest_dir = os.path.join(app_dir, "metadata")
                    os.makedirs(dest_dir, exist_ok=True)
                    dest = os.path.join(dest_dir, "default.meta")
                    with open(dest, "w", encoding='utf-8') as f:
                        f.write(self.result["meta"]["merged_content_str"])

                for file, key, src_path in self.get_local_views():
                    local_empty = False
                    dest_path = os.path.join(
                        app_dir, "default", *AppMagic.views, file)
                    os.makedirs(
                        os.path.dirname(dest_path), mode=DIR_MODE, exist_ok=True
                    )
                    shutil.copyfile(src_path, dest_path)

                for file, key, src_path in self.get_local_panels():
                    local_empty = False
                    dest_path = os.path.join(
                        app_dir, "default", *AppMagic.panels, file
                    )
                    os.makedirs(
                        os.path.dirname(dest_path), mode=DIR_MODE, exist_ok=True
                    )
                    shutil.copyfile(src_path, dest_path)

                for file, key, src_path in self.get_local_htmls():
                    warnings = warnings.union({f"HTML File Excluded: '{file}'"})

                for file, key, src_path in self.get_local_models():
                    local_empty = False
                    dest_path = os.path.join(
                        app_dir, "default", *AppMagic.models, file
                    )
                    os.makedirs(
                        os.path.dirname(dest_path), mode=DIR_MODE, exist_ok=True
                    )
                    shutil.copyfile(src_path, dest_path)

                for file, key, src_path in self.get_local_nav():
                    dest_path = os.path.join(
                        app_dir, "default", *AppMagic.nav, file)
                    os.makedirs(
                        os.path.dirname(dest_path), mode=DIR_MODE, exist_ok=True
                    )
                    shutil.copyfile(src_path, dest_path)

                for file, key, src_path in self.get_local_alerts():
                    local_empty = False
                    dest_path = os.path.join(
                        app_dir, "default", *AppMagic.alerts, file
                    )
                    os.makedirs(
                        os.path.dirname(dest_path), mode=DIR_MODE, exist_ok=True
                    )
                    shutil.copyfile(src_path, dest_path)

                if not self.write_default:
                    for dir in ["lookups"]:
                        if self.user:
                            if os.path.isdir(os.path.join(self.local_path, dir)):
                                shutil.copytree(
                                    os.path.join(self.local_path, dir),
                                    os.path.join(app_dir, dir),
                                )
                        else: 
                            if os.path.isdir(os.path.join(self.full_path, dir)):
                                shutil.copytree(
                                    os.path.join(self.full_path, dir),
                                    os.path.join(app_dir, dir),
                                )

                if os.path.isdir(os.path.join(self.full_path, "bin")):
                    shutil.copytree(
                        os.path.join(self.full_path, "bin"),
                        os.path.join(app_dir, "bin"),
                    )

                if not local_empty:
                    _local = self.path_from_etc + "_local"

                    tarfile, hash = self.create_app_tar(
                        app_dir, tmp_dir, arcname, self.result["version"], _local
                    )

                    if tarfile:
                        self.result['package_status'].append(
                            "LOCAL_VETTING_TAR_CREATED")
                        _vetting, warnings, errors, info = AppVet.vet(tarfile)
                        if _vetting is not None:
                            if _vetting:
                                self.result.update(
                                    {"status": "LOCAL_VETTING_SUCCESS"})
                                self.result['vetting_status'].append(
                                    "LOCAL_VETTING_SUCCESS")
                                self.result["vetting"].update(
                                    {"local": str(_vetting)})
                                # do not copy this file to local
                                # the local is handled later

                                # shutil.copyfile(
                                #     tarfile,
                                #     os.path.join(
                                #         self.args.artifacts, "_vetted", "LOCALS", os.path.basename(
                                #             tarfile)
                                #     ),
                                # )
                            else:
                                self.result.update(
                                    {"status": "LOCAL_VETTING_FAILURE"})
                                self.result['vetting_status'].append(
                                    "LOCAL_VETTING_FAILURE")                                
                                self.result["vetting"].update(
                                    {"local": str(_vetting)})
                                return
                                
                        else:
                            # appinspect error
                            self.result['vetting_status'].append(
                                "APPINSPECT_FAILURE")
                            return
                    else:
                        # no tar
                        self.result['package_status'].append(
                            "LOCAL_VETTING_TAR_FAILED")
                        return

                # elif default_empty and self.write_default:
                else:
                    # app is empty
                    self.result["vetting"].update({"local": "skipped"})
                    self.result['package_status'].append("LOCAL_IS_EMPTY")
                    self.result['vetting_status'].append("LOCAL_SKIPPED")
                    return

        # don't vet
        # just create local

        # TODO create tar with lookups

        if not self.user:
            # create a tar with all lookup files
            with TemporaryDirectory() as tmp_dir:
                arcname = self.app_name
                app_dir = os.path.join(tmp_dir, self.app_name)
                os.makedirs(app_dir)

                for dir in ["lookups"]:
                    if os.path.isdir(os.path.join(self.full_path, dir)):
                        lookups_empty = False
                        shutil.copytree(
                            os.path.join(self.full_path, dir),
                            os.path.join(app_dir, dir),
                        )
                        _suffix = self.path_from_etc + f"_{dir}"

                        tarfile, hash = self.create_app_tar(
                            app_dir, tmp_dir, arcname, self.result["version"], _suffix
                        )

                        if tarfile:
                            self.result['package_status'].append(
                                f"{dir.upper()}_TAR_CREATED")

                            os.makedirs(os.path.join(
                                self.args.artifacts, "optional", dir.upper()), mode=DIR_MODE, exist_ok=True)
                            shutil.copyfile(
                                tarfile,
                                os.path.join(
                                    self.args.artifacts, "optional", dir.upper(), os.path.basename(
                                        tarfile)
                                ),
                            )
                            self.result.update({f"{dir}_tar": tarfile})
                        else:
                            # no tar
                            # self.result.update({"status": "APP_TAR_FAILURE"})
                            self.result['package_status'].append(
                                f"{dir.upper()}_TAR_FAILED")
                            pass

        with TemporaryDirectory() as tmp_dir:
            # create the local tar for installation
            arcname = self.app_name
            app_dir = os.path.join(tmp_dir, arcname)
            os.makedirs(app_dir)

            # for local we need the app.conf regardless, but we don't want to vet an app
            # that only has app.conf, so we don't update empty
            app = (
                self.result.get("confs", {})
                .get("app.conf", {})
                .get("local_content_str")
            )
            if app:
                l_conf = SplunkConfParser()
                dest_dir = os.path.join(app_dir, "local")
                os.makedirs(dest_dir, exist_ok=True)
                dest = os.path.join(dest_dir, "app.conf")

                with open(dest, "w", encoding='utf-8') as f:
                    f.write(self.result["confs"]["app.conf"]["local_content_str"])

            for conf_file in [
                f
                for f in self.result["confs"]
                if (
                    self.result["confs"][f].get("local_content_str")
                    and f != "app.conf"
                )
            ]:
                local_empty = False
                dest_dir = os.path.join(app_dir, "local")
                os.makedirs(dest_dir, exist_ok=True)
                dest = os.path.join(dest_dir, conf_file)

                # remove anything that was purposely left out of merged (i.e. acceleration)
                _d = SplunkConfParser()
                _d.loads(self.result["confs"][conf_file].get("default_content_str", ""))
                _m = SplunkConfParser()
                _m.loads(self.result["confs"][conf_file].get("merged_content_str", ""))
                _local = _m - _d
                write_conf(_local, dest)
                # with open(dest, "w", encoding='utf-8') as f:
                #     f.write(self.result["confs"]
                #             [conf_file]["local_content_str"])

            # only get confs that have a local, but actually vet the merged.
            meta = self.result.get("meta", {}).get("local_content_str")
            if meta:
                if not self.user:
                    local_empty = False
                dest_dir = os.path.join(app_dir, "metadata")
                os.makedirs(dest_dir, exist_ok=True)
                dest = os.path.join(dest_dir, "local.meta")
                with open(dest, "w", encoding='utf-8') as f:
                    f.write(self.result["meta"]["local_content_str"])

            for file, key, src_path in self.get_local_views():
                local_empty = False
                dest_path = os.path.join(
                    app_dir, "local", *AppMagic.views, file)
                os.makedirs(
                    os.path.dirname(dest_path), mode=DIR_MODE, exist_ok=True
                )
                shutil.copyfile(src_path, dest_path)

            for file, key, src_path in self.get_local_panels():
                local_empty = False
                dest_path = os.path.join(
                    app_dir, "local", *AppMagic.panels, file
                )
                os.makedirs(
                    os.path.dirname(dest_path), mode=DIR_MODE, exist_ok=True
                )
                shutil.copyfile(src_path, dest_path)

            for file, key, src_path in self.get_local_htmls():
                warnings = warnings.union({f"HTML File Excluded: '{file}'"})

            for file, key, src_path in self.get_local_models():
                local_empty = False
                dest_path = os.path.join(
                    app_dir, "local", *AppMagic.models, file
                )
                os.makedirs(
                    os.path.dirname(dest_path), mode=DIR_MODE, exist_ok=True
                )
                shutil.copyfile(src_path, dest_path)

            for file, key, src_path in self.get_local_nav():
                dest_path = os.path.join(
                    app_dir, "local", *AppMagic.nav, file)
                os.makedirs(
                    os.path.dirname(dest_path), mode=DIR_MODE, exist_ok=True
                )
                shutil.copyfile(src_path, dest_path)

            for file, key, src_path in self.get_local_alerts():
                local_empty = False
                dest_path = os.path.join(
                    app_dir, "local", *AppMagic.alerts, file
                )
                os.makedirs(
                    os.path.dirname(dest_path), mode=DIR_MODE, exist_ok=True
                )
                shutil.copyfile(src_path, dest_path)

            if not local_empty:

                if self.user:
                    # don't tar these now because there are a million
                    # copy the content to the output dir and it can be tarred later
                    _dest = os.path.join(
                            self.args.artifacts,
                            (lambda x: "_vetted" if x else "_not_vetted")(self.args.appinspect),
                            "USERS",
                            os.path.join(self.username, self.app_name)
                    )
                    os.makedirs(os.path.dirname(_dest), mode=DIR_MODE, exist_ok=True)
                    shutil.copytree(app_dir, _dest, dirs_exist_ok=True)
                    self.result['package_status'].append("UNCOMPRESSED_USER_APP_CREATED")
                    return

                for dir in ["lookups"]:
                    if os.path.isdir(os.path.join(self.full_path, dir)):
                        shutil.copytree(
                            os.path.join(self.full_path, dir),
                            os.path.join(app_dir, dir),
                        )

                _local = self.path_from_etc + "_local"

                tarfile, hash = self.create_app_tar(
                    app_dir, tmp_dir, arcname, self.result["version"], _local
                )

                if tarfile:
                    self.result['package_status'].append(
                        "LOCAL_TAR_CREATED")

                    _dest = os.path.join(
                            self.args.artifacts,
                            (lambda x: "_vetted" if x else "_not_vetted")(self.args.appinspect),
                            "LOCALS",
                            os.path.basename(
                                tarfile))

                    os.makedirs(os.path.dirname(_dest), mode=DIR_MODE, exist_ok=True)

                    shutil.copyfile(
                        tarfile,
                        _dest
                    )
                    self.result.update(
                        {"local_tar": os.path.basename(tarfile),
                         "local_tar_hash": hash})

                else:
                    # no tar
                    self.result['package_status'].append(
                        "LOCAL_TAR_FAILED")
                    return

        self.result['package_status'].append("COMPLETED_SUCCESSFULLY")


    @trace_wrapper()
    def run(self):
        from splunk_ps_tools.magic_script.confs.app import process_app_conf

        logger = logging.getLogger(GLOBAL.prog)

        self.process()

        # disabled and excluded apps get package set to False
        # so they return here.
        if not self.args.package:
            return self.result

        self.package_app()

        if 'LOCAL_IS_EMPTY' in self.result['package_status'] and self.user:
            shutil.rmtree(self.local_path)
            self.result['magic_status'].append("EMPTY_USER_APP_DELETED")
            logger.warning('APP app=%s, msg=Empty User App %s removed', self.app_name, self.path_from_etc)

        # if "APP_EMPTY" in self.result["package_status"] and self.args.fix:
        #     logger.warning("Empty App: removed")
        #     if self.local_path:
        #         shutil.rmtree(self.local_path)
        #     else:
        #         shutil.rmtree(self.full_path)

        #     self.result.update({"result": "deleted"})

        return self.result

    # sphinx stuff
    def sphinx(self, title_char="-"):
        translation = str.maketrans(
            {"|": "\|", "*": "\*", "_": "\_", "’": "'"})

        tab = " " * 4
        indexes = []
        title = []
        body = []

        title.append(self.app_name)
        title.append(title_char * max(len(self.app_name), 6))
        # title.append("\n")

        body.append(f".. rubric:: {self.cls}\n")
        if self.description:
            body.append(f".. note::")
            # body.append('')
            # body.append(f"::")
            # body.append('')
            for line in self.description.split("\n"):
                # body.append(f"{tab}{line.translate(translation)}")
                body.append(f"{tab}{line}")
                body.append("")

        if self.all_confs:
            # body.append(".. rubric:: .conf files")
            body.append(".. list-table:: .conf files")
            body.append(f"{tab}:widths: 70 15 15")
            body.append(f"{tab}:header-rows: 1")
            body.append("")
            body.append(f"{tab}* - Name")
            body.append(f"{tab}  - Default")
            body.append(f"{tab}  - Local")
            for line in self.all_confs:
                body.append(f"{tab}* - {str(line)}")
                body.append(
                    f"{tab}  - {str((lambda x: '**XXX**' if self.confs[x].get('default') else '')(line))}"
                )
                body.append(
                    f"{tab}  - {str((lambda x: '**XXX**' if self.confs[x].get('local') else '')(line))}"
                )
            body.append("")

        # if self.get_all_confs(locals_only=self.user):
        #     # body.append(".. rubric:: .conf files")
        #     body.append(".. list-table:: .conf files")
        #     body.append(f"{tab}:widths: 70 15 15")
        #     body.append(f"{tab}:header-rows: 1\n")
        #     body.append(f"{tab}* - Name")
        #     body.append(f"{tab}  - Default")
        #     body.append(f"{tab}  - Local")
        #     for line in self.get_all_confs(locals_only=self.user):
        #         body.append(f"{tab}* - {str(line)}")
        #         body.append(f"{tab}  - {str((lambda x: '**XXX**' if x in self.get_default_confs() else '')(line))}")
        #         body.append(f"{tab}  - {str((lambda x: '**XXX**' if x in self.get_local_confs() else '')(line))}")
        #     body.append('')

        if self.get_all_views(locals_only=self.user):
            # body.append(".. rubric:: dashboards")
            body.append(".. list-table:: dashboards")
            body.append(f"{tab}:widths: 70 15 15")
            body.append(f"{tab}:header-rows: 1\n")
            body.append(f"{tab}* - Name")
            body.append(f"{tab}  - Default")
            body.append(f"{tab}  - Local")
            for line in self.get_all_views(locals_only=self.user):
                body.append(f"{tab}* - {str(line)}")
                body.append(
                    f"{tab}  - {str((lambda x: '**XXX**' if x in self.get_default_views() else '')(line))}"
                )
                body.append(
                    f"{tab}  - {str((lambda x: '**XXX**' if x in self.get_local_views() else '')(line))}"
                )
            body.append("")

        if self.get_all_models(locals_only=self.user):
            body.append(".. rubric:: datamodels")
            body.append(".. list-table::")
            body.append(f"{tab}:widths: 70 15 15")
            body.append(f"{tab}:header-rows: 1\n")
            body.append(f"{tab}* - Name")
            body.append(f"{tab}  - Default")
            body.append(f"{tab}  - Local")
            for line in self.get_all_models(locals_only=self.user):
                body.append(f"{tab}* - {str(line)}")
                body.append(
                    f"{tab}  - {str((lambda x: '**XXX**' if x in self.get_default_models() else '')(line))}"
                )
                body.append(
                    f"{tab}  - {str((lambda x: '**XXX**' if x in self.get_local_models() else '')(line))}"
                )
            body.append("")

        if self.get_all_models(locals_only=self.user):
            body.append(".. rubric:: datamodels")
            body.append(".. list-table::")
            body.append(f"{tab}:widths: 70 15 15")
            body.append(f"{tab}:header-rows: 1\n")
            body.append(f"{tab}* - Name")
            body.append(f"{tab}  - Default")
            body.append(f"{tab}  - Local")
            for line in self.get_all_models(locals_only=self.user):
                body.append(f"{tab}* - {str(line)}")
                body.append(
                    f"{tab}  - {str((lambda x: '**XXX**' if x in self.get_default_models() else '')(line))}"
                )
                body.append(
                    f"{tab}  - {str((lambda x: '**XXX**' if x in self.get_local_models() else '')(line))}"
                )
            body.append("")

        return "\n".join(title + body)

    # properties
    @property
    def app_conf_default_path(self):
        return os.path.join(self.full_path, "default", "app.conf")

    @property
    def app_conf_local_path(self):
        return os.path.join(self.full_path, "local", "app.conf")

    @property
    def app_default_path(self):
        return os.path.join(self.full_path, "default")

    @property
    def app_local_path(self):
        if self.local_path:
            return os.path.join(self.local_path, "local")
        else:
            return os.path.join(self.full_path, "local")

    @property
    def default_meta_path(self):
        return os.path.join(self.full_path, "metadata")

    @property
    def local_meta_path(self):
        if self.local_path:
            return os.path.join(self.local_path, "metadata")
        else:
            return os.path.join(self.full_path, "metadata")

    @property
    def app_name(self):
        return self.data[0]

    @property
    def category(self):
        return self.data[2].get("category")

    @property
    def changed(self):
        return len(set([self.old_hash, self.start_hash, self.end_hash])) != 1

    @property
    def cloud_versions(self):
        if self.details:
            return [
                (x["title"], x["path"], x["splunk_compatibility"])
                for x in self.details.get("cloud_versions", [('N/A', None, 'N/A')])
            ]
        else:
            return [('N/A', None, 'N/A')]

    @property
    def cls(self):
        if self.flavor == "builtin":
            if self.category == "default":
                return "Default App"
            elif self.category in ["es", "itsi"]:
                return "Premium App"
        elif self.flavor == "splunkbase":
            return "Splunkbase App"
        else:
            return "Custom Private App"

    @property
    def description(self):
        if self.details:
            return self.data[2]["details"].get("description")

    @property
    def details(self):
        return self.data[2].get("details")

    @property
    def flavor(self):
        return self.data[2].get("flavor")

    @property
    def full_path(self):
        """
        The etc/apps location of the app
        """
        if self.user:
            if self.app_name == "system":
                return os.path.join(self.etc, self.app_name)
            else:
                return os.path.join(self.etc, "apps", self.app_name)
        else:
            return os.path.join(self.etc, self.path_from_etc)

    @property
    def local_path(self):
        """
        The etc/users location of the app
        """
        if self.user:
            return os.path.join(self.etc, self.path_from_etc)
        else:
            return None

    @property
    def path_from_etc(self):
        return os.path.join(*self.data[1], self.app_name)

    @property
    def root(self):
        return

    @property
    def user(self):
        return self.data[1][0] == "users"

    @property
    def username(self):
        if self.user:
            return self.data[1][1]
        else:
            return "nobody"
