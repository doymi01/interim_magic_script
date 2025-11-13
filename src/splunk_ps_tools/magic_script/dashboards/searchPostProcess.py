##################################################
# PROCESS SEARCHPOSTPROCESS
##################################################
DEBUG = False
TRACE = False
# import xml.etree.ElementTree as ET
from lxml import etree as ET

from ...common.wrappers import trace_wrapper



@trace_wrapper()
def process_searchPostProcess(root):
  """Processes search post process tags and comments .

  :param root: [description]
  :type root: [type]
  :return: [description]
  :rtype: [type]
  """
  warnings = set()
  errors = set()
  info = set()

  for element in root.findall(".//searchPostProcess/.."):
    e_path = ET.ElementTree(root).getpath(element)
    _search = element.find('searchPostProcess')
    if _search.text is not None:
      warnings = warnings.union({f"Deprecated XML Tag: '{_search.tag}' corrected in '{e_path}'"})
      search = ET.Element('search', attrib={'base': 'base_search'})
      query = ET.SubElement(search, 'query')
      query.text = _search.text
      element.insert(list(element).index(_search), search)
      element.remove(_search)
    else:
      errors = errors.union({f"Manual Remediation Required: '{_search.tag}' NOT corrected in '{e_path}'"})
      
  return warnings, errors, info