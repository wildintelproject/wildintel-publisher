"""Hidden files of a model, such as ``.env``, are never published."""
import zipfile

from wildintel_publisher.modules.products.infrastructure.ai_model_adapter import AIModelAdapter
from wildintel_publisher.modules.products.infrastructure.ai_model_folders import DiskModelFolders


def _model(root):
    (root / "weights" / ".cache").mkdir(parents=True)
    (root / "additional_info").mkdir()
    (root / "model.yaml").write_text("title: T\ndescription: D\nlicense: MIT\nauthors: [{name: A}]\n")
    (root / "weights" / "best.pt").write_bytes(b"weights")
    for hidden in ("weights/.env", "weights/.cache/key", "additional_info/.env"):
        (root / hidden).write_text("private")
    return root


def test_hidden_files_are_not_published(tmp_path):
    model = _model(tmp_path / "model")
    adapter = AIModelAdapter()
    (tmp_path / "out").mkdir()

    adapter.prepare(model, tmp_path / "out", mirror=True, image_timeout=1)
    adapter.bundle_local_zip(model, tmp_path, tmp_path / "model.zip", embed_images=True)

    copied = sorted(p.relative_to(tmp_path / "out").as_posix() for p in (tmp_path / "out").rglob("*") if p.is_file())
    assert copied == ["model.yaml", "weights/best.pt"]
    with zipfile.ZipFile(tmp_path / "model.zip") as zf:
        assert sorted(zf.namelist()) == ["model.yaml", "weights/best.pt"]


def test_the_working_copy_leaves_hidden_files_out(tmp_path):
    working = DiskModelFolders().create_working_copy(_model(tmp_path / "model"), tmp_path / "working")

    assert not [p for p in working.rglob("*") if p.name.startswith(".")]
