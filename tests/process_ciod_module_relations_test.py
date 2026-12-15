import pytest

from dicom_standard.process_ciod_module_relationship import define_ciod_module_relationship, expand_conditional_statement


def test_expand_conditional_statement_normal_cases():
    assert expand_conditional_statement('C') == ('C', None)
    assert expand_conditional_statement('M') == ('M', None)
    assert expand_conditional_statement('U') == ('U', None)


def test_expand_conditional_statement_with_conditional_statement():
    assert expand_conditional_statement('C - Hello') == ('C', 'Hello')


def test_expand_conditional_statement_discards_comments_after_user_optional():
    assert expand_conditional_statement('U - Comment') == ('U', None)


def test_expand_conditional_statement_with_conditional_statement_containing_dashes():
    assert expand_conditional_statement('C - Has - Dashes') == ('C', 'Has - Dashes')


def test_expand_conditional_statement_raises_if_empty():
    with pytest.raises(Exception):
        expand_conditional_statement()


def test_define_ciod_module_relationship_for_normalized_iod():
    module = {
        'module': '<td><p>SOP Common</p></td>',
        'referenceFragment': '<td><p><a href="#sect_C.12.1">C.12.1</a></p></td>',
        'description': '<td><p>Contains SOP Common information</p></td>',
    }
    assert define_ciod_module_relationship('Basic Film Session', module) == {
        'ciodId': 'basic-film-session',
        'moduleId': 'sop-common',
        'usage': None,
        'conditionalStatement': None,
        'informationEntity': 'Basic Film Session',
    }


def test_define_ciod_module_relationship_for_composite_iod():
    module = {
        'informationEntity': '<td><p>Patient</p></td>',
        'module': '<td><p>Patient</p></td>',
        'referenceFragment': '<td><p>C.7.1.1</p></td>',
        'usage': '<td><p>C - Required if present</p></td>',
    }
    assert define_ciod_module_relationship('CT Image', module) == {
        'ciodId': 'ct-image',
        'moduleId': 'patient',
        'usage': 'C',
        'conditionalStatement': 'Required if present',
        'informationEntity': 'Patient',
    }
