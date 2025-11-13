import io
import re
from configparser import (DEFAULTSECT, ConfigParser, DuplicateOptionError,
                          DuplicateSectionError, MissingSectionHeaderError,
                          ParsingError)

import chardet

# from splunk_ps_tools.common.preamble import *
from ...common import GLOBAL, PSCommonBaseClass, trace_wrapper
from ...common.exceptions import (PSCommonRecoverableError,
                                               PSCommonUnrecoverableError)

from ..exceptions import AppProcessingError, BadConfError


class SplunkInterpolation:
    """Handle replacements in values specific to Splunk"""

    def before_get(self, parser, section, option, value, defaults):
        try:
            value = parser._unescape(value)
        except Exception as exc:
            raise BadConfError(exc, f'Syntax Error near [{section}] {option}') from None
        return value

    def before_set(self, parser, section, option, value):
        try:
            value = parser._escape(value)
        except Exception as exc:
            raise BadConfError(exc, f'Syntax Error near [{section}] {option}') from None
        return value

    def before_read(self, parser, section, option, value):
        try:
            value = parser._escape(value)
        except Exception as exc:
            raise BadConfError(exc, f'Syntax Error near [{section}] {option}') from None
        return value

    def before_write(self, parser, section, option, value):
        try:
            value = parser._unescape(value)
        except Exception as exc:
            raise BadConfError(exc, f'Syntax Error near [{section}] {option}') from None
        return value

class SplunkConfParser(ConfigParser):
    # override section header regex to support brackets inside
    SECTCRE = re.compile(r'\[\s*(?P<header>.+?)\s*\]\s*$')
    ESC_NL = '\03'
    NONAME = '##--NONAME--##'
    NOSECTION = 'default'
    AS_IS_SECTIONS = [NONAME]

    REPLACE_MAP = [
        (r'(?m)(?<!\\)\\$\n', ESC_NL, r'\\\n')
    ]

    empty_name = re.compile(r'(?m)^\[\s*\]\s*$')

    def __init__(self, allow_no_value=True, defaults=None, default_section=DEFAULTSECT):
        PSCommonBaseClass.__init__(self)
        self.optionxform = str
        super().__init__(
            delimiters="=",
            comment_prefixes="#",
            # inline_comment_prefixes="#",
            allow_no_value=allow_no_value,
            defaults=defaults,
            strict=False,
            interpolation=SplunkInterpolation(),
            dict_type=dict)

    ##################################################
    # STATIC METHODS
    ##################################################

    @staticmethod
    @trace_wrapper()
    def fix_conf_file(filename, encoding='utf-8-sig'):

        with open(filename, 'rb') as f:
            raw_data = f.read()

        result = chardet.detect(raw_data)
        encoding = result['encoding']
        confidence = result['confidence']

        data = raw_data.decode(encoding)
        # self.logger.debug(f"Encoding: {encoding}, Confidence: {confidence}")


        # try:
        #     with open(filename, "r", encoding=encoding) as f:
        #         data = f.read()
        # except UnicodeDecodeError:
        #     with open(filename, "r", encoding='cp1252') as f:
        #         data = f.read()

        # added to remove BOM
        data = re.sub(r"^\xfe\xff|^\xff\xfe|^\xef\xbb\xbf", "", data)

        # fix windows CRLF
        data = SplunkConfParser.fix_newlines(data)

        # added to remove trailing whitespace
        # removed to allow manual fixing only if required
        # data = re.sub(r"[ \r\t\f]+$", "", data, flags=re.MULTILINE)
        # data = re.sub(r"[\s]*$", "", data)

        # ironically we are going to add the space after an equal sign even at the end of the line
        # it's a configparser thing to avoid showing diffs when using 'space_around_delimters'
        # data = re.sub(r'=$', r'= ', data, flags=re.MULTILINE)

        # remove leading and trailing linefeeds
        data = data.strip() + "\n"

        return data


    @staticmethod
    @trace_wrapper()
    def fix_newlines(data):
        # replace Windows CRLF with LF
        return data.replace('\r\n', '\n')

    @staticmethod
    @trace_wrapper()
    def _sort_options(items):
        return {k: v for k, v in sorted(items, key=lambda x: x[0].lower())}

    ############################################################
    # DUNDER METHODS
    ############################################################

    def __add__(self, value):
        return self.add(value)

    def __bool__(self):
        return not self.is_empty

    def __sub__(self, value):
        return self.subtract(value)

    def __str__(self):
        if self.is_empty:
            return ''

        with io.StringIO() as f:
            self.write(f)
            f.seek(0)
            data = f.read()
        return str(data)

    ############################################################
    # INTERNAL METHODS
    ############################################################

    @trace_wrapper()
    def _preprocess_string(self, data):
        # replace the empty bracket stanzas
        data = re.sub(r'(?m)^\[\s*\]\s*$', fr'[{SplunkConfParser.NONAME}]', data)
        repl = SplunkConfParser.REPLACE_MAP[0]
        # replace the escaped newlines
        data = re.sub(repl[0], repl[1], data)
        # remove bad escapes
        data = re.sub(rf'\s*{repl[1]}\s*(?=((?:{repl[1]})*?)\s*=\s.*)', r'\n', data)
        # added to strip trailing items from stanza lines
        data = re.sub(r'^(\[.*\])(.*)$', r'\1', data, flags=re.MULTILINE)

        return data

    @trace_wrapper()
    def _escape(self, data):
        # data = re.sub(r'(?m)^\[\s*\]\s*$', fr'[{SplunkConfParser.NONAME}]', data)
        for repl in SplunkConfParser.REPLACE_MAP:
            # use regex to match for more granularity
            data = re.sub(repl[0], repl[1], data)
        return data

    @trace_wrapper()
    def _unescape(self, data):
        # data = re.sub(fr'\[{SplunkConfParser.NONAME}\]', r'[]', data)
        for repl in SplunkConfParser.REPLACE_MAP:
            data = re.sub(repl[1], repl[2], data)
        return data

    def _sort(self):
        _tmp = SplunkConfParser()
        for section in [self.NOSECTION, self.NONAME, 'app']:
            if self.has_section(section):
                _tmp.add_section(section)
                _tmp[section].update(self._sort_options(self.items(section)))

        for section in [ s for s in sorted(self.sections(), key=lambda x: x.lower()) if s not in [self.NOSECTION, self.NONAME, 'app']]:
            _tmp.add_section(section)
            _tmp[section].update(self._sort_options(self.items(section)))

        return _tmp

    ############################################################
    # OVERRIDE METHODS
    ############################################################

    @trace_wrapper(True)
    def read_string(self, string, source='<string>'):
        """Read configuration from a given string."""
        super().read_string(string, source=source)

    @trace_wrapper()
    def write(self, fp, space_around_delimiters=True, suppress_header=False):
        if not suppress_header:
            fp.write(f"# Processed by The Magic Script\n# Version: {GLOBAL.__version__}\n\n")
        super().write(fp, space_around_delimiters=space_around_delimiters)

    @trace_wrapper()
    def _write_section(self, fp, section_name, section_items, delimiter):
        """Write a single section to the specified `fp`.
        return what is written for the debug wrapper"""

        debug_result = ["[{}]\n".format(section_name.replace(self.NONAME, ''))]

        fp.write("[{}]\n".format(section_name.replace(self.NONAME, '')))
        for key, value in section_items:
            value = self._interpolation.before_write(self, section_name, key,
                                                     value)
            if value is not None or not self._allow_no_value:
                value = delimiter + str(value)
                if value.endswith("\\"):
                    value = value + " "
            else:
                value = ""

            debug_result.append("{}{}\n".format(key, value))
            fp.write("{}{}\n".format(key, value))
        fp.write("\n")

        return "\n".join(debug_result)

    ############################################################
    # IMPLEMENTATION
    ############################################################

    def subtract(self, confObj):
        _result = SplunkConfParser()
        _result.read_dict(self)
        # sections that are in both
        for section in list(set(_result.sections()).intersection(confObj.sections())):
            for key, val in _result.items(section):
                # items that are the same
                for key in [ k for k, v in _result.items(section) if confObj.has_option(section, k) and v == confObj.get(section, k)]:
                    _result.remove_option(section, key)

            if len(_result.items(section)) == 0:
                _result.remove_section(section)

        return _result

    def diff(self, confObj):
        return self.subtract(confObj)

    def add(self, confObj):
        _result = SplunkConfParser()
        _result.read_dict(self)
        _result.read_dict(confObj)
        return _result

    def get_as_one_line(self, section, option):
        return self.get(section, option, raw=True).replace(self.ESC_NL, ' ')

    def merge(self, confObj):
        return self.add(confObj)

    # def delta(self, confObj):
    #     _result = {'created': [], 'updated': [], 'deleted': []}
    #     _combined = self + confObj
    #     set_a = set(self.sections())
    #     set_b = set(confObj.sections())
    #     set_c = set(_combined.sections())

    #     in_a = set_c.intersection(set_a)
    #     in_b = set_c.intersection(set_b)

    #     for section in sorted(list(set_c)):
    #         if self.has_section(section):
    #             # matching stanza -- check options
    #             _result['updated'].extend([f"{k} = {v}" for k,v in _combined.items(section) if v != self.get(section, k)])
    #         else:
    #             _result["created"].append(f'[{section}]')
    #             for key, val in _combined.items(section):
    #                 _result['created'].append(f'{key} = {val}')


    def dict(self, sorted=False):
        if sorted:
            _tmp = self.sorted()
        else:
            _tmp = SplunkConfParser()
            _tmp.read_dict(self)

        return {section: {option: value for option, value in _tmp.items(section)} for section in _tmp.sections()}

    def dump(self, fp, space_around_delimiters=True, sorted=False, suppress_header=False):
        if not sorted:
            self.write(fp, space_around_delimiters=space_around_delimiters, suppress_header=suppress_header)
        else:
            self._sort().write(fp, space_around_delimiters=space_around_delimiters, suppress_header=suppress_header)

    def dumps(self, space_around_delimiters=True, sorted=False, suppress_header=False):

        if self.is_empty: return ''
        
        with io.StringIO() as fp:
            if not sorted:
                self.write(fp, space_around_delimiters=space_around_delimiters, suppress_header=suppress_header)
            else:
                self._sort().write(fp, space_around_delimiters=space_around_delimiters, suppress_header=suppress_header)
            fp.seek(0)
            data = fp.read()

        return str(data)

    def load(self, filepath, source=None):
        if source is None:
            source=filepath
        try:
            rawdata = SplunkConfParser.fix_conf_file(filepath, encoding='utf-8-sig')
        except Exception as e:
            raise PSCommonRecoverableError(filepath=filepath, exception=e) from None
        # rawdata = self._escape(rawdata)
        rawdata = self._preprocess_string(rawdata)
        try:
            super().read_string(rawdata, source=source)
        except MissingSectionHeaderError:
            super().read_string(f'[{SplunkConfParser.NOSECTION}]\n{rawdata}', source=source)
        # except ParsingError as e:
        #     raise PSCommonRecoverableError(filepath=filepath, exception=e) from None

        return self

    def loads(self, rawdata:str, source='<string>'):
        """load from string

        Args:
            string (str): conf file string
        """
        # rawdata = self._escape(rawdata)
        rawdata = self._preprocess_string(rawdata)
        try:
            super().read_string(rawdata, source=source)
        except MissingSectionHeaderError:
            # super().read_string('[default]\n' + rawdata)
            super().read_string(f'[{SplunkConfParser.NOSECTION}]\n{rawdata}', source=source)

        return self

    def sorted(self):
        return self._sort()

    @property
    def is_empty(self):
        return bool(self.dict() == {})
        # return len(self.__str__().strip()) == 0
