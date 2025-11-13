from ...common.wrappers import trace_wrapper
import logging

from ...common import PSToolsResult, PSCommonBaseClass

class AppVet():

    CMD = [
        "splunk-appinspect",
        "inspect",
        "--mode",
        "test",
        # "precert",
        "--included-tags",
        "future",
        "--included-tags",
        "private_app",
        "--included-tags",
        "migration_victoria",
        "--included-tags",
        "migration_classic"
        ]

    def __init__(self):
        pass

    @staticmethod
    @trace_wrapper()
    def vet(tar: str):
        from tempfile import NamedTemporaryFile
        import subprocess
        import json
        import os

        warnings = set()
        errors = set()
        info = set()

        logger = logging.getLogger(os.path.basename(tar))

        with NamedTemporaryFile(mode="w+", encoding='utf-8', delete=False) as f:
            try:
                cmd = AppVet.CMD + [ tar, "--output-file", f.name ]
                _proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, encoding='utf-8')
                outs, errs = _proc.communicate(timeout=600)
                data = json.load(f)
                result = VettingResult(data['reports'][0], outs=outs)

            except subprocess.TimeoutExpired as e:
                _proc.kill()
                outs, errs = _proc.communicate()
                errors = errors.union({"Appinspect Error: Timeout Expired"})
                result = None

            except json.decoder.JSONDecodeError:
                data = None
                if type(errs) is list:
                    errors = errors.union(set(errs))
                else:
                    errors = errors.union({errs})
                result = None    

            finally:
                try:
                    f.close()
                    os.unlink(f.name)
                except FileNotFoundError:
                    pass

                return result, warnings, errors, info


class VettingResult():

    def __init__(self, report: dict, outs: list = None):
        self.__dict__.update(report)
        self.outs = outs

    def __bool__(self):
        return bool(max([self.error_count, self.failure_count, self.manual_check_count]) == 0)

    def __str__(self):
        import re
        return self.outs

    @property
    def error_count(self):
        return (lambda x: int(x) if x else x)(self.__dict__.get("summary", {}).get("error"))

    @property
    def failure_count(self):
        return (lambda x: int(x) if x else x)(self.__dict__.get("summary", {}).get("failure"))

    @property
    def get_failures(self):
        return [ x for x in next(g.get('checks', []) for g in self.groups) if x['result'] in ['error', 'failure', 'manual_check']]

    @property
    def skipped_count(self):
        return (lambda x: int(x) if x else x)(self.__dict__.get("summary", {}).get("skipped", 0))

    @property
    def manual_check_count(self):
        return (lambda x: int(x) if x else x)(self.__dict__.get("summary", {}).get("manual_check", 0))

    @property
    def not_applicable_count(self):
        return (lambda x: int(x) if x else x)(self.__dict__.get("summary", {}).get("not_applicable", 0))

    @property
    def warning_count(self):
        return (lambda x: int(x) if x else x)(self.__dict__.get("summary", {}).get("warning", 0))

    @property
    def success_count(self):
        return (lambda x: int(x) if x else x)(self.__dict__.get("summary", {}).get("success", 0))
