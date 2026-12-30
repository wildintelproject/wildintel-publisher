"""The rules on the files of a product, over their content in memory."""
import uuid

from wildintel_publisher.modules.products.domain import checksums, citation, datapackage, tables


def test_only_the_media_marked_public_remain_with_their_observations_and_those_of_events():
    media = [{"mediaID": "1", "filePublic": " TRUE "}, {"mediaID": "2", "filePublic": "false"}, {"mediaID": "3"}]
    observations = [{"mediaID": "1"}, {"mediaID": "2"}, {"mediaID": ""}]

    public = tables.public_media(media)

    assert [m["mediaID"] for m in public] == ["1"]
    assert tables.observations_of(observations, {"1"}) == [{"mediaID": "1"}, {"mediaID": ""}]


def test_coordinates_are_rounded_and_what_is_not_a_number_is_left():
    rows = [{"latitude": "37.12345", "longitude": "-6.98765"}, {"latitude": "", "longitude": ""}]

    assert tables.round_coordinates(rows, 2) == 1
    assert rows == [{"latitude": "37.12", "longitude": "-6.99"}, {"latitude": "", "longitude": ""}]


def test_media_ids_become_uuids_that_depend_on_where_they_come_from_and_stay_that_way():
    kept = str(uuid.uuid4())
    rows, others = [{"mediaID": "7"}, {"mediaID": kept}], [{"mediaID": "7"}]

    replaced = tables.replace_media_ids(rows, "one.org")

    assert rows[0]["mediaID"] == replaced["7"] != tables.replace_media_ids(others, "another.org")["7"]
    assert rows[1]["mediaID"] == kept
    assert tables.replace_media_ids(rows, "one.org") == {}
    references = [{"mediaID": "7"}, {"mediaID": "8"}]
    assert tables.apply_media_ids(references, replaced) == 1 and references[0]["mediaID"] == replaced["7"]


def test_media_point_to_their_new_address_and_those_without_one_keep_theirs():
    rows = [{"fileName": "a.jpg", "filePath": "x"}, {"fileName": "b.jpg", "filePath": "y"}]

    changed, kept = tables.point_media_to(
        rows, lambda name: tables.hfh_media_url("org/set", name) if name == "a.jpg" else None,
    )

    assert (changed, kept) == (1, ["b.jpg"])
    assert rows[0]["filePath"].endswith(f"/resolve/main/images/{tables.image_bucket('a.jpg')}/a.jpg")
    assert rows[1]["filePath"] == "y"


def test_the_observation_level_is_said_only_if_it_is_one():
    column = ["observationLevel"]
    assert tables.observation_level(column, [{"observationLevel": "event"}, {"observationLevel": ""}]) == "event"
    assert tables.observation_level(column, [{"observationLevel": "event"}, {"observationLevel": "media"}]) is None
    assert tables.observation_level([], []) is None


def test_a_license_is_added_only_where_there_is_no_real_one():
    data = {"licenses": [{"name": "private", "scope": "data"}, {"name": "MIT", "scope": "media"}]}

    assert datapackage.add_missing_licenses(data, license_id="CC0", license_name="CC Zero", license_url="u") == ["data"]
    assert [(lic["name"], lic["scope"]) for lic in data["licenses"]] == [("MIT", "media"), ("CC0", "data")]
    assert datapackage.add_missing_licenses(data, license_id="CC0", license_name=None, license_url=None) == []


def test_the_mark_of_compression_is_removed_from_what_was_decompressed():
    data = {"resources": [{"path": "media.csv", "compression": "gz"}, {"path": "deployments.csv.gz"}, {"path": "other"}]}

    assert datapackage.clear_compression(data, {"media.csv", "deployments.csv"})
    assert data["resources"] == [{"path": "media.csv"}, {"path": "deployments.csv"}, {"path": "other"}]


def test_updating_fields_keeps_those_not_given():
    assert datapackage.merged({"title": "a", "name": "n"}, {"title": "b", "name": None}) == {"title": "b", "name": "n"}


def test_only_the_digests_of_the_files_given_change_and_none_is_added():
    assert checksums.with_new_digests("old  a\nkept  b\n", {"a": "new", "c": "x"}) == "new  a\nkept  b\n"


def test_the_first_doi_is_the_main_one_and_the_next_are_listed_once_each():
    cff: dict = {}
    for value, description in [("10/a", "Zenodo DOI"), ("10/b", "B2SHARE DOI"), ("10/c", "B2SHARE DOI"), ("10/a", "Zenodo DOI")]:
        citation.with_identifier(cff, value=value, kind="doi", url=None, description=description)

    assert cff["doi"] == "10/a"
    assert [i["value"] for i in cff["identifiers"]] == ["10/c"]


def test_a_doi_not_allowed_as_main_is_listed():
    cff = citation.with_identifier({}, value="10/a", kind="doi", url="u", description="d", allow_as_primary=False)

    assert "doi" not in cff and cff["identifiers"] == [{"type": "doi", "value": "10/a", "description": "d"}]


def test_the_readme_cites_the_new_address_keeping_what_follows_it():
    text = "# T\n\n## Citation\n\n> Doe (2024). https://old.org/x © 2024 Org\n"

    assert citation.with_readme_citation_url(text, "https://doi.org/1") == text.replace("https://old.org/x", "https://doi.org/1")
    assert citation.with_readme_citation_url("no heading", "https://doi.org/1") == "no heading"


def test_there_is_a_preferred_citation_only_with_a_publisher_or_a_copyright():
    base = {"title": "t", "authors": [], "version": "1", "date_released": "2024-05-01"}

    assert citation.preferred_citation(**base, publisher=None, copyright_holders=[]) is None
    assert citation.preferred_citation(**base, publisher=None, copyright_holders=["Org"])["copyright"] == "© 2024 Org"


def test_the_placeholder_of_a_template_is_not_a_version():
    assert citation.published_version({"version": 2}) == "2"
    assert citation.published_version({"version": "REPLACE_WITH_VERSION"}) is None
    assert citation.published_version(None) is None
