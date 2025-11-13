import logging
import re

from .. import *
from ...common.wrappers import trace_wrapper
from ....adapters import SplunkConfParser

logger = logging.getLogger(__name__)
debug = logger.debug

@trace_wrapper()
def common_filters(confObj: SplunkConfParser,
                   disallowed_stanzas: list,
                   disallowed_options: list,
                   allowed_stanzas: list,
                   allowed_options: list):

    warnings = set()
    errors = set()

    re_disallowed_stanzas = re.compile("|".join(disallowed_stanzas), flags=re.IGNORECASE)
    re_disallowed_options = re.compile("|".join(disallowed_options), flags=re.IGNORECASE)
    re_allowed_stanzas = re.compile("|".join(allowed_stanzas), flags=re.IGNORECASE)
    re_allowed_options = re.compile("|".join(allowed_options), flags=re.IGNORECASE)

    if allowed_stanzas:
        for section in [s for s in confObj.sections() if not re_allowed_stanzas.search(s)]:
            debug("removing stanza %s", section)
            warnings = warnings.union({(f"Prohibited Stanza: '{section}' removed")})
            confObj.remove_section(section)

    if allowed_options:
        for section in confObj.sections():
            for option in [ k for k,v in confObj.items(section) if not re_allowed_options.search(k)]:
                debug("removing %s, %s", section, option)
                warnings = warnings.union({(f"Prohibited Option: '{option}' removed from '{section}'")})
                confObj.remove_option(section, option)

    if disallowed_stanzas:
        for section in [s for s in confObj.sections() if re_disallowed_stanzas.search(s)]:
            debug("removing stanza %s", section)
            warnings = warnings.union({(f"Prohibited Stanza: '{section}' removed")})
            confObj.remove_section(section)

    if disallowed_options:
        for section in confObj.sections():
            for option in [ k for k,v in confObj.items(section) if re_disallowed_options.search(k)]:
                debug("removing %s, %s", section, option)
                warnings = warnings.union({(f"Prohibited Option: '{option}' removed from '{section}'")})
                confObj.remove_option(section, option)

    return confObj, errors, warnings