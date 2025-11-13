##################################################
# PROCESS REFRESH_AUTO_INTERVAL
##################################################
from lxml import etree as ET

from ...common.wrappers import trace_wrapper


@trace_wrapper()
def process_refresh_auto_interval(root):
  warnings = set()
  errors = set()
  info = set()

  for element in root.findall(".//option[@name='refresh.auto.interval']/.."):
    e_path = ET.ElementTree(root).getpath(element)
    _option = element.find("option[@name='refresh.auto.interval']")
    _search = element.find('search')
    warnings = warnings.union({f"Deprecated XML Option: '{ET.tostring(_option).decode('utf-8')}' corrected in '{e_path}'"})
    refresh = ET.SubElement(_search, 'refresh')
    refresh.text = str(_option.text)

#     element.insert(list(element).index(_option), ET.Comment(ET.tostring(_option, method='c14n', with_tail=False, with_comments=False).strip()))
    element.remove(_option)

  return warnings, errors, info