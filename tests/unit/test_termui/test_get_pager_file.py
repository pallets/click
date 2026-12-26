import contextlib
import gc
import io
import shutil
import sys

import pytest

import click
import click._termui_impl
from click._compat import WIN


def _get_real_pager_command() -> str:
    """Return a real pager binary path used to exercise the pipe pager branch.

    ..warning::
        Unix-only for now: ``more.com`` on Windows is interactive and goes
        through ``_tempfilepager`` rather than ``_pipepager``.
    """
    pager_path = shutil.which("cat")
    assert pager_path is not None, "cat not available"
    return pager_path


def _run_get_pager_file_with_real_pager(monkeypatch, capfd, writer, color=False):
    """Run through the pipe pager backend selected by ``PAGER``."""
    monkeypatch.setattr(click._termui_impl, "isatty", lambda _: True)
    monkeypatch.setitem(
        click._termui_impl.os.environ, "PAGER", _get_real_pager_command()
    )

    with click.get_pager_file(color=color) as pager:
        writer(pager)

    # The real pager writes to the process stdout; stderr should stay quiet.
    out, err = capfd.readouterr()
    assert err == ""
    return out


def _write_pager_from_multiple_sites(pager):
    pager.write("prefix\n")
    click.echo("middle", file=pager)
    pager.write("suffix\n")


@pytest.mark.skipif(
    WIN,
    reason="Exercises the pipe pager path; Windows uses _tempfilepager.",
)
@pytest.mark.parametrize(
    ("writer", "color", "expected"),
    [
        pytest.param(
            _write_pager_from_multiple_sites,
            False,
            "prefix\nmiddle\nsuffix\n",
            id="multiple write sites",
        ),
        pytest.param(
            lambda pager: pager.write("hello\n"), False, "hello\n", id="plain text"
        ),
        pytest.param(
            lambda pager: pager.write(click.style("hello", fg="red") + "\n"),
            False,
            "hello\n",
            id="strip ansi",
        ),
        pytest.param(
            lambda pager: pager.write(click.style("hello", fg="red") + "\n"),
            True,
            click.style("hello", fg="red") + "\n",
            id="preserve ansi",
        ),
        pytest.param(lambda pager: pager.write(""), False, "", id="empty string"),
    ],
)
def test_get_pager_file_with_real_pager_binary_stream(
    monkeypatch, capfd, writer, color, expected
):
    """A real pager should exercise the BinaryIO branch."""
    output = _run_get_pager_file_with_real_pager(
        monkeypatch, capfd, writer, color=color
    )

    assert output == expected


def test_get_pager_file_pager_missing_binary_falls_back(monkeypatch, tmp_path):
    """``PAGER`` pointing to a nonexistent binary falls back to the text stdout."""
    pager_out = tmp_path / "pager_out.txt"

    monkeypatch.setitem(
        click._termui_impl.os.environ,
        "PAGER",
        "click-tests-nonexistent-pager-9b3f2",
    )
    monkeypatch.setattr(click._termui_impl, "isatty", lambda _: True)

    with pager_out.open("w", encoding="utf-8") as text_stream:
        monkeypatch.setattr(
            click._termui_impl, "_default_text_stdout", lambda: text_stream
        )

        with click.get_pager_file() as pager:
            pager.write("hello\n")

    assert pager_out.read_text(encoding="utf-8") == "hello\n"


def test_get_pager_file_pager_unset_falls_back_when_no_default(monkeypatch, tmp_path):
    """``PAGER`` unset still works when the platform default isn't installed."""
    pager_out = tmp_path / "pager_out.txt"

    monkeypatch.delitem(click._termui_impl.os.environ, "PAGER", raising=False)
    monkeypatch.delitem(click._termui_impl.os.environ, "TERM", raising=False)
    monkeypatch.setattr(click._termui_impl, "isatty", lambda _: True)
    monkeypatch.setattr(shutil, "which", lambda _name: None)

    with pager_out.open("w", encoding="utf-8") as text_stream:
        monkeypatch.setattr(
            click._termui_impl, "_default_text_stdout", lambda: text_stream
        )

        with click.get_pager_file() as pager:
            pager.write("hello\n")

    assert pager_out.read_text(encoding="utf-8") == "hello\n"


def test_get_pager_file_missing_pager_keeps_borrowed_stream_open(monkeypatch):
    """A missing ``PAGER`` must not close the borrowed stdout.

    The ``8.4.0`` regression was only fixed for the no-tty ``_nullpager`` path;
    the ``_pipepager``/``_tempfilepager`` fallbacks (reached in a tty when
    ``PAGER`` resolves to nothing) used to close the borrowed stream too.
    """
    buffer = io.BytesIO()
    stream = io.TextIOWrapper(buffer, encoding="utf-8")

    monkeypatch.setitem(
        click._termui_impl.os.environ,
        "PAGER",
        "click-tests-nonexistent-pager-9b3f2",
    )
    monkeypatch.setattr(click._termui_impl, "isatty", lambda _: True)
    monkeypatch.setattr(click._termui_impl, "_default_text_stdout", lambda: stream)

    with click.get_pager_file() as pager:
        pager.write("hello\n")

    # Drop the wrapper reference and force finalization: the old bug closed the
    # borrowed buffer when the TextIOWrapper built by get_pager_file was
    # garbage-collected.
    del pager
    gc.collect()

    assert not buffer.closed
    assert not stream.closed
    assert buffer.getvalue().replace(b"\r\n", b"\n") == b"hello\n"


@pytest.mark.parametrize(
    ("color", "expected"),
    [
        pytest.param(False, "hello\n", id="strip ansi"),
        pytest.param(True, click.style("hello", fg="red") + "\n", id="preserve ansi"),
    ],
)
def test_get_pager_file_nullpager_wraps_textio_stream(
    monkeypatch, tmp_path, color, expected
):
    """When paging falls back to a real text stream, ANSI styling is stripped or
    preserved according to ``color``."""
    pager_out = tmp_path / "pager_out.txt"

    with pager_out.open("w", encoding="utf-8") as text_stream:
        monkeypatch.setattr(
            click._termui_impl, "_default_text_stdout", lambda: text_stream
        )
        monkeypatch.setattr(
            click._termui_impl, "isatty", lambda stream: stream is not sys.stdin
        )

        with click.get_pager_file(color=color) as pager:
            pager.write(click.style("hello", fg="red") + "\n")

    assert pager_out.read_text(encoding="utf-8") == expected


def test_get_pager_file_nullpager_keeps_stringio_stream(monkeypatch):
    """The no-stdout fallback keeps the text stream open and strips ANSI."""

    stream = io.StringIO()
    monkeypatch.setattr(sys, "stdout", None)
    monkeypatch.setattr(click._termui_impl, "StringIO", lambda: stream)
    monkeypatch.setattr(click._termui_impl, "isatty", lambda _: False)

    with click.get_pager_file(color=False) as pager:
        pager.write(click.style("hello", fg="red"))

    # The wrapper must not close a stream it does not own.
    assert not stream.closed
    # With colors disabled, ANSI styling is stripped.
    assert stream.getvalue() == "hello"


def test_get_pager_file_flushes_stream_on_exception(monkeypatch):
    """Exceptions should still flush the yielded stream in ``finally``."""

    class FlushableTextStream(io.StringIO):
        def __init__(self):
            super().__init__()
            self.flush_calls = 0

        def flush(self):
            self.flush_calls += 1

    stream = FlushableTextStream()

    @contextlib.contextmanager
    def pager_contextmanager(color=None):
        yield stream, False

    monkeypatch.setattr(
        click._termui_impl, "_pager_contextmanager", pager_contextmanager
    )

    with pytest.raises(RuntimeError, match="boom"):
        with click.get_pager_file() as pager:
            pager.write("partial")
            raise RuntimeError("boom")

    assert stream.flush_calls == 1
    assert stream.getvalue() == "partial"


def test_get_pager_file_close_does_not_close_borrowed_stream(monkeypatch):
    """Closing the yielded pager must not close a stream the caller owns.

    ``_PagerWriter.close()`` flushes but deliberately stops there: each pager
    strategy owns its stream's lifecycle. This is the caller-driven half of
    ``test_get_pager_file_missing_pager_keeps_borrowed_stream_open``, which
    covers the same fallback but never calls ``close`` itself.

    Wrapping the borrowed stream in :class:`~click.utils._KeepOpenFile` does not
    satisfy this: that proxy only covers a ``with`` block and passes an explicit
    ``close`` straight through. Only the writer's own ``close`` stops it.
    """
    stream = io.StringIO()
    monkeypatch.setattr(click._termui_impl, "_default_text_stdout", lambda: stream)
    monkeypatch.setattr(click._termui_impl, "isatty", lambda _: True)
    # A tty plus a ``PAGER`` that doesn't resolve sends us through the
    # ``_pipepager`` (or ``_tempfilepager``) missing-binary fallback branch.
    monkeypatch.setitem(
        click._termui_impl.os.environ,
        "PAGER",
        "click-tests-nonexistent-pager-9b3f2",
    )

    with click.get_pager_file() as pager:
        pager.write("hello\n")
        pager.close()
        assert not stream.closed

    assert not stream.closed
    assert stream.getvalue() == "hello\n"
