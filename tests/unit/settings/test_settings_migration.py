"""The organizations of an older file go to PRODUCT, and are not lost."""
from wildintel_publisher.modules.settings.domain.rules import migrate_legacy_layout

ORGS = [{"name": "Org"}]


def test_the_organizations_of_camtrapdp_go_to_product():
    data = migrate_legacy_layout({"CAMTRAPDP": {"organizations": ORGS}})
    assert data["PRODUCT"]["organizations"] == ORGS and "organizations" not in data["CAMTRAPDP"]


def test_a_product_section_with_no_organizations_does_not_hold_them_back():
    data = migrate_legacy_layout({"CAMTRAPDP": {"organizations": ORGS}, "PRODUCT": {"authors": [{"name": "A"}]}})
    assert data["PRODUCT"] == {"authors": [{"name": "A"}], "organizations": ORGS}
    data = migrate_legacy_layout({"CAMTRAPDP": {"organizations": ORGS}, "PRODUCT": {"organizations": []}})
    assert data["PRODUCT"]["organizations"] == ORGS


def test_the_organizations_of_product_win_when_it_has_any():
    own = [{"name": "Own"}]
    data = migrate_legacy_layout({"CAMTRAPDP": {"organizations": ORGS}, "PRODUCT": {"organizations": own}})
    assert data["PRODUCT"]["organizations"] == own and "organizations" not in data["CAMTRAPDP"]


def test_what_it_reads_is_not_changed():
    original = {"CAMTRAPDP": {"organizations": ORGS}, "PRODUCT": {"authors": []}}
    migrate_legacy_layout(original)
    assert original == {"CAMTRAPDP": {"organizations": ORGS}, "PRODUCT": {"authors": []}}
