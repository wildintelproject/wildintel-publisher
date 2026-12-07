"""Exports hold hard links to the user's own images: copying over one must never change the file behind it."""
from wildintel_publisher.modules.products.infrastructure import common, yolo_adapter


def _dataset(root, content):
    folder = root / "images" / "train"
    folder.mkdir(parents=True)
    (folder / "000.jpg").write_text(content)
    return folder / "000.jpg"


def test_exporting_another_dataset_to_the_same_folder_leaves_the_first_one_as_it_was(tmp_path):
    first, second = _dataset(tmp_path / "a", "A"), _dataset(tmp_path / "b", "B")
    yolo_adapter._copy_splits(tmp_path / "a", tmp_path / "out", "images")
    yolo_adapter._copy_splits(tmp_path / "b", tmp_path / "out", "images")

    assert (first.read_text(), second.read_text()) == ("A", "B")
    assert (tmp_path / "out" / "images" / "train" / "000.jpg").read_text() == "B"


def test_exporting_the_same_dataset_again_works(tmp_path):
    original = _dataset(tmp_path / "a", "A")
    yolo_adapter._copy_splits(tmp_path / "a", tmp_path / "out", "images")
    yolo_adapter._copy_splits(tmp_path / "a", tmp_path / "out", "images")

    assert original.read_text() == "A"


def test_a_downloaded_image_is_linked_without_writing_over_what_was_there(tmp_path):
    first, second = _dataset(tmp_path / "a", "A"), _dataset(tmp_path / "b", "B")
    destination = tmp_path / "linked.jpg"
    common._link_or_copy(first, destination)
    common._link_or_copy(second, destination)
    common._link_or_copy(second, destination)

    assert (first.read_text(), destination.read_text()) == ("A", "B")
