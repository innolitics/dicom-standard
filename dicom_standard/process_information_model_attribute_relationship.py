'''
Takes the extracted information model tables to build a list of all
information model-attribute relationships defined in DICOM Standard PS3.4.
'''
from typing import Any, Dict, List, Optional, Tuple, cast
import re
import sys

from dicom_standard import parse_lib as pl
from dicom_standard.extract_information_models import PART
from dicom_standard.hierarchy_utils import get_hierarchy_level, update_hierarchy_position

KEY_TYPE_LABELS = [('matchingKeyType', 'Matching Key Type'), ('returnKeyType', 'Return Key Type')]


def define_all_relationships(information_models: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    all_relationships = []
    for model in information_models:
        for table in model['tables']:
            all_relationships.extend(define_table_relationships(model['id'], table['level'], table['attributes']))
    return all_relationships


def define_table_relationships(model_id: str, level: Optional[str], attributes: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    relationships: List[Dict[str, Any]] = []
    # Most recent relationship at each hierarchy level, used to find the parent of tagless rows
    last_at_level: Dict[int, Dict[str, Any]] = {}
    last_id = [model_id]
    current_level = -1
    for attr in attributes:
        attr_level = get_hierarchy_level(attr['name'])
        if not attr['tag']:
            # Tagless rows such as "All other Attributes of the ... Sequence" aren't attributes;
            # keep their text in the description of the Sequence they belong to
            parent = last_at_level.get(attr_level - 1)
            if parent is not None:
                note = f'<p>{re.sub(r"^>+", "", attr["name"]).strip()}</p>'
                parent['description'] = (parent['description'] or '') + note
            continue
        last_id, current_level = update_hierarchy_position(attr, last_id, current_level)
        relationship = define_relationship(model_id, level, attr, ':'.join(last_id))
        relationships.append(relationship)
        last_at_level[attr_level] = relationship
    return relationships


def define_relationship(model_id: str, level: Optional[str], attr: Dict[str, Any], path: str) -> Dict[str, Any]:
    relationship = {
        'ciodId': model_id,
        'path': path,
        'tag': attr['tag'],
        'level': level,
        'module': attr['module'],
        'matchingKeyType': None,
        'returnKeyType': None,
        'description': None,
        'linkToStandard': attr['linkToStandard'],
    }
    has_description = attr['description'] and pl.text_from_html_string(attr['description'])
    description_parts = [pl.clean_html(attr['description'], PART)] if has_description else []
    for field, label in KEY_TYPE_LABELS:
        key_type, condition = split_key_type(attr[field])
        relationship[field] = key_type
        if condition:
            description_parts.append(f'<p>{label} {key_type}: {condition}</p>')
    relationship['description'] = ''.join(part for part in description_parts if part) or None
    return relationship


def split_key_type(key_type_field: Optional[str]) -> Tuple[Optional[str], Optional[str]]:
    '''
    Split a key type cell into the key type and its condition, if any.

    Examples:
        "1C\\n\\nShall be present if ..." --> ("1C", "Shall be present if ...")
        "OC - May be present only if ..." --> ("OC", "May be present only if ...")
    '''
    if not key_type_field or not key_type_field.strip():
        return None, None
    key_type, *rest = key_type_field.strip().split(maxsplit=1)
    condition = re.sub(r'^-\s+', '', rest[0]) if rest else ''
    return key_type, ' '.join(condition.split()) or None


if __name__ == '__main__':
    information_models = cast(List[Dict[str, Any]], pl.read_json_data(sys.argv[1]))
    relationships = define_all_relationships(information_models)
    pl.write_pretty_json(relationships)
