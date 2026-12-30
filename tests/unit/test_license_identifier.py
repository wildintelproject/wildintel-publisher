"""The license of an AI Dataset or of software must be an SPDX identifier, as that of an AI Model."""
import pytest

from wildintel_publisher.entrypoints import wiring  # noqa: F401 — registers the adapters
from wildintel_publisher.modules.products.infrastructure import product
from wildintel_publisher.shared.errors import InvalidProduct


@pytest.mark.parametrize("product_type", [product.YOLO, product.SOFTWARE])
def test_a_license_with_spaces_is_refused(product_type, tmp_path):
    data = {"product_type": product_type, "license": {"id": "Apache 2.0", "name": "Apache 2.0", "url": ""}}

    with pytest.raises(InvalidProduct, match="not an SPDX identifier"):
        product.write_metadata_json(tmp_path, data)


@pytest.mark.parametrize("product_type", [product.YOLO, product.SOFTWARE])
def test_an_identifier_with_any_name_is_taken(product_type, tmp_path):
    license_ = {"id": "CC-BY-NC-4.0", "name": "Creative Commons Attribution NonCommercial 4.0", "url": "https://x"}

    product.write_metadata_json(tmp_path, {"product_type": product_type, "license": license_})


def test_a_camtrap_dp_keeps_the_license_of_its_datapackage(tmp_path):
    product.write_metadata_json(tmp_path, {"product_type": product.CAMTRAPDP, "license": {"id": "CC BY 4.0"}})


def test_a_name_that_stands_for_the_id_is_checked_too(tmp_path):
    with pytest.raises(InvalidProduct, match="not an SPDX identifier"):
        product.write_metadata_json(tmp_path, {"product_type": product.YOLO, "license": {"name": "Apache 2.0"}})
    product.write_metadata_json(tmp_path, {"product_type": product.YOLO, "license": {"name": "CC-BY-4.0"}})
