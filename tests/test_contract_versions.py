"""NEW Assignment 001 witnesses from accepted ADR 0036 S1, T3 and V1–V2.

The separate V9 delivery receipt is recorded in the development ledger.
These are profile selection cases, independent of runtime dispatch.
"""
import inspect

import pytest

from nyx import report_importer, reports


def test_v1_identifiers_and_selector_signatures():
    from nyx import contract_versions as versions

    assert (versions.STRICT_PROJECTOR, versions.STRICT_ENVELOPE, versions.STRICT_LINEAGE,
            versions.JOINT_SCHEMA, versions.INDEX_FORMAT, versions.PAGE_FORMAT,
            versions.CURSOR_FORMAT) == (
        '4', '1', 'nyx-belief-lineage/4', 6, 'nyx-o3-index/1', 'nyx-o3-page/1', 'nyx-o3-cursor/1')
    for select in (versions.new_envelope_profile, versions.require_discovery_projector):
        parameter = inspect.signature(select).parameters['projector_version']
        assert parameter.default is inspect.Parameter.empty
        assert parameter.kind is inspect.Parameter.KEYWORD_ONLY
        with pytest.raises(TypeError, match='projector_version'):
            select()


@pytest.mark.parametrize('version, profile', [('0', '0'), ('1', '0'), ('2', '0'),
                                              ('3', '0'), ('4', '1')])
def test_v2_new_profile_and_discovery_are_independent(version, profile):
    from nyx import contract_versions as versions

    assert versions.new_envelope_profile(projector_version=version) == profile
    if version in ('0', '1'):
        with pytest.raises(ValueError):
            versions.require_discovery_projector(projector_version=version)
    else:
        versions.require_discovery_projector(projector_version=version)


@pytest.mark.parametrize('bad', [None, True, 4, b'4', [], {}, '', '04', '4 ', '5'])
def test_t3_selector_refuses_before_work(bad, monkeypatch):
    from nyx import contract_versions as versions

    monkeypatch.setenv('NYX_PROJECTOR_VERSION', '4')
    for select in (versions.new_envelope_profile, versions.require_discovery_projector):
        with pytest.raises(ValueError):
            select(projector_version=bad)


@pytest.mark.parametrize('version', ['0', '3', '4', 'unknown'])
def test_v2_specialized_report_routes_refuse_before_access(version):
    with pytest.raises(ValueError, match='projector_version'):
        report_importer.prepare_import(object(), object(), object(), object(), object(),
                                       projector_version=version)
    with pytest.raises(ValueError, match='projector_version'):
        reports.read_report_details(object(), ['named'], projector_version=version)
