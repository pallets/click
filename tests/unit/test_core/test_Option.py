import enum

import pytest

import click
from click import Option
from click._base_utils import _split_opt
from click._utils import UNSET


@pytest.mark.parametrize(
    ("deprecated", "expected"),
    [(True, "(DEPRECATED)"), ("USE B INSTEAD", "(DEPRECATED: USE B INSTEAD)")],
)
@pytest.mark.parametrize("help_text", ["", None])
def test_deprecated_empty_help_no_leading_space(help_text, deprecated, expected):
    """An option with empty or missing help text must not gain a stray leading
    space before the deprecation label.
    """
    opt = click.Option(["--foo"], help=help_text, deprecated=deprecated)
    ctx = click.Context(click.Command("cli"))
    assert opt.get_help_record(ctx)[1] == expected


@pytest.mark.parametrize(
    ("param_decls", "kwargs", "expected"),
    [
        (["-v", "--verbose"], {"is_flag": True}, "-v, --verbose"),
        (["--config"], {}, "--config TEXT"),
        (["--color/--no-color"], {}, "--color / --no-color"),
        (["/debug;/no-debug"], {}, "/debug; /no-debug"),
    ],
)
@pytest.mark.parametrize("hidden", [False, True])
def test_help_spec(param_decls, kwargs, hidden, expected):
    """A hidden option still produces its spec via ``get_help_spec()``, unlike
    ``get_help_record()``.
    """
    opt = click.Option(param_decls, hidden=hidden, **kwargs)
    ctx = click.Context(click.Command("cli"))
    assert opt.get_help_spec(ctx) == expected

    if hidden:
        assert opt.get_help_record(ctx) is None
    else:
        assert opt.get_help_record(ctx)[0] == expected


@pytest.mark.parametrize(
    ("param_decls", "expected_spec", "expected_name"),
    [
        (["-t", "--times"], "--times", "times"),
        (["--times", "-t"], "--times", "times"),
        (["-t"], "-t", "t"),
        (["-t", "--times", "--repeat"], "--times", "times"),
        (["--color/--no-color"], "--color", "color"),
        (["/debug;/no-debug"], "/debug", "debug"),
    ],
)
def test_spec(param_decls, expected_spec, expected_name):
    """The spec is the declaration the name was derived from, so the longest
    prefix wins over declaration order.
    """
    opt = click.Option(param_decls)
    assert opt.spec == expected_spec
    assert opt.name == expected_name
    assert _split_opt(opt.spec)[1].replace("-", "_").lower() == opt.name


def test_spec_with_explicit_name():
    """An explicit name declaration leaves the spec to the remaining flags."""
    opt = click.Option(["--times", "repeat_count"])
    assert opt.spec == "--times"
    assert opt.name == "repeat_count"


def test_multiple_default_type():
    opt = click.Option(["-a"], multiple=True, default=(1, 2))
    assert opt.nargs == 1
    assert opt.multiple
    assert opt.type is click.INT
    ctx = click.Context(click.Command("test"))
    assert opt.get_default(ctx) == (1, 2)


def test_multiple_default_composite_type():
    opt = click.Option(["-a"], multiple=True, default=[(1, "a")])
    assert opt.nargs == 2
    assert opt.multiple
    assert isinstance(opt.type, click.Tuple)
    assert opt.type.types == [click.INT, click.STRING]
    ctx = click.Context(click.Command("test"))
    assert opt.type_cast_value(ctx, opt.get_default(ctx)) == ((1, "a"),)


@pytest.mark.parametrize(
    "default",
    [
        set(),
        {1, 2},
        frozenset(),
        frozenset(["git"]),
        {},
        {"a": 1},
    ],
)
def test_type_from_default_container(default):
    """Container defaults have no native Click type and fall back to STRING.

    This matches the documented rule: the type of the default value is used only if
    Click recognizes it, and it does not recognize ``set``, ``frozenset`` or ``dict``.
    """
    opt = click.Option(["-a"], default=default)
    assert opt.type is click.STRING


@pytest.mark.parametrize(
    ("type", "expect"),
    [
        (click.IntRange(1, 32), "1<=x<=32"),
        (click.IntRange(1, 32, min_open=True, max_open=True), "1<x<32"),
        (click.IntRange(1), "x>=1"),
        (click.IntRange(max=32), "x<=32"),
    ],
)
def test_intrange_default_help_text(type, expect):
    option = click.Option(["--num"], type=type, show_default=True, default=2)
    context = click.Context(click.Command("test"))
    assert option.get_help_extra(context) == {"default": "2", "range": expect}
    result = option.get_help_record(context)[1]
    assert expect in result


def test_count_default_type_help():
    """A count option with the default type should not show >=0 in help."""
    option = click.Option(["--count"], count=True, help="some words")
    context = click.Context(click.Command("test"))
    assert option.get_help_extra(context) == {}
    result = option.get_help_record(context)[1]
    assert result == "some words"


def test_file_type_help_default():
    """The default for a File type is a filename string. The string
    should be displayed in help, not an open file object.

    Type casting is only applied to defaults in processing, not when
    getting the default value.
    """
    option = click.Option(
        ["--infile"], type=click.File(), default=__file__, show_default=True
    )
    context = click.Context(click.Command("test"))
    assert option.get_help_extra(context) == {"default": __file__}
    result = option.get_help_record(context)[1]
    assert __file__ in result


@pytest.mark.parametrize(
    ("value", "expect_missing", "processed_value"),
    [
        (UNSET, True, None),
        (None, False, None),
        # Default type of the argument is str, so everything is processed as strings.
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
    ],
)
def test_required_option(value, expect_missing, processed_value):
    ctx = click.Context(click.Command(""))
    argument = click.Option(["-a"], required=True)

    if expect_missing:
        with pytest.raises(click.MissingParameter) as excinfo:
            argument.process_value(ctx, value)
        assert str(excinfo.value) == "Missing parameter: a"

    else:
        value = argument.process_value(ctx, value)
        assert value == processed_value


def test_option_name_must_be_an_identifier():
    """A short option is the one refused shape an argument cannot be written as."""
    with pytest.raises(TypeError, match="Could not determine name"):
        click.Option(["-0"])


def test_option_prompt_still_guards_against_a_nameless_option():
    """An unexposed option can still be named ``""``, which ``prompt=True`` refuses."""
    with pytest.warns(DeprecationWarning, match="not a valid Python identifier"):
        with pytest.raises(TypeError, match="'name' is required with 'prompt=True'"):
            click.Option(["--0-file"], expose_value=False, prompt=True)


def test_option_name_check_applies_when_not_exposed():
    """An unexposed option is named ``""``, and says a future release will refuse it."""
    with pytest.warns(DeprecationWarning, match="not a valid Python identifier"):
        assert click.Option(["--0foo"], expose_value=False).name == ""


def test_do_not_show_default_empty_multiple():
    """When show_default is True and multiple=True is set, it should not
    print empty default value in --help output.
    """
    opt = click.Option(["-a"], multiple=True, help="values", show_default=True)
    ctx = click.Context(click.Command("cli"))
    assert opt.get_help_extra(ctx) == {}
    message = opt.get_help_record(ctx)[1]
    assert message == "values"


@pytest.mark.parametrize(
    ("ctx_value", "opt_value", "extra_value", "expect"),
    [
        (None, None, {}, False),
        (None, False, {}, False),
        (None, True, {"default": "1"}, True),
        (False, None, {}, False),
        (False, False, {}, False),
        (False, True, {"default": "1"}, True),
        (True, None, {"default": "1"}, True),
        (True, False, {}, False),
        (True, True, {"default": "1"}, True),
        (False, "one", {"default": "(one)"}, True),
    ],
)
def test_show_default_precedence(ctx_value, opt_value, extra_value, expect):
    ctx = click.Context(click.Command("test"), show_default=ctx_value)
    opt = click.Option("-a", default=1, help="value", show_default=opt_value)
    assert opt.get_help_extra(ctx) == extra_value
    help = opt.get_help_record(ctx)[1]
    assert ("default:" in help) is expect


def test_type_from_flag_value():
    param = click.Option(["-a", "x"], default=True, flag_value=4)
    assert param.type is click.INT
    param = click.Option(["-b", "x"], flag_value=8)
    assert param.type is click.INT
    # Non-basic types auto-detect as UNPROCESSED to avoid stringification.
    param = click.Option(["-c", "x"], flag_value=EngineType.OSS)
    assert param.type is click.UNPROCESSED
    param = click.Option(["-d", "x"], flag_value=frozenset())
    assert param.type is click.UNPROCESSED
    param = click.Option(["-e", "x"], flag_value=set())
    assert param.type is click.UNPROCESSED
    param = click.Option(["-f", "x"], flag_value={})
    assert param.type is click.UNPROCESSED


@pytest.mark.parametrize(
    ("opt_decls", "opt_params", "expect_is_flag", "expect_is_bool_flag"),
    [
        # Not boolean flags.
        ("-a", {"type": int}, False, False),
        ("-a", {"type": bool}, False, False),
        ("-a", {"default": True}, False, False),
        ("-a", {"default": False}, False, False),
        ("-a", {"flag_value": 1}, True, False),
        # Boolean flags.
        ("-a", {"is_flag": True}, True, True),
        ("-a/-A", {}, True, True),
        ("-a", {"flag_value": True}, True, True),
        # Non-flag with flag_value.
        ("-a", {"is_flag": False, "flag_value": 1}, False, False),
    ],
)
def test_flag_auto_detection(
    opt_decls, opt_params, expect_is_flag, expect_is_bool_flag
):
    option = Option([opt_decls], **opt_params)
    assert option.is_flag is expect_is_flag
    assert option.is_bool_flag is expect_is_bool_flag


class EngineType(enum.Enum):
    OSS = enum.auto()
    PRO = enum.auto()
    MAX = enum.auto()


# Declarations whose lower casing is neither one-to-one nor length-preserving.
UNICODE_CASE_DECLS = [
    pytest.param("Ω", "ω", id="omega"),
    pytest.param("İ", "i\N{COMBINING DOT ABOVE}", id="dotted-capital-i"),
    pytest.param("ΟΔΟΣ", "οδος", id="final-sigma"),
    pytest.param("ẞ", "ß", id="capital-sharp-s"),
    pytest.param("\N{KELVIN SIGN}", "k", id="kelvin-sign"),
    pytest.param("foo-٣", "foo_٣", id="arabic-indic-digit"),
]


@pytest.mark.parametrize(("decl", "expect"), UNICODE_CASE_DECLS)
def test_option_explicit_name_keeps_its_case(decl, expect):
    """An explicit name is kept as spelled, which a future release will lower case."""
    if not decl.isidentifier():
        assert click.Option(["--x", decl]).name == "x"
        return

    with pytest.warns(DeprecationWarning, match="lower case an explicit name"):
        assert click.Option(["--x", decl]).name == decl

    assert decl.lower() == expect
