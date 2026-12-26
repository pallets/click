import click
import click._termui_impl


def test_echo_via_pager_tty_pager_missing(runner, monkeypatch):
    """``echo_via_pager`` through the tty fallback keeps ``CliRunner`` working.

    Regression via the pager fallback: a tty with ``PAGER`` pointing at a missing binary
    used to close the runner's stdout, breaking ``CliRunner.invoke``.
    """
    monkeypatch.setattr(click._termui_impl, "isatty", lambda _: True)
    monkeypatch.setitem(
        click._termui_impl.os.environ,
        "PAGER",
        "click-tests-nonexistent-pager-9b3f2",
    )

    @click.command()
    def cli():
        click.echo_via_pager("Hello, Click!")

    result = runner.invoke(cli)
    assert not result.exception
    assert result.output == "Hello, Click!\n"
