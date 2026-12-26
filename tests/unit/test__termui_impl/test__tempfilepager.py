import os
import shlex
import shutil
import tempfile

import pytest

import click
import click._termui_impl


def _force_tempfile_pager(monkeypatch, pager_cmd="cat"):
    """Route ``get_pager_file`` through the ``_tempfilepager`` backend.

    That backend is only reachable on Windows, so the platform flag and the tty
    probes are faked to exercise it from any runner.

    ``PAGER`` is set to the bare command name, not to the path :func:`shutil.which`
    resolves it to. ``_pager_contextmanager()`` splits ``PAGER`` with
    :func:`shlex.split` in POSIX mode, where a Windows path loses its backslashes and
    splits on the space in ``C:\\Program Files``, leaving a command that resolves to
    nothing. Click resolves the bare name itself.
    """
    cmd = shlex.split(pager_cmd)[0]
    assert shutil.which(cmd) is not None, f"{cmd} not available"
    monkeypatch.setattr(click._termui_impl, "isatty", lambda _: True)
    monkeypatch.setattr(click._termui_impl, "WIN", True)
    monkeypatch.setitem(click._termui_impl.os.environ, "PAGER", pager_cmd)


def _page_with_get_pager_file():
    with click.get_pager_file() as pager:
        pager.write("hello\n")


def _page_with_echo_via_pager():
    click.echo_via_pager("hello")


@pytest.mark.skipif(shutil.which("cat") is None, reason="cat not available")
@pytest.mark.parametrize(
    "page",
    [
        pytest.param(_page_with_get_pager_file, id="get_pager_file"),
        pytest.param(_page_with_echo_via_pager, id="echo_via_pager"),
    ],
)
def test_tempfile_pager_accepts_text(monkeypatch, capfd, page):
    """The temp file backend must yield a text stream.

    Regression: a binary-mode temp file handed straight to ``get_pager_file``
    left the caller writing ``str`` to a binary handle, which raises
    ``TypeError: a bytes-like object is required``.
    """
    _force_tempfile_pager(monkeypatch)

    page()

    out, err = capfd.readouterr()
    assert err == ""
    assert out.replace("\r\n", "\n") == "hello\n"


@pytest.mark.skipif(shutil.which("cat") is None, reason="cat not available")
@pytest.mark.parametrize(
    ("color", "context_settings", "expected"),
    [
        pytest.param(False, None, "hello\n", id="strip ansi"),
        pytest.param(
            True, None, click.style("hello", fg="red") + "\n", id="preserve ansi"
        ),
        # Without a ``color`` argument, the pager follows the context.
        pytest.param(
            None,
            {"color": True},
            click.style("hello", fg="red") + "\n",
            id="context preserves ansi",
        ),
    ],
)
def test_tempfile_pager_handles_ansi(
    monkeypatch, capfd, runner, color, context_settings, expected
):
    """The temp file backend honors ``color`` like the pipe backend does.

    Regression: a binary temp file got no ANSI-stripping wrapper, so ``color``
    was silently ignored on this path.
    """
    _force_tempfile_pager(monkeypatch)

    @click.command()
    def cli():
        click.echo_via_pager(click.style("hello", fg="red"), color=color)

    result = runner.invoke(cli, context_settings=context_settings)
    assert not result.exception

    out, err = capfd.readouterr()
    assert err == ""
    assert out.replace("\r\n", "\n") == expected


@pytest.mark.skipif(shutil.which("head") is None, reason="head not available")
def test_tempfile_pager_passes_pager_params(monkeypatch, capfd):
    """The temp file backend forwards ``PAGER`` parameters to the command.

    ``head -n 1`` renders one line out of two when the ``-n 1`` reaches the
    command.
    """
    _force_tempfile_pager(monkeypatch, pager_cmd="head -n 1")

    click.echo_via_pager("line one\nline two\n")

    out, err = capfd.readouterr()
    assert err == ""
    assert out.replace("\r\n", "\n") == "line one\n"


@pytest.mark.skipif(shutil.which("cat") is None, reason="cat not available")
def test_tempfile_pager_closes_file_before_unlink(monkeypatch):
    """An error while paging must not leave the temp file open at unlink time.

    The ``f.close()`` on the success path sits after the ``yield``, so an exception
    raised while the pager is open used to skip it and reach
    ``finally: os.unlink(f.name)`` with the handle still open. Windows refuses to unlink
    an open file, so ``PermissionError: [WinError 32]`` replaced the original error and
    hid it.
    """
    _force_tempfile_pager(monkeypatch)

    temp_files = []
    real_named_temporary_file = tempfile.NamedTemporaryFile

    def record(*args, **kwargs):
        f = real_named_temporary_file(*args, **kwargs)
        temp_files.append(f)
        return f

    monkeypatch.setattr(tempfile, "NamedTemporaryFile", record)

    closed_at_unlink = []
    real_unlink = os.unlink

    def spy_unlink(path, **kwargs):
        closed_at_unlink.append([f.closed for f in temp_files])
        return real_unlink(path, **kwargs)

    monkeypatch.setattr(os, "unlink", spy_unlink)

    try:
        with pytest.raises(RuntimeError, match="boom"):
            with click.get_pager_file():
                raise RuntimeError("boom")
    finally:
        # Should this invariant regress, the assertion below reports it. Close
        # the handle anyway so the leak does not also resurface as a
        # ResourceWarning charged to an unrelated test.
        for f in temp_files:
            if not f.closed:
                f.close()

    assert temp_files, "the temp file pager backend was not used"
    assert closed_at_unlink == [[True]], (
        "temp file still open when unlink ran; on Windows this raises "
        "PermissionError [WinError 32] and masks the real error"
    )
