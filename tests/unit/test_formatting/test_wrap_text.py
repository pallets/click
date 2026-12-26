import threading

import pytest

import click
from click._compat import strip_ansi


@pytest.mark.parametrize(
    ("body", "width", "initial_indent"),
    [
        # Styled ``initial_indent`` must be measured by visible width, so the
        # ``Usage:`` prefix shouldn't push ``CITY`` to the second line.
        # Regression for the asymmetry between ``HelpFormatter.write_usage``
        # (which sized the prefix with ``term_len``) and ``wrap_text``
        # (which previously used raw ``len``).
        pytest.param(
            "[OPTIONS] CITY",
            30,
            "\x1b[38;2;38;139;210m\x1b[1mUsage:\x1b[0m ",
            id="styled-initial-indent-does-not-break-body",
        ),
        # Styled chunks in the body itself wrap on visible width.
        pytest.param(
            "\x1b[31malpha\x1b[0m \x1b[31mbeta\x1b[0m"
            " \x1b[31mgamma\x1b[0m \x1b[31mdelta\x1b[0m",
            15,
            "",
            id="styled-body-wraps-on-visible-width",
        ),
        # Colon-delimited true-color (ISO 8613-6) escapes are excluded from the
        # width budget too.
        pytest.param(
            "\x1b[38:2:255:0:0malpha\x1b[0m \x1b[38:2:0:255:0mbeta\x1b[0m"
            " \x1b[38:2:0:0:255mgamma\x1b[0m \x1b[38:2:9:9:9mdelta\x1b[0m",
            15,
            "",
            id="colon-truecolor-body-wraps-on-visible-width",
        ),
        # A mouse-reporting sequence embedded mid-line is zero-width too.
        pytest.param(
            "\x1b[<0;1;1malpha beta gamma delta\x1b[<0;1;1m",
            15,
            "",
            id="mouse-sequence-is-zero-width",
        ),
    ],
)
def test_wrap_text_visible_width(body, width, initial_indent):
    """``wrap_text`` of styled input produces the same line layout as
    ``wrap_text`` of the ANSI-stripped input.

    ANSI escape bytes must not count toward the width budget, whether they
    appear in the body or in ``initial_indent``. Wrapping moves or drops
    whitespace only: every escape sequence survives, in order.
    """
    styled = click.formatting.wrap_text(
        body, width=width, initial_indent=initial_indent
    )
    plain = click.formatting.wrap_text(
        strip_ansi(body), width=width, initial_indent=strip_ansi(initial_indent)
    )

    styled_visible = [strip_ansi(line) for line in styled.splitlines()]
    assert styled_visible == plain.splitlines()
    assert "".join(styled.split()) == "".join((initial_indent + body).split())


@pytest.mark.parametrize(
    ("text", "width", "expected"),
    [
        # A line breaks between words, never after a hyphen inside one.
        pytest.param(
            "Add --avoid-motorways to stay on country roads.",
            20,
            ["Add", "--avoid-motorways to", "stay on country", "roads."],
            id="hyphenated-word",
        ),
        # A word wider than the line is not cut: it goes on a line of its own.
        pytest.param(
            "Visit Llanfairpwllgwyngyll in Wales.",
            10,
            ["Visit", "Llanfairpwllgwyngyll", "in Wales."],
            id="long-word",
        ),
        # A styled word wider than the line stays whole with its escape
        # sequences.
        pytest.param(
            "Visit \x1b[31mLlanfairpwllgwyngyll\x1b[0m in Wales.",
            10,
            ["Visit", "\x1b[31mLlanfairpwllgwyngyll\x1b[0m", "in Wales."],
            id="styled-long-word",
        ),
    ],
)
def test_wrap_text_keeps_words_whole(text, width, expected):
    """``wrap_text`` breaks lines between words only."""
    assert click.formatting.wrap_text(text, width).splitlines() == expected


def test_wrap_text_rejects_width_below_one():
    """``wrap_text`` raises an error for a width that leaves no room for text."""
    with pytest.raises(ValueError, match="invalid width 0"):
        click.formatting.wrap_text("Rain in Paris.", 0)


@pytest.mark.parametrize(
    ("wrap", "expected"),
    [
        pytest.param(
            lambda: click.formatting.wrap_text(
                " rain", 5, initial_indent=" " * 8, subsequent_indent=" " * 8
            ),
            "        rain",
            id="wrap_text",
        ),
    ],
)
def test_wrap_under_indent_wider_than_width_returns(wrap, expected):
    """Text that starts with a space wraps under an indent wider than the width."""
    result = []
    # The standard library's TextWrapper loops forever on this input with
    # ``break_long_words=True``, on Python 3.10 to 3.16. Run the call in a thread,
    # so a regression fails the test instead of an infinite loop.
    thread = threading.Thread(target=lambda: result.append(wrap()), daemon=True)
    thread.start()
    thread.join(timeout=5)
    assert not thread.is_alive(), "wrapping did not return"
    assert result == [expected]
