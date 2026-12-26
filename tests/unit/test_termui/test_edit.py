import tempfile

import pytest

import click
from click._compat import WIN


@pytest.mark.skipif(WIN, reason="No sed on Windows.")
def test_fast_edit(runner):
    result = click.edit("a\nb", editor="sed -i~ 's/$/Test/'")
    assert result == "aTest\nbTest\n"


@pytest.mark.skipif(WIN, reason="No sed on Windows.")
def test_edit(runner):
    with tempfile.NamedTemporaryFile(mode="w") as named_tempfile:
        named_tempfile.write("a\nb\n")
        named_tempfile.flush()

        result = click.edit(filename=named_tempfile.name, editor="sed -i~ 's/$/Test/'")
        assert result is None

        # We need to reopen the file as it becomes unreadable after the edit.
        with open(named_tempfile.name) as reopened_file:
            # POSIX says that when sed writes a pattern space to output then it
            # is immediately followed by a newline and so the expected result
            # should contain the newline.  However, some sed implementations
            # (e.g. GNU sed) does not terminate the last line in the output
            # with the newline in a case the input data missed newline at the
            # end of last line.  Hence the input data (see above) should be
            # terminated by newline too.
            assert reopened_file.read() == "aTest\nbTest\n"


@pytest.mark.skipif(WIN, reason="No sed on Windows.")
@pytest.mark.parametrize("use_iterable", [False, True], ids=["single", "iterable"])
def test_edit_pathlib(runner, tmp_path, use_iterable):
    """``filename`` accepts ``os.PathLike`` values."""
    file_path = tmp_path / "file.txt"
    file_path.write_text("a\nb\n", encoding="UTF-8")
    filename = [file_path] if use_iterable else file_path

    result = click.edit(filename=filename, editor="sed -i~ 's/$/Test/'")
    assert result is None
    assert file_path.read_text(encoding="UTF-8") == "aTest\nbTest\n"
