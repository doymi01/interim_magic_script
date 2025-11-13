##################################################
# PROCESS SEED
##################################################
DEBUG = False
TRACE = False
# import xml.etree.ElementTree as ET
from lxml import etree as ET

from ...common.wrappers import trace_wrapper



@trace_wrapper()
def process_seed(root):
  """Processes a seed element and returns number of elements in the root element .

  :param root: [description]
  :type root: [type]
  :return: [description]
  :rtype: [type]
  """
  warnings = set()
  errors = set()
  info = set()

  for element in root.findall('.//seed/..'):
    e_path = ET.ElementTree(root).getpath(element)
    _seed = element.find('seed')
    warnings = warnings.union({f"Deprecated XML Tag: '{_seed.tag}' corrected in '{element.tag}'"})
    initial = ET.Element('initialValue')
    initial.text = str(_seed.text)
#     element.insert(list(element).index(_seed), ET.Comment(ET.tostring(_seed, method='c14n', with_tail=False, with_comments=False).strip()))
    element.insert(list(element).index(_seed), initial)
    element.remove(_seed)
  return warnings, errors, info