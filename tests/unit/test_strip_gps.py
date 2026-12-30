"""The position of an image is removed whatever kind of JPEG it is, and seen wherever it is written."""
from PIL import Image

from wildintel_publisher.modules.products.infrastructure.image_gallery_documentation import has_gps, inspect_image, strip_gps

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
