from bs4 import BeautifulSoup
import pytest

import dicom_standard.extract_ciod_module_tables as e
from dicom_standard.table_utils import get_chapter_tables, tables_to_json
from tests.standard_snippets import normalized_iod_chapter


@pytest.fixture
def normalized_iods():
    standard = BeautifulSoup(normalized_iod_chapter, 'html.parser')
    tables, tdivs = get_chapter_tables(standard, 'chapter_B', e.is_valid_ciod_table)
    return tables_to_json(tables, tdivs,
                          lambda table: e.ciod_table_to_dict(table, e.COLUMN_TITLES_NORMALIZED),
                          lambda table_with_tdiv: e.get_table_with_metadata(table_with_tdiv, e.NORMALIZED))


def test_ciod_table_to_dict_normalized_columns():
    table = [['SOP Common', 'C.12.1', 'Contains SOP Common information']]
    expected = [{'module': 'SOP Common', 'referenceFragment': 'C.12.1', 'description': 'Contains SOP Common information'}]
    assert e.ciod_table_to_dict(table, e.COLUMN_TITLES_NORMALIZED) == expected


def test_ciod_table_to_dict_defaults_to_composite_columns():
    table = [['Patient', 'Patient', 'C.7.1.1', 'M']]
    expected = [{'informationEntity': 'Patient', 'module': 'Patient', 'referenceFragment': 'C.7.1.1', 'usage': 'M'}]
    assert e.ciod_table_to_dict(table) == expected


def test_chapter_iod_types():
    iod_types = {chapter_id: iod_type for chapter_id, iod_type, _ in e.CHAPTERS}
    assert iod_types == {'chapter_A': 'Composite', 'chapter_F': 'Composite', 'chapter_B': 'Normalized'}


def test_normalized_iod_skips_retired_section(normalized_iods):
    assert [iod['name'] for iod in normalized_iods] == ['Basic Film Session']


def test_normalized_iod_metadata(normalized_iods):
    iod = normalized_iods[0]
    assert iod['id'] == 'basic-film-session'
    assert iod['iodType'] == 'Normalized'
    assert 'describes the presentation parameters' in iod['description']
    assert iod['linkToStandard'] == 'http://dicom.nema.org/medical/dicom/current/output/chtml/part03/sect_B.7.2.html#table_B.7-1'


def test_normalized_iod_modules_have_no_usage(normalized_iods):
    modules = normalized_iods[0]['modules']
    assert len(modules) == 2
    for module in modules:
        assert set(module.keys()) == {'module', 'referenceFragment', 'description'}
