'''
Unit tests covering `extract_information_models.py` and
`process_information_model_attribute_relationship.py`.
'''
from typing import List

from bs4 import BeautifulSoup
import pytest

import dicom_standard.extract_information_models as e
import dicom_standard.process_information_model_attribute_relationship as p


def html_table(table_id: str, headers: List[str], rows: List[List[str]]) -> str:
    '''
    Build a PS3.4-style table. A row with a single cell spans all columns, like
    "Include Table" rows and module group header rows in the standard.
    '''
    def cells(row):
        if len(row) == 1:
            return f'<td colspan="{len(headers)}" rowspan="1"><p>{row[0]}</p></td>'
        return ''.join(f'<td colspan="1" rowspan="1"><p>{cell}</p></td>' for cell in row)
    header_html = ''.join(f'<th>{header}</th>' for header in headers)
    rows_html = ''.join(f'<tr>{cells(row)}</tr>' for row in rows)
    return f'''
<div class="section">
<div class="titlepage"><div><div><h3 class="title"><a id="sect_{table_id[6:]}"></a>Section</h3></div></div></div>
<div class="table">
<a id="{table_id}"></a>
<p class="title"><strong>Table {table_id[6:]}</strong></p>
<div class="table-contents"><table>
<thead><tr>{header_html}</tr></thead>
<tbody>{rows_html}</tbody>
</table></div>
</div>
</div>
'''


def include(marker: str, table_id: str) -> List[str]:
    return [f'{marker}Include <a class="xref" href="#{table_id}">Table {table_id[6:]}</a>']


QR_HEADERS = ['Attribute Name', 'Tag', 'Type']
KEY_HEADERS = ['Description / Module', 'Tag', 'Matching Key Type', 'Return Key Type', 'Remark / Matching Type']

standard_html = ''.join([
    html_table('table_C.6-2', QR_HEADERS, [
        ['Study Date', '(0008,0020)', 'R'],
        ['Procedure Code Sequence', '(0008,1032)', 'O'],
        include('&gt;', 'table_C.6-2a'),
        ['All other Attributes at Study Level', '', 'O'],
    ]),
    html_table('table_C.6-2a', ['Attribute Name', 'Tag', 'Usage'], [
        include('', 'table_C.6-2b'),
        ['Equivalent Code Sequence', '(0008,0121)', 'O'],
        include('&gt;', 'table_C.6-2b'),
    ]),
    html_table('table_C.6-2b', ['Attribute Name', 'Tag', 'Usage'], [
        ['Code Value', '(0008,0100)', 'OC - May be present only if short'],
    ]),
    html_table('table_K.6-1', KEY_HEADERS, [
        ['Scheduled Procedure Step'],
        ['Scheduled Procedure Step Sequence', '(0040,0100)', 'R', '1', 'Sequence Matching only.'],
        ['&gt;Scheduled Station AE Title', '(0040,0001)', 'R', '1', 'Single Value Matching only.'],
        ['&gt;All other Attributes of the Scheduled Procedure Step Sequence', '', 'O', '3', ''],
        ['Patient Identification'],
        ['Patient ID', '(0010,0020)', 'R', '1C\n\nShall be present if known.', ''],
    ]),
    html_table('table_JJ.2-1', ['Name', 'Tag', 'Matching Key Type', 'Return Key Type', 'Remark / Return Key Type'], [
        ['SOP Instance UID', '(0008,0018)', 'U', '1', ''],
    ]),
    html_table('table_X.1-1', KEY_HEADERS, [include('', 'table_X.9-9')]),
    html_table('table_X.1-2', ['Attribute Name', 'Tag', 'Unexpected'], [['A', '(0008,0018)', 'B']]),
])


@pytest.fixture
def standard():
    return BeautifulSoup(standard_html, 'html.parser')


def test_qr_level_table_expands_nested_includes(standard):
    rows = e.table_rows(standard, 'table_C.6-2')
    assert [(r['name'], r['tag'], r['matchingKeyType']) for r in rows] == [
        ('Study Date', '(0008,0020)', 'R'),
        ('Procedure Code Sequence', '(0008,1032)', 'O'),
        ('>Code Value', '(0008,0100)', 'OC - May be present only if short'),
        ('>Equivalent Code Sequence', '(0008,0121)', 'O'),
        ('>>Code Value', '(0008,0100)', 'OC - May be present only if short'),
        ('All other Attributes at Study Level', '', 'O'),
    ]
    assert all(r['returnKeyType'] is None and r['module'] is None for r in rows)
    assert rows[2]['linkToStandard'].endswith('part04/sect_C.6-2b.html#table_C.6-2b')


def test_group_header_sets_module(standard):
    rows = e.table_rows(standard, 'table_K.6-1')
    assert [r['module'] for r in rows] == ['Scheduled Procedure Step'] * 3 + ['Patient Identification']
    assert rows[0]['returnKeyType'] == '1'
    assert 'Sequence Matching only.' in rows[0]['description']


def test_name_column_shape(standard):
    rows = e.table_rows(standard, 'table_JJ.2-1')
    assert [(r['name'], r['tag'], r['matchingKeyType'], r['returnKeyType']) for r in rows] == [
        ('SOP Instance UID', '(0008,0018)', 'U', '1'),
    ]


def test_unknown_include_target_raises(standard):
    with pytest.raises(ValueError, match='table_X.9-9'):
        e.table_rows(standard, 'table_X.1-1')


def test_unknown_column_raises(standard):
    with pytest.raises(ValueError, match='unexpected'):
        e.table_rows(standard, 'table_X.1-2')


def test_qr_level_relationships(standard):
    rows = e.table_rows(standard, 'table_C.6-2')
    relationships = p.define_table_relationships('patient-root', 'Study', rows)
    assert [r['path'] for r in relationships] == [
        'patient-root:00080020',
        'patient-root:00081032',
        'patient-root:00081032:00080100',
        'patient-root:00081032:00080121',
        'patient-root:00081032:00080121:00080100',
    ]
    assert all(r['level'] == 'Study' and r['ciodId'] == 'patient-root' for r in relationships)
    code_value = relationships[2]
    assert code_value['matchingKeyType'] == 'OC'
    assert code_value['returnKeyType'] is None
    assert code_value['description'] == '<p>Matching Key Type OC: May be present only if short</p>'
    # The top-level "All other Attributes" row has no parent to attach to
    assert relationships[0]['description'] is None


def test_key_attribute_relationships(standard):
    rows = e.table_rows(standard, 'table_K.6-1')
    relationships = p.define_table_relationships('modality-worklist', None, rows)
    assert [r['path'] for r in relationships] == [
        'modality-worklist:00400100',
        'modality-worklist:00400100:00400001',
        'modality-worklist:00100020',
    ]
    sequence, ae_title, patient_id = relationships
    assert sequence['description'].endswith('<p>All other Attributes of the Scheduled Procedure Step Sequence</p>')
    assert (ae_title['module'], ae_title['matchingKeyType'], ae_title['returnKeyType']) == ('Scheduled Procedure Step', 'R', '1')
    assert patient_id['returnKeyType'] == '1C'
    assert patient_id['description'] == '<p>Return Key Type 1C: Shall be present if known.</p>'


@pytest.mark.parametrize('field, expected', [
    (None, (None, None)),
    ('', (None, None)),
    ('-', ('-', None)),
    ('R', ('R', None)),
    ('OC - May be present only if short', ('OC', 'May be present only if short')),
    ('1C\n\nShall be present if\n known.', ('1C', 'Shall be present if known.')),
])
def test_split_key_type(field, expected):
    assert p.split_key_type(field) == expected


def test_registry_names_are_unique():
    ids = [e.pl.create_slug(name) for _, name, _ in e.INFORMATION_MODELS]
    assert len(ids) == len(set(ids)) == 16
    assert all(name.endswith('Information Model') for _, name, _ in e.INFORMATION_MODELS)
