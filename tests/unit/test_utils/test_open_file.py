import os

import click


def test_open_file_respects_ignore(tmp_path):
    path = tmp_path / "test.txt"
    path.write_text("Hello world!")

    with click.open_file(str(path), encoding="utf8", errors="ignore") as f:
        assert f.errors == "ignore"


def test_open_file_ignore_invalid_utf8(tmp_path):
    path = tmp_path / "test.txt"
    path.write_bytes(b"\xe2\x28\xa1")

    with click.open_file(str(path), encoding="utf8", errors="ignore") as f:
        f.read()


def test_open_file_ignore_no_encoding(tmp_path):
    path = tmp_path / "test.bin"
    path.write_bytes(os.urandom(16))

    with click.open_file(str(path), errors="ignore") as f:
        f.read()
