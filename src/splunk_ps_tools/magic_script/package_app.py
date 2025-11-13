# from splunk_ps_tools import *
from ..common.wrappers import trace_wrapper

@trace_wrapper()
def package_app(dpath,
                out_dir,
                lpath=None,
                appinspect=False,
                flavor="custom",
                rel_path=None,
                keep_dma=False,
                keep_sched=False,
                create_rest=True,
                user=None,
                category=None,
                manifest=False):

    import json
    import logging
    import os
    import subprocess
    import tarfile
    from tempfile import TemporaryDirectory

    from cryptography.fernet import Fernet

    from ..splunkbase import (Appinspect,
                                            SplunkbaseAuthenticationError)
    from ..common.classes import PSToolsResult

    from ..magic_script.utils import (copy_file, create_app_tar, create_local_tar,
                         create_merged_tar)

    @trace_wrapper()
    def vet(tar_name):
        """Processes a tar containing a valid Splunk app through splunk-appinspect

        :param tar_name: the path to the tar to be vetted
        :type tar_name: str
        :return: The results of the vetting attempt
        :rtype: PSToolsResult
        """
        import time
        from datetime import timedelta
        from tempfile import NamedTemporaryFile, TemporaryDirectory

        # from splunk_ps_tools.common import PSToolsResult
        # from splunk_ps_tools.splunkbase.classes import VetResult

        start_t = time.perf_counter()
        with NamedTemporaryFile(mode="w+") as f:
            cmd = ["splunk-appinspect", "inspect", "--mode", "precert", "--included-tags", "future", "--included-tags", "private_app", "--included-tags", "migration_victoria", "--included-tags", "migration_classic", tar_name, "--output-file", f.name ]
            _proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, encoding='utf-8')
            try:
                outs, errs = _proc.communicate(timeout=600)
            except subprocess.TimeoutExpired as e:
                _proc.kill()
                outs, errs = _proc.communicate()
                return PSToolsResult(False, msg="Timeout Expired")
            try:
                data = json.load(f)
            except json.decoder.JSONDecodeError:
                return PSToolsResult(False, msg=errs)

            _result = VetResult(data['reports'][0])

        return PSToolsResult(True, vetting=_result, output=outs)

    logger = logging.getLogger(f"{rel_path} ({flavor})")

    debug_logger = logging.getLogger(f"__name__")
    debug_logger.setLevel = logging.DEBUG
    debug = debug_logger.debug

    _results = {}

    # if the local is in the actual app and not somewhere else
    # like for users
    if not lpath:
        lpath = dpath

    if appinspect:
        outdir = os.path.join(out_dir, "_vetted")
    else:
        outdir = os.path.join(out_dir, "_unvetted")

    reports = os.path.join(out_dir, 'VETTING_REPORTS')
    success = os.path.join(reports, 'SUCCESS')
    failure = os.path.join(reports, 'FAILURE')

    sphinx =  os.path.join(out_dir, 'MAGIC', 'vetting')
    os.makedirs(sphinx, mode=0o700, exist_ok=True)

    # logic is steered by the flavor
    if (flavor == 'custom' or category == 'archived_splunkbase') and not user:

        # create the app default for SSAI or ACS installation

        with TemporaryDirectory() as tmp_dir:
            debug("tmp_dir=%s", tmp_dir)
            app_tar = create_app_tar(dpath, tmp_dir, create_manifest=True, rel_path=rel_path)
            debug("app_tar=%s", app_tar)
            if app_tar:
                tar_name = os.path.basename(app_tar)
                _results.update({'app_tar': {'name': tar_name, 'package_status': 'success'}})
                if appinspect:
                    # vet the default app
                    _result = vet(app_tar)
                    debug(_result)
                    if _result:
                        debug("Vetting Result:\n%s", json.dumps(_result.vetting.__dict__, indent=2))
                        # no failure of the appinspect api or other upload failure
                        if _result.vetting.success:
                            _results['app_tar'].update({'vetting_status': 'success'})
                            logger.info(f"Congratualtions! '{tar_name}' has passed vetting!")
                            os.makedirs(success, mode=0o0700, exist_ok=True)
                            with open(os.path.join(success, os.path.basename(app_tar).replace(".tgz", ".result.txt")), 'w', encoding='utf-8') as f:
                                f.write(_result.output)
                            with open(os.path.join(success, os.path.basename(app_tar).replace(".tgz", ".result.json")), 'w', encoding='utf-8') as f:
                                json.dump(_result.vetting.__dict__, f, indent=2, ensure_ascii=False)
                            with open(os.path.join(sphinx, os.path.basename(app_tar).replace(".tgz", ".success.rst")), 'w', encoding='utf-8') as f:
                                f.write(f"{tar_name}\n")
                                f.write("=" * len(tar_name) + "\n\n")
                                f.write(".. parsed-literal::\n\n")
                                with tarfile.open(app_tar, "r:gz") as tf:
                                    for file in tf.getnames():
                                        f.write(f"    {file}\n")
                                f.write("\n")
                                f.write(_result.vetting.sphinx())
                        else:
                            # vetting failure
                            logger.error(f"We\'re Sorry, '{tar_name}' has failed vetting.")
                            _results['app_tar'].update({'vetting_status': 'failure', 'msg': []})

                            os.makedirs(failure, mode=0o0700, exist_ok=True)
                            with open(os.path.join(failure, os.path.basename(app_tar).replace(".tgz", ".result.txt")), 'w', encoding='utf-8') as f:
                            # list of crap that failed
                                for group in _result.vetting.groups:
                                    for item in [ x for x in group.get('checks', []) if x['result'] in ['error', 'failure', 'manual_check']]:
                                        desc = f"** {item['description']}"
                                        logger.error(desc)
                                        _results['app_tar']['msg'].append(desc)
                                        f.write(desc + "\n")
                                        for message in item.get('messages', []):
                                            msg = f"    ==> {message['message']}"
                                            logger.error(msg)
                                            _results['app_tar']['msg'].append(msg)
                                            f.write(msg + "\n")

                            with open(os.path.join(sphinx, os.path.basename(app_tar).replace(".tgz", ".failure.rst")), 'w', encoding='utf-8') as f:
                                f.write(f"{tar_name}\n")
                                f.write("=" * len(tar_name) + "\n\n")
                                f.write(_result.vetting.sphinx())

                            # STOP HERE BECAUSE EVERYTHING AFTER RELIES ON THIS PASSING
                            return _results

                    else:
                        # something failed with the app or appinspect
                        logger.error(f"some problem with appinspect {_result.msg}")
                        _results['app_tar'].update({'vetting_status': 'error', 'msg': f"some problem with appinspect {_result.msg}"})
                        # return f"some problem with appinspect {_result.msg}"
                        return _results

                dest = os.path.join(outdir, "ACS_SSAI", os.path.basename(app_tar))
                debug("dest=%s", dest)
                copy_file(app_tar, dest, globals.FILE_MODE)
                logger.info(f"Successfully Created '{dest}'")

            else:
                _results['app_tar'].update({'package_status': 'failure', 'msg': 'Error creating tarfile'})
                logger.error("Error creating app tar file")
                return _results

    # USE A MERGED VERSION TO VET LOCAL OR USERS
    if appinspect:
        with TemporaryDirectory() as tmp_dir:
            debug("tmp_dir=%s", tmp_dir)
            app_tar = create_merged_tar(dpath, lpath, tmp_dir, suffix="_local", rel_path=rel_path, default_app=bool(flavor == 'builtin' and category == 'default'))
            debug("app_tar=%s", app_tar)
            with tarfile.open(app_tar, "r:gz") as tf:
                for file in tf.getnames():
                    debug(f"    {file}")
            if app_tar:
                tar_name = os.path.basename(app_tar)
                _results.update({'merged_tar': {'name': tar_name, 'package_status': 'success'}})
                _result = vet(app_tar)
                # vet the merged app
                debug(_result)
                if _result:
                    debug("Vetting Result:\n%s", json.dumps(_result.vetting.__dict__, indent=2))
                    # no failure of the appinspect api or other upload failure
                    if _result.vetting.success:
                        _results['merged_tar'].update({'vetting_status': 'success'})
                        logger.info(f"Congratualtions! '{tar_name}' has passed vetting!")
                        os.makedirs(success, mode=0o0700, exist_ok=True)
                        with open(os.path.join(success, os.path.basename(app_tar).replace(".tgz", ".result.txt")), 'w', encoding='utf-8') as f:
                            f.write(_result.output)
                        with open(os.path.join(success, os.path.basename(app_tar).replace(".tgz", ".result.json")), 'w', encoding='utf-8') as f:
                            json.dump(_result.vetting.__dict__, f, indent=2, ensure_ascii=False)

                        with open(os.path.join(sphinx, os.path.basename(app_tar).replace(".tgz", ".success.rst")), 'w', encoding='utf-8') as f:
                            f.write(f"{tar_name}\n")
                            f.write("=" * len(tar_name) + "\n\n")
                            f.write(".. parsed-literal::\n\n")
                            with tarfile.open(app_tar, "r:gz") as tf:
                                for file in tf.getnames():
                                    f.write(f"    {file}\n")
                            f.write("\n")
                            f.write(_result.vetting.sphinx())
                        # with open(os.path.join(sphinx, os.path.basename(app_tar).replace(".tgz", ".success.rst")), 'w') as f:
                        #     f.write(f"{tar_name}\n")
                        #     f.write("=" * len(tar_name) + "\n\n")
                        #     with tarfile.open(app_tar, "r:gz") as tf:
                        #         for file in tf.getnames():
                        #             f.write(f"{file}\n")
                        #     f.write("\n")
                        #     f.write(_result.vetting.sphinx())
                    else:
                        # vetting failure
                        logger.error(f"We\'re Sorry, '{tar_name}' has failed vetting.")
                        _results['merged_tar'].update({'vetting_status': 'failure', 'msg': []})
                        os.makedirs(failure, mode=0o0700, exist_ok=True)
                        with open(os.path.join(failure, os.path.basename(app_tar).replace(".tgz", ".result.txt")), 'w', encoding='utf-8') as f:
                            # list of crap that failed
                            for group in _result.vetting.groups:
                                for item in [ x for x in group.get('checks', []) if x['result'] in ['error', 'failure', 'manual_check']]:
                                    desc = f"** {item['description']}"
                                    logger.error(desc)
                                    _results['merged_tar']['msg'].append(desc)
                                    f.write(desc + "\n")
                                    for message in item.get('messages', []):
                                        msg = f"    ==> {message['message']}"
                                        logger.error(msg)
                                        _results['merged_tar']['msg'].append(msg)
                                        f.write(msg + "\n")

                        with open(os.path.join(sphinx, os.path.basename(app_tar).replace(".tgz", ".failure.rst")), 'w', encoding='utf-8') as f:
                            f.write(f"{tar_name}\n")
                            f.write("=" * len(tar_name) + "\n\n")
                            f.write(_result.vetting.sphinx())

                        # STOP HERE BECAUSE EVERYTHING AFTER RELIES ON THIS PASSING
                        return _results

                else:
                    # something failed with the app or appinspect
                    logger.error(f"some problem with appinspect {_result.msg}")
                    _results['merged_tar'].update({'package_status': 'failure', 'msg': 'Error creating tarfile'})
                    return _results

    # create the app local for manual install
    with TemporaryDirectory() as tmp_dir:
        local_tar = create_local_tar(dpath, lpath, tmp_dir, rel_path=rel_path, user=user, keep_dma=keep_dma, keep_sched=keep_sched)
        if local_tar:
            tar_name = os.path.basename(local_tar)
            _results.update({'local_tar': {'name': tar_name, 'package_status': 'success'}})
            if user:
                u_dest = os.path.join(outdir, "USERS")
                os.makedirs(u_dest, exist_ok=True)
                with tarfile.open(local_tar) as f:
                    f.extractall(path=u_dest)
                logger.info(f"Successfully Created '{rel_path}'")
                _results['local_tar'].update({'extracted_to': os.path.join(os.path.basename(outdir), 'USERS', *rel_path.split(os.sep)[1:])})
            else:
                dest = os.path.join(outdir, "LOCALS", tar_name)
                debug("dest=%s", dest)
                copy_file(local_tar, dest, globals.FILE_MODE)
                logger.info(f"Successfully Created '{dest}'")

                # with open(os.path.join(sphinx, os.path.basename(app_tar).replace(".tgz", ".success.rst")), 'w') as f:
                #     f.write(f"{tar_name}\n")
                #     f.write("=" * len(tar_name) + "\n\n")
                #     with tarfile.open(app_tar, "r:gz") as tf:
                #         for file in tf.getnames():
                #             f.write(f"{file}\n")
                #     f.write("\n")
                #     f.write(_result.vetting.sphinx())

        else:
            logger.error("Error creating local tar file")
            _results['local_tar'].update({'package_status': 'failure', 'msg': 'Error creating local tar file'})
            return _results

    return _results