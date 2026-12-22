"""The source dump: every text file of the package, in one file or in parts of a size."""
from pathlib import Path

from typer.testing import CliRunner

from wildintel_publisher.entrypoints.cli import source_dump
from wildintel_publisher.wpcli import app

runner = CliRunner()


def _package(tmp_path: Path) -> Path:
    root = tmp_path / "pkg"
    (root / "sub" / "__pycache__").mkdir(parents=True)
    (root / "a.py").write_text("print('a')\n", encoding="utf-8")
    (root / "sub" / "b.py").write_text("x = 'ñ'\n", encoding="utf-8")
    (root / "sub" / "README.md").write_text("# Sub\n", encoding="utf-8")
    (root / "sub" / "__pycache__" / "b.cpython-312.pyc").write_bytes(b"\x00\x01")
    (root / "image.bin").write_bytes(b"\xff\xfe\x00\x80")
    return root


def test_it_has_every_text_file_with_its_name_and_no_compiled_or_binary_ones(tmp_path):
    (text,) = source_dump.build_parts(_package(tmp_path))
    assert [line for line in text.splitlines() if line.startswith("FILE:")] == [
        "FILE: pkg/a.py", "FILE: pkg/sub/README.md", "FILE: pkg/sub/b.py",
    ]
    assert "print('a')" in text and "x = 'ñ'" in text
    assert "pyc" not in text and "image.bin" not in text


def test_no_part_goes_over_the_limit_and_nothing_is_lost(tmp_path):
    root = tmp_path / "pkg"
    root.mkdir()
    for n in range(12):
        (root / f"m{n:02d}.py").write_text(f"# {n}\n" + "x = 1\n" * 40, encoding="utf-8")
    one = "".join(source_dump.build_parts(root))
    parts = source_dump.build_parts(root, 1000)
    assert len(parts) > 1
    assert all(len(p.encode("utf-8")) <= 1000 for p in parts)
    assert "".join(parts) == one
    # a file goes whole into a part when it fits: none of them is cut
    assert all(f"# {n}\n" in "".join(parts) for n in range(12))
    assert sum(p.count("FILE:") for p in parts) == 12


def test_a_file_over_the_limit_is_cut_at_line_ends(tmp_path):
    root = tmp_path / "pkg"
    root.mkdir()
    lines = [f"line_{n} = {n}\n" for n in range(200)]
    (root / "big.py").write_text("".join(lines), encoding="utf-8")
    parts = source_dump.build_parts(root, 700)
    assert len(parts) > 1 and all(len(p.encode("utf-8")) <= 700 for p in parts)
    body = "".join(line for p in parts for line in p.splitlines(keepends=True) if line.startswith("line_"))
    assert body == "".join(lines)
    assert "FILE: pkg/big.py (part 2)" in "".join(parts)


def test_a_single_line_longer_than_the_limit_is_cut_too(tmp_path):
    root = tmp_path / "pkg"
    root.mkdir()
    (root / "wide.py").write_text("x = '" + "ñ" * 2000 + "'\n", encoding="utf-8")
    parts = source_dump.build_parts(root, 600)
    assert len(parts) > 1 and all(len(p.encode("utf-8")) <= 600 for p in parts)
    assert "".join(parts).count("ñ") == 2000


def test_the_parts_are_named_in_order(tmp_path):
    out = tmp_path / "out" / "source.txt"
    assert source_dump.part_names(out, 1) == [out]
    assert [p.name for p in source_dump.part_names(out, 3)] == ["source-001.txt", "source-002.txt", "source-003.txt"]


def test_the_command_writes_one_file_or_several(tmp_path):
    one = tmp_path / "all" / "source.txt"
    result = runner.invoke(app, ["dump-source", "-o", str(one)])
    assert result.exit_code == 0, result.output
    assert "FILE: wildintel_publisher/wpcli.py" in one.read_text(encoding="utf-8")

    # The size of a part is a little over that of the biggest file, which is never cut: so the parts add up to the same text however big
    # the files of the package grow.
    biggest = max(p.stat().st_size for p in Path(source_dump.__file__).parents[2].rglob("*") if p.is_file() and p.suffix in {".py", ".j2", ".md"})
    max_kb = biggest // 1024 + 2
    parts = tmp_path / "parts" / "src.txt"
    result = runner.invoke(app, ["dump-source", "-o", str(parts), "--split", "--max-kb", str(max_kb)])
    assert result.exit_code == 0, result.output
    written = sorted(parts.parent.glob("src-*.txt"))
    assert len(written) > 1 and not parts.exists()
    assert all(p.stat().st_size <= max_kb * 1024 for p in written)
    assert "".join(p.read_text(encoding="utf-8") for p in written) == one.read_text(encoding="utf-8")
