##################################################
# PROCESS POPULATINGSEARCH
##################################################
DEBUG = False
TRACE = False
# import xml.etree.ElementTree as ET
from lxml import etree as ET

from ...common.wrappers import trace_wrapper



@trace_wrapper()
def process_populatingSearch(root):
  """Processes the populating search element and adds it to the xml element .

  :param root: [description]
  :type root: [type]
  :return: [description]
  :rtype: [type]
  """
  warnings = set()
  errors = set()
  info = set()
  for element in root.findall('.//populatingSearch/..'):
    e_path = ET.ElementTree(root).getpath(element)
    _search = element.find('populatingSearch')
    warnings = warnings.union({f"Deprecated XML Tag: '{_search.tag}' corrected in '{e_path}'"})
    try:
      _earliest = _search.attrib['earliest']
    except KeyError:
      _earliest = None
    try:
      _latest = _search.attrib['latest']
    except KeyError:
      _latest = None
    _value = _search.attrib['fieldForValue']
    _label = _search.attrib['fieldForLabel']
    search = ET.Element('search')
    query = ET.SubElement(search, 'query')
    query.text = _search.text
    if _earliest is not None:
      earliest = ET.SubElement(search, 'earliest')
      earliest.text = str(_earliest)
    if _latest is not None:
      latest = ET.SubElement(search, 'latest')
      latest.text = str(_latest)
    if element.find('fieldForValue') is None:
      value = ET.SubElement(element, 'fieldForValue')
      value.text = str(_value)
    if element.find('fieldForLabel') is None:
      label = ET.SubElement(element, 'fieldForLabel')
      label.text = str(_label)

    element.insert(list(element).index(_search), search)
    element.remove(_search)

  return warnings, errors, info