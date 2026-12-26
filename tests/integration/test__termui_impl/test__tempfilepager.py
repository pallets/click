import shlex
import shutil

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
