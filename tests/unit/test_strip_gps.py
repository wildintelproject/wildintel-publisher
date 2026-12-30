"""The position of an image is removed whatever kind of JPEG it is, and seen wherever it is written."""
import pytest
from PIL import Image

from wildintel_publisher.modules.products.infrastructure.image_gallery_adapter import ImageGalleryAdapter
from wildintel_publisher.modules.products.infrastructure.image_gallery_documentation import has_gps, inspect_image, strip_gps
from wildintel_publisher.modules.products.infrastructure.yolo_adapter import _has_gps
from wildintel_publisher.shared.errors import InvalidProduct

_XMP = (
    b'<x:xmpmeta xmlns:x="adobe:ns:meta/"><rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">'
    b'<rdf:Description xmlns:exif="http://ns.adobe.com/exif/1.0/" exif:GPSLatitude="37,2N"/></rdf:RDF></x:xmpmeta>'
)


def _position():
    exif = Image.Exif()
    exif[0x8825] = {1: "N", 2: (37.0, 1.0, 2.0)}
    exif[0x010F] = "Camera"
    return exif


def test_a_multi_picture_jpeg_loses_its_position(tmp_path):
    path = tmp_path / "a.jpg"
    Image.new("RGB", (64, 48), "red").save(path, "MPO", exif=_position(), save_all=True, append_images=[Image.new("RGB", (64, 48))])
    with Image.open(path) as image:
        assert image.format == "MPO"

    assert strip_gps(path)

    assert not has_gps(path)
    with Image.open(path) as image:
        assert image.size == (64, 48) and image.getexif()[0x010F] == "Camera"


def test_a_position_written_in_xmp_is_seen_and_removed(tmp_path):
    path = tmp_path / "b.jpg"
    Image.new("RGB", (16, 16)).save(path, "JPEG", xmp=_XMP)

    assert has_gps(path) and inspect_image(path)["has_gps"]
    assert strip_gps(path)

    assert not has_gps(path) and b"GPSLatitude" not in path.read_bytes()


def _gallery(folder, privacy, image=None):
    (folder / "images").mkdir(parents=True)
    (folder / "gallery.yaml").write_text(
        f"title: T\ndescription: D\nversion: '1.0'\nlicense: CC-BY-4.0\nauthors: [{{name: A}}]\nprivacy: {privacy}\n",
        encoding="utf-8")
    if image is None:
        Image.new("RGB", (16, 16)).save(folder / "images" / "a.jpg", "JPEG", exif=_position())
    else:
        (folder / "images" / "a.jpg").write_bytes(image)
    return folder


@pytest.mark.parametrize("privacy,image,match", [
    ("{coordinates: omitted}", None, "strip_gps"),
    ("{coordinates: generalized}", None, "strip_gps"),
    ("{strip_gps: true}", b"not an image", "cannot be read"),
])
def test_a_gallery_that_would_give_away_its_positions_is_not_prepared(tmp_path, privacy, image, match):
    with pytest.raises(InvalidProduct, match=match):
        ImageGalleryAdapter().prepare(_gallery(tmp_path / "g", privacy, image), tmp_path / "out", mirror=True, image_timeout=1)


@pytest.mark.parametrize("name", ["images/x.jpg", "gallery.yaml"])
def test_a_link_out_of_the_gallery_is_refused(tmp_path, name):
    from wildintel_publisher.modules.products.infrastructure.image_gallery_folders import DiskGalleryFolders

    gallery = _gallery(tmp_path / "g", "{}")
    outside = tmp_path / "private"
    outside.write_bytes((gallery / name).read_bytes() if (gallery / name).exists() else (gallery / "images" / "a.jpg").read_bytes())
    (gallery / name).unlink(missing_ok=True)
    (gallery / name).symlink_to(outside)

    with pytest.raises(InvalidProduct, match="link"):
        ImageGalleryAdapter().validate(gallery)
    with pytest.raises(InvalidProduct, match="link"):
        DiskGalleryFolders().create_working_copy(gallery, tmp_path / "copy")


@pytest.mark.parametrize("name, key", [("a.jpg", "xmp"), ("a.webp", "xmp"), ("a.tif", "tiffinfo")])
def test_a_position_only_in_xmp_is_found_in_a_dataset(tmp_path, name, key):
    path = tmp_path / name
    packet = b'<x:xmpmeta xmlns:x="adobe:ns:meta/" exif:GPSLatitude="37,12.5N"/>'
    Image.new("RGB", (8, 8), "red").save(path, **{key: {700: packet} if key == "tiffinfo" else packet})

    assert _has_gps(path) is True

    strip_gps(path)

    assert _has_gps(path) is False


@pytest.mark.parametrize("name", ["m.tif", "m.webp", "m.png"])
def test_every_frame_stays_when_the_position_is_removed(tmp_path, name):
    path = tmp_path / name
    first, second = (Image.new("RGB", (8, 8), colour) for colour in ("red", "blue"))
    first.save(path, save_all=True, append_images=[second], exif=_position().tobytes())
    assert has_gps(path)

    assert strip_gps(path)

    with Image.open(path) as image:
        assert image.n_frames == 2
        for number, colour in enumerate([(255, 0, 0), (0, 0, 255)]):
            image.seek(number)
            assert not image.getexif().get_ifd(0x8825)
            pixel = image.convert("RGB").getpixel((4, 4))
            assert all(abs(a - b) < 10 for a, b in zip(pixel, colour))
