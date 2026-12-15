'''
Load the information models (Query/Retrieve, worklist and similar C-FIND/C-MOVE/C-GET models)
from DICOM Standard PS3.4. Each model's key attribute tables are flattened into one list of
rows per table, with "Include Table" macro rows expanded in place.
Output the models in JSON format, one entry per information model.
'''
from typing import Any, Dict, List, Optional, Tuple
import re
import sys

from bs4 import BeautifulSoup, Tag

from dicom_standard import parse_lib as pl
from dicom_standard.hierarchy_utils import get_hierarchy_markers
from dicom_standard.table_utils import expand_spans, get_short_standard_link, tdiv_to_table_list

PART = 'part04'
INFORMATION_MODEL = 'Information Model'

# The tables of each model are listed explicitly because the standard doesn't link a model to its tables:
# e.g. the Study Root Query/Retrieve Information Model reuses the Patient Root Series and Instance level
# tables by prose ("same as ..."), and section BB.6.1 holds three models.
# (section ID for the description, model name, [(table ID, Query/Retrieve level or None), ...])
INFORMATION_MODELS: List[Tuple[str, str, List[Tuple[str, Optional[str]]]]] = [
    ('sect_C.6.1.1', 'Patient Root Query/Retrieve Information Model',
        [('table_C.6-1', 'Patient'), ('table_C.6-2', 'Study'), ('table_C.6-3', 'Series'), ('table_C.6-4', 'Composite Object Instance')]),
    ('sect_C.6.2.1', 'Study Root Query/Retrieve Information Model',
        [('table_C.6-5', 'Study'), ('table_C.6-3', 'Series'), ('table_C.6-4', 'Composite Object Instance')]),
    ('sect_K.6.1.2', 'Modality Worklist Information Model', [('table_K.6-1', None)]),
    ('sect_Q.4.3.1', 'Relevant Patient Information Model', [('table_Q.4-1', None)]),
    ('sect_U.6.1', 'Hanging Protocol Information Model', [('table_U.6-1', None)]),
    ('sect_V.6.1.2', 'Product Characteristics Query Information Model', [('table_V.6-1', None)]),
    ('sect_V.6.2.2', 'Substance Approval Query Information Model', [('table_V.6-2', None)]),
    ('sect_X.6.1', 'Color Palette Information Model', [('table_X.6-1', None)]),
    ('sect_Y.6.1.1', 'Composite Instance Root Retrieve Information Model',
        [('table_Y.6-1', 'Composite Instance'), ('table_Y.6-2', 'Frame')]),
    ('sect_Z.6.1.1', 'Composite Instance Retrieve Without Bulk Data Information Model', [('table_Z.6-1', 'Composite Instance')]),
    ('sect_BB.6.1', 'Implant Template Information Model', [('table_BB.6-1', None)]),
    ('sect_BB.6.1', 'Implant Assembly Template Information Model', [('table_BB.6-2', None)]),
    ('sect_BB.6.1', 'Implant Template Group Information Model', [('table_BB.6-3', None)]),
    ('sect_HH.6.1', 'Defined Procedure Protocol Information Model', [('table_HH.6-1', None)]),
    ('sect_II.6.1', 'Protocol Approval Information Model', [('table_II.6-1', None)]),
    ('sect_JJ.2', 'Inventory Q/R Information Model', [('table_JJ.2-1', None)]),
]

# Column header (lower case, whitespace removed) -> field name. Columns mapped to None are not extracted.
COLUMN_FIELDS: Dict[str, Optional[str]] = {
    'attributename': 'name',
    'description/module': 'name',
    'name': 'name',
    'tag': 'tag',
    # Query/Retrieve level tables (and their Code Value Keys macros) give a single key type (PS3.4 C.1.2)
    'type': 'matchingKeyType',
    'usage': 'matchingKeyType',
    'matchingkeytype': 'matchingKeyType',
    'returnkeytype': 'returnKeyType',
    'remark/matchingtype': 'description',
    'remark/returnkeytype': 'description',
    'condition': 'description',
    # The SCU/SCP usage of the coded entry macros applies to DIMSE-N services, not to the information models
    'usage(scu/scp)': None,
}

# (table ID, attribute name, tag in the table) -> correct tag
TAG_CORRECTIONS = {
    # Standard workaround: The "Implant Assembly Template Name" row of Table BB.6-2 has an empty Tag cell
    # https://dicom.nema.org/medical/dicom/current/output/chtml/part04/sect_BB.6.html#table_BB.6-2
    ('table_BB.6-2', 'Implant Assembly Template Name', ''): '(0076,0001)',
    # Standard workaround: Table BB.6-3 gives "Implant Template Group Name" the tag (0078,0000) instead of (0078,0001)
    # https://dicom.nema.org/medical/dicom/current/output/chtml/part04/sect_BB.6.html#table_BB.6-3
    ('table_BB.6-3', 'Implant Template Group Name', '(0078,0000)'): '(0078,0001)',
}

RowType = Dict[str, Any]


def column_fields(tdiv: Tag) -> List[Optional[str]]:
    headers = [re.sub(r'\s', '', th.get_text()).lower() for th in tdiv.find('thead').find_all('th')]
    unknown_headers = [header for header in headers if header not in COLUMN_FIELDS]
    if unknown_headers:
        raise ValueError(f'Unknown column(s) {unknown_headers} in {tdiv.a.get("id")}')
    return [COLUMN_FIELDS[header] for header in headers]


def include_target(cell: Tag) -> Optional[str]:
    '''
    Return the ID of the table referenced by an "Include Table" row, or None if the row is not an include.
    '''
    text = cell.get_text().strip()
    if not re.sub(r'^>+', '', text).strip().startswith('Include'):
        return None
    link = cell.find('a', class_='xref', href=re.compile(r'^#table_'))
    if link is None:
        raise ValueError(f'Include row does not reference a table in {PART}: {text}')
    return link['href'][1:]


def is_group_header(row: List[Optional[Tag]]) -> bool:
    # A module group header spans all columns of the table
    return len(row) > 1 and row[0] is not None and all(cell is None for cell in row[1:])


def table_rows(standard: BeautifulSoup, table_id: str, hierarchy_marker: str = '',
               include_stack: Tuple[str, ...] = ()) -> List[RowType]:
    '''
    Return the attribute rows of a table, recursively expanding "Include Table" rows. Included rows
    are nested at the hierarchy level of the include row. Module group header rows set the `module` of
    the rows that follow them.
    '''
    if table_id in include_stack:
        raise ValueError(f'Circular include of {table_id}')
    tdiv = find_tdiv(standard, table_id)
    fields = column_fields(tdiv)
    link = get_short_standard_link(tdiv, PART)
    rows: List[RowType] = []
    module = None
    for row in expand_spans(tdiv_to_table_list(tdiv)):
        target = include_target(row[0])
        if target is not None:
            include_marker = hierarchy_marker + get_hierarchy_markers(row[0].get_text())
            for included_row in table_rows(standard, target, include_marker, include_stack + (table_id,)):
                included_row['module'] = included_row['module'] or module
                rows.append(included_row)
        elif is_group_header(row):
            module = row[0].get_text().strip()
        else:
            attribute: RowType = {'matchingKeyType': None, 'returnKeyType': None, 'description': None}
            for field, cell in zip(fields, row):
                if field is not None and cell is not None:
                    attribute[field] = str(cell) if field == 'description' else cell.get_text().strip()
            attribute['tag'] = TAG_CORRECTIONS.get((table_id, attribute['name'], attribute['tag']), attribute['tag'])
            attribute['name'] = hierarchy_marker + attribute['name']
            attribute['module'] = module
            attribute['linkToStandard'] = link
            rows.append(attribute)
    return rows


def find_tdiv(standard: BeautifulSoup, table_id: str) -> Tag:
    anchor = standard.find('a', id=table_id)
    if anchor is None or anchor.parent.get('class') != ['table']:
        raise ValueError(f'Table {table_id} not found in {PART}')
    return anchor.parent


def model_description(standard: BeautifulSoup, section_id: str, name: str) -> str:
    '''
    Return the first paragraph of the section that names the model, or else the first paragraph.
    Some sections describe several models, e.g. BB.6.1 has one paragraph each for three models.
    '''
    section = standard.find('a', id=section_id).find_parent('div', class_='section')
    paragraphs = section.find_all('p')
    naming_paragraphs = [p for p in paragraphs if name in ' '.join(p.get_text().split())]
    return str(naming_paragraphs[0] if naming_paragraphs else paragraphs[0])


def extract_information_model(standard: BeautifulSoup, section_id: str, name: str,
                              tables: List[Tuple[str, Optional[str]]]) -> Dict[str, Any]:
    first_table_id = tables[0][0]
    return {
        'name': name,
        'id': pl.create_slug(name),
        'description': model_description(standard, section_id, name),
        'linkToStandard': get_short_standard_link(find_tdiv(standard, first_table_id), PART),
        'iodType': INFORMATION_MODEL,
        'tables': [{'level': level, 'attributes': table_rows(standard, table_id)} for table_id, level in tables],
    }


if __name__ == '__main__':
    standard = pl.parse_html_file(sys.argv[1])
    information_models = [extract_information_model(standard, *model) for model in INFORMATION_MODELS]
    pl.write_pretty_json(information_models)
