import pytest

import click
from click._compat import strip_ansi


def test_help_formatter_write_text():
    text = "Lorem ipsum dolor sit amet, consectetur adipiscing elit"
    formatter = click.HelpFormatter(width=len("  Lorem ipsum dolor sit amet,"))
    formatter.current_indent = 2
    formatter.write_text(text)
    actual = formatter.getvalue()
    expected = "  Lorem ipsum dolor sit amet,\n  consectetur adipiscing elit\n"
    assert actual == expected


def test_write_usage_styled_prefix_keeps_arguments_on_one_line():
    """End-to-end: a downstream-styled ``Usage:`` prefix should not split
    the arguments across two lines.
    """
    styled_prefix = "\x1b[38;2;38;139;210m\x1b[1mUsage:\x1b[0m "

    formatter = click.HelpFormatter(width=40)
    formatter.write_usage("cli", "[OPTIONS] CITY", prefix=styled_prefix)
    rendered = formatter.getvalue()

    visible = strip_ansi(rendered)
    assert visible == "Usage: cli [OPTIONS] CITY\n"


@pytest.mark.parametrize(
    ("formatter_kwargs", "current_indent", "prog", "args", "prefix", "expected"),
    [
        # The default prefix used to emit only a blank line because
        # ``wrap_text("", initial_indent=usage_prefix)`` returned ``""`` and discarded
        # the prefix.
        pytest.param(
            {},
            0,
            "Program",
            "",
            None,
            "Usage: Program\n",
            id="empty-args-default-prefix",
        ),
        # A caller-supplied prefix is preserved verbatim.
        pytest.param(
            {},
            0,
            "Program",
            "",
            "Run: ",
            "Run: Program\n",
            id="empty-args-custom-prefix",
        ),
        # ``current_indent`` is preserved even with no args to render.
        pytest.param(
            {},
            4,
            "Program",
            "",
            None,
            "Usage: Program\n",
            id="empty-args-indented",
        ),
        # Prog too long to share a line with args: the wrap branch must not
        # emit a second line.
        pytest.param(
            {"width": 20},
            0,
            "VeryLongProgramName",
            "",
            None,
            "Usage: VeryLongProgramName\n",
            id="empty-args-long-prog",
        ),
        # With non-empty args, the separator space between prog and args is preserved.
        pytest.param(
            {},
            0,
            "Program",
            "[OPTIONS]",
            None,
            "Usage: Program [OPTIONS]\n",
            id="with-args-default-prefix",
        ),
    ],
)
def test_help_formatter_write_usage(
    formatter_kwargs, current_indent, prog, args, prefix, expected
):
    """``HelpFormatter.write_usage`` renders a single usage line whose
    trailing separator tracks whether ``args`` is non-empty.
    """
    f = click.HelpFormatter(**formatter_kwargs)
    f.current_indent = current_indent
    if prefix is None:
        f.write_usage(prog, args)
    else:
        f.write_usage(prog, args, prefix=prefix)
    assert f.getvalue() == expected


def test_help_formatter_write_usage_without_args_styled_prefix():
    """A downstream-styled prefix is preserved when ``args`` is empty:
    the ANSI escape sequences survive, only the trailing separator is
    removed.
    """
    styled_prefix = "\x1b[38;2;38;139;210m\x1b[1mUsage:\x1b[0m "
    f = click.HelpFormatter()
    f.write_usage("cli", prefix=styled_prefix)
    rendered = f.getvalue()
    assert strip_ansi(rendered) == "Usage: cli\n"
    assert "\x1b[" in rendered


@pytest.mark.parametrize(
    ("width", "args", "expected"),
    [
        # A line breaks between option names, never after a hyphen inside one.
        pytest.param(
            65,
            "--max-daily-temperature --min-nightly-temperature --wind-speed-unit"
            " --rain-gauge-location --cloud-cover-percentage --sea-level-pressure"
            " --snow-depth-threshold --dew-point-offset",
            [
                "Usage: forecast --max-daily-temperature --min-nightly-temperature",
                "                --wind-speed-unit --rain-gauge-location",
                "                --cloud-cover-percentage --sea-level-pressure",
                "                --snow-depth-threshold --dew-point-offset",
            ],
            id="hyphenated-options",
        ),
        # An argument wider than the line is written whole on its own line,
        # instead of being cut at a hyphen or between two letters.
        pytest.param(
            40,
            "[OPTIONS] --minimum-nightly-temperature CITY",
            [
                "Usage: forecast [OPTIONS]",
                "                --minimum-nightly-temperature",
                "                CITY",
            ],
            id="argument-wider-than-line",
        ),
        # When the arguments go below the program name, each one stays whole
        # too.
        pytest.param(
            16,
            "[OPTIONS] --minimum-nightly-temperature CITY",
            [
                "Usage: forecast",
                "           [OPTIONS]",
                "           --minimum-nightly-temperature",
                "           CITY",
            ],
            id="arguments-below-program-name",
        ),
    ],
)
def test_help_formatter_write_usage_keeps_arguments_whole(width, args, expected):
    """``HelpFormatter.write_usage`` breaks lines between arguments only."""
    f = click.HelpFormatter(width=width)
    f.write_usage("forecast", args)
    # Only line breaks are checked: the program name line can end with a space.
    assert [line.rstrip() for line in f.getvalue().splitlines()] == expected


@pytest.mark.parametrize(
    "write",
    [
        pytest.param(lambda f, text: f.write_usage("forecast", text), id="write_usage"),
        pytest.param(lambda f, text: f.write_text(text), id="write_text"),
        pytest.param(lambda f, text: f.write_dl([("--city", text)]), id="write_dl"),
    ],
)
def test_help_formatter_keeps_words_whole(write):
    """Each ``HelpFormatter`` method that wraps text breaks lines between
    words only.
    """
    words = "Add --avoid-motorways to visit Llanfairpwllgwyngyll by bus.".split()
    f = click.HelpFormatter(width=15)
    write(f, " ".join(words))
    # The usage line and the definition list put a term before the words.
    assert f.getvalue().split()[-len(words) :] == words
