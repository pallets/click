import pytest

import click
from click._utils import UNSET


def test_nargs_mismatch_with_tuple_type():
    with pytest.raises(ValueError, match="nargs.*must be 2.*but it was 3"):

        @click.command()
        @click.argument("test", type=(str, int), nargs=3)
        def cli(_):
            pass


def test_argument_normalizes_an_identifier_decl():
    """An argument transforms its declaration; an option keeps an explicit name."""
    assert click.Argument(["Foo_Bar"]).name == "foo_bar"

    with pytest.warns(DeprecationWarning, match="lower case an explicit name"):
        assert click.Option(["--x", "Foo_Bar"]).name == "Foo_Bar"


def test_argument_requires_its_one_declaration():
    """An exposed argument with no declaration is refused, an unexposed one warns."""
    with pytest.raises(TypeError, match="does not have a name"):
        click.Argument([])

    with pytest.warns(DeprecationWarning, match="not a valid Python identifier"):
        assert click.Argument([], expose_value=False).name == ""


def test_argument_name_check_applies_when_not_exposed():
    """An unexposed argument keeps the name, and says a future release refuses it."""
    with pytest.warns(DeprecationWarning, match="not a valid Python identifier"):
        assert click.Argument(["0foo"], expose_value=False).name == "0foo"


@pytest.mark.parametrize(
    ("value", "expect_missing", "processed_value"),
    [
        # Unspecified type of the argument fallback to string, so everything is
        # processed the click.STRING type.
        ("", False, ""),
        ("  ", False, "  "),
        ("foo", False, "foo"),
        ("12", False, "12"),
        (12, False, "12"),
        (12.1, False, "12.1"),
        (list(), False, "[]"),
        (tuple(), False, "()"),
        (set(), False, "set()"),
        (frozenset(), False, "frozenset()"),
        (dict(), False, "{}"),
        # None is a value that is allowed to be processed by a required argument
        # because at this stage, the process_value method happens after the default is
        # applied.
        (None, False, None),
        # An UNSET required argument will raise MissingParameter.
        (UNSET, True, None),
    ],
)
def test_required_argument(value, expect_missing, processed_value):
    """Test how a required argument is processing the provided values."""
    ctx = click.Context(click.Command(""))
    argument = click.Argument(["a"], required=True)

    if expect_missing:
        with pytest.raises(click.MissingParameter) as excinfo:
            argument.process_value(ctx, value)
        assert str(excinfo.value) == "Missing parameter: a"

    else:
        value = argument.process_value(ctx, value)
        assert value == processed_value


@pytest.mark.parametrize(
    ("help_text", "expected"),
    [
        pytest.param(None, ("SRC", ""), id="None"),
        pytest.param("", ("SRC", ""), id="empty"),
        pytest.param("Source path", ("SRC", "Source path"), id="documented"),
    ],
)
def test_argument_get_help_record_never_none(help_text, expected):
    """Every argument gets a row, even an undocumented one."""
    arg = click.Argument(["src"], help=help_text)
    ctx = click.Context(click.Command("cli"))
    assert arg.get_help_record(ctx) == expected


@pytest.mark.parametrize(
    ("kwargs", "expected_spec", "expected_help_spec"),
    [
        ({}, "FILENAME", "FILENAME"),
        ({"required": False}, "FILENAME", "[FILENAME]"),
        ({"nargs": -1}, "FILENAME", "[FILENAME]..."),
        ({"metavar": "<file>"}, "<file>", "<file>"),
    ],
)
def test_spec_and_help_spec(kwargs, expected_spec, expected_help_spec):
    """The spec names the argument, while the help spec decorates it with the
    optionality and repetition markers shown on the help page.
    """
    arg = click.Argument(["filename"], **kwargs)
    ctx = click.Context(click.Command("cli"))
    assert arg.spec == expected_spec
    assert arg.get_help_spec(ctx) == expected_help_spec


@pytest.mark.parametrize("help_text", [None, "path to the file"])
def test_help_spec_matches_help_record(help_text):
    """The help spec is the left column of the argument's help record, whether
    or not the argument documents itself.
    """
    arg = click.Argument(["filename"], help=help_text)
    ctx = click.Context(click.Command("cli"))
    assert arg.get_help_spec(ctx) == "FILENAME"
    assert arg.get_help_record(ctx)[0] == arg.get_help_spec(ctx)


@pytest.mark.parametrize(
    ("deprecated", "expected"),
    [(True, "(DEPRECATED)"), ("USE B INSTEAD", "(DEPRECATED: USE B INSTEAD)")],
)
@pytest.mark.parametrize("help_text", ["", None])
def test_deprecated_empty_help_no_leading_space(help_text, deprecated, expected):
    """An argument with empty or missing help text must not gain a stray leading
    space before the deprecation label.
    """
    arg = click.Argument(["foo"], required=False, help=help_text, deprecated=deprecated)
    ctx = click.Context(click.Command("cli"))
    assert arg.get_help_record(ctx)[1] == expected


def test_multiple_not_allowed():
    with pytest.raises(TypeError, match="multiple"):
        click.Argument(["a"], multiple=True)
