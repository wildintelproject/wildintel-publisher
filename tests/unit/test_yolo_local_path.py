"""The author's folder, however its key is written, is not published."""
import pytest

from wildintel_publisher.modules.products.infrastructure.yolo_adapter import _drop_local_path


@pytest.mark.parametrize("key", ["path", '"path"', "'path'"])
def test_the_path_key_is_taken_out(key, tmp_path):
    data_yaml = tmp_path / "data.yaml"
    data_yaml.write_text(f"{key}: /home/me/data\ntrain: images/train\n", encoding="utf-8")

    _drop_local_path(data_yaml)

    assert data_yaml.read_text(encoding="utf-8") == "train: images/train\n"
