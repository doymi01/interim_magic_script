##################################################
# PROCESS LATEST
##################################################
from lxml import etree as ET

from ...common.wrappers import trace_wrapper
from ...magic_script.utils import inspect_search


@trace_wrapper()
def all_searches(root):
    """Fix broken attempts to pass vetting by inexperienced
    consultants using "search & replace" for deprecated search
    tags. (i.e. replace populatingSearch tag with search)
    which leaves lots of broken elements as the correct replacement
    requires relocation of attributes to tags as well as renaming
    the original tag.

    :param root: [description]
    :type root: [type]
    :return: [description]
    :rtype: [type]
    """
    warnings = set()
    errors = set()
    info = set()
    index_ref = set()
    keys = set()

    for element in root.xpath('.//search[not(@ref)]'):
        if 'query' not in [ x.tag for x in element ]:
            _query = ET.SubElement(element, 'query')
            if element.text is not None:
                _query.text = ET.CDATA(element.text)
                element.text = None

        # broken populating search
        item_list = [
            'earliest',
            'latest',
            'fieldForValue',
            'fieldForLabel'
        ]

        for item in item_list:
            _value = element.attrib.get(item)
            if _value:
                if item not in [x.tag for x in element]:
                    new = ET.SubElement(element, item)
                    new.text = str(_value)
                del element.attrib[item]

        _query = element.find('query')
        e_path = ET.ElementTree(root).getpath(_query)
        warnings, errors, info, index_ref, keys = map(lambda x, y: x.union(y), inspect_search(_query.text, e_path), [warnings, errors, info, index_ref, keys])

    return warnings, errors, info, index_ref, keys
