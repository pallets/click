import importlib.metadata
import warnings

import pytest

import click
import click.core
import click.utils


@pytest.mark.parametrize(
    ("module", "name", "target"),
    [
        # Stream helpers, re-exported from both `click` and `click.utils`.
        (click, "get_binary_stream", click.utils._get_binary_stream),
        (click, "get_text_stream", click.utils._get_text_stream),
        (click.utils, "get_binary_stream", click.utils._get_binary_stream),
        (click.utils, "get_text_stream", click.utils._get_text_stream),
        # Command-class aliases, re-exported from `click` and `click.core`.
        (click, "BaseCommand", click.core._BaseCommand),
        (click, "MultiCommand", click.core._MultiCommand),
        (click.core, "BaseCommand", click.core._BaseCommand),
        (click.core, "MultiCommand", click.core._MultiCommand),
        # Deprecated `click.utils` utilities.
        (click.utils, "LazyFile", click.utils._LazyFile),
        (click.utils, "KeepOpenFile", click.utils._KeepOpenFile),
        (click.utils, "make_default_short_help", click.utils._make_default_short_help),
        (click.utils, "PacifyFlushWrapper", click.utils._PacifyFlushWrapper),
        (click.utils, "safecall", click.utils._safecall),
        # Version metadata attribute.
        (click, "__version__", importlib.metadata.version("click")),
    ],
    ids=lambda v: getattr(v, "__name__", v),
)
def test_attr_deprecated(module, name, target):
    with pytest.warns(DeprecationWarning, match=name):
        value = getattr(module, name)

    assert value == target


@pytest.mark.parametrize(
    "module",
    [click, click.core, click.utils],
    ids=lambda m: m.__name__,
)
def test_unknown_attribute_raises(module):
    with pytest.raises(AttributeError, match="no_such_attribute"):
        _ = module.no_such_attribute


@pytest.mark.parametrize(
    ("param", "expected"),
    [
        (click.Option(["-t", "--times"]), "--times"),
        (click.Argument(["filename"]), "FILENAME"),
    ],
    ids=["option", "argument"],
)
def test_parameter_human_readable_name_deprecated(param, expected):
    with pytest.warns(DeprecationWarning, match="human_readable_name"):
        assert param.human_readable_name == expected

    assert param.spec == expected


@pytest.mark.parametrize("base", [click.Parameter, click.Option, click.Argument])
def test_parameter_human_readable_name_override_deprecated(base):
    """Click reads ``spec``, so an override of the old property has no effect."""
    with pytest.warns(DeprecationWarning, match="Override 'spec' instead"):

        class Custom(base):  # type: ignore[misc, valid-type]
            @property
            def human_readable_name(self) -> str:
                return "custom"


@pytest.mark.parametrize("base", [click.Parameter, click.Option, click.Argument])
def test_parameter_subclass_without_override_is_silent(base):
    """The warning names a subclass that overrides the property, and no other."""
    with warnings.catch_warnings(action="error", category=DeprecationWarning):

        class Custom(base):  # type: ignore[misc, valid-type]
            pass


@pytest.mark.parametrize(
    ("param", "args", "expect"),
    [
        (click.Option(["--fruit"], default="apple"), [], "apple"),
        (click.Option(["--fruit"]), ["--fruit", "kiwi"], "kiwi"),
        (click.Argument(["fruit"]), ["kiwi"], "kiwi"),
    ],
    ids=["option-default", "option-commandline", "argument"],
)
def test_parameter_consume_value_deprecated(param, args, expect):
    cli = click.Command("cli", params=[param])
    ctx = cli.make_context("cli", args, resilient_parsing=True)
    opts = {param.name: expect} if args else {}

    with pytest.warns(DeprecationWarning, match="consume_value"):
        value, _ = param.consume_value(ctx, opts)

    assert value == expect


@pytest.mark.parametrize("base", [click.Parameter, click.Option, click.Argument])
def test_parameter_consume_value_override_deprecated(base):
    with pytest.warns(DeprecationWarning, match="overrides 'consume_value'"):

        class Custom(base):  # type: ignore[misc, valid-type]
            def consume_value(self, ctx, opts):
                return super().consume_value(ctx, opts)


def test_parameter_consume_value_override_still_called(runner):
    """Click calls an override until the method is removed."""
    with pytest.warns(DeprecationWarning, match="overrides 'consume_value'"):

        class UpperOption(click.Option):
            def consume_value(self, ctx, opts):
                value, source = super().consume_value(ctx, opts)
                return value.upper(), source

    @click.command()
    @click.option("--fruit", cls=UpperOption)
    def cli(fruit):
        return fruit

    with pytest.warns(DeprecationWarning, match="'consume_value' is deprecated"):
        result = runner.invoke(
            cli, ["--fruit", "kiwi"], standalone_mode=False, catch_exceptions=False
        )

    assert result.return_value == "KIWI"


def test_isolated_filesystem_deprecated(runner):
    with pytest.warns(DeprecationWarning, match="isolated_filesystem"):
        with runner.isolated_filesystem():
            pass


@pytest.mark.parametrize(
    ("make_param", "match"),
    [
        pytest.param(
            lambda: click.Argument(["0foo"]),
            "not a valid Python identifier",
            id="argument-leading-digit",
        ),
        pytest.param(
            lambda: click.Argument(["foo.bar"]),
            "not a valid Python identifier",
            id="argument-dot",
        ),
        pytest.param(
            lambda: click.Argument(["foo bar"]),
            "not a valid Python identifier",
            id="argument-space",
        ),
        pytest.param(
            lambda: click.Argument([""]),
            "not a valid Python identifier",
            id="argument-empty-decl",
        ),
        pytest.param(
            lambda: click.Argument(["0foo"], expose_value=False),
            "not a valid Python identifier",
            id="argument-unexposed",
        ),
        pytest.param(
            lambda: click.Argument([], expose_value=False),
            "not a valid Python identifier",
            id="argument-no-decl",
        ),
        pytest.param(
            lambda: click.Option(["--0foo"], expose_value=False),
            "not a valid Python identifier",
            id="option-unexposed",
        ),
        pytest.param(
            lambda: click.Option([], expose_value=False),
            "not a valid Python identifier",
            id="option-no-decl",
        ),
        # A keyword is an identifier too, so this rule alone reports it.
        pytest.param(
            lambda: click.Option(["--from"]),
            "is a Python keyword",
            id="option-from",
        ),
        pytest.param(
            lambda: click.Option(["--import"]),
            "is a Python keyword",
            id="option-import",
        ),
        pytest.param(
            lambda: click.Argument(["class"]),
            "is a Python keyword",
            id="argument-class",
        ),
    ],
)
def test_unusable_name_deprecated(make_param, match):
    """A name Click 9.0 refuses reports which of its two rules it broke."""
    with pytest.warns(DeprecationWarning, match=match):
        make_param()


@pytest.mark.parametrize(
    "make_param",
    [
        pytest.param(lambda: click.Argument(["foo-bar"]), id="argument-hyphen"),
        pytest.param(lambda: click.Argument(["Foo_Bar"]), id="argument-case"),
        pytest.param(lambda: click.Option(["--foo-bar"]), id="option-hyphen"),
        pytest.param(
            lambda: click.Option(["--0foo", "zero_foo"]), id="option-explicit-name"
        ),
        # Soft keywords are contextual and name a parameter fine.
        pytest.param(lambda: click.Option(["--match"]), id="soft-keyword-match"),
        pytest.param(lambda: click.Argument(["type"]), id="soft-keyword-type"),
        # These lower case out of the keyword set.
        pytest.param(lambda: click.Option(["--True"]), id="true"),
        pytest.param(lambda: click.Option(["--None"]), id="none"),
    ],
)
def test_usable_name_not_deprecated(recwarn, make_param):
    """A name a callback can declare keeps working, and says nothing."""
    make_param()
    assert [w for w in recwarn if issubclass(w.category, DeprecationWarning)] == []


@pytest.mark.parametrize(
    "make_param",
    [
        pytest.param(lambda: click.Option(["--from"]), id="keyword"),
        pytest.param(lambda: click.Argument(["0foo"]), id="non-identifier"),
    ],
)
def test_unusable_name_says_it_will_raise(make_param):
    """Both refusals say a future release turns the warning into an error."""
    match = r"will raise a TypeError in a future Click release"
    with pytest.warns(DeprecationWarning, match=match):
        make_param()


@pytest.mark.parametrize(
    ("decl", "expect"),
    [
        pytest.param("Foo_Bar", "foo_bar", id="mixed-case"),
        pytest.param("X_Y", "x_y", id="upper-case"),
        pytest.param("ΟΔΟΣ", "οδος", id="final-sigma"),
        pytest.param("\N{KELVIN SIGN}", "k", id="kelvin-sign"),
    ],
)
def test_unnormalized_explicit_name_deprecated(decl, expect):
    """Click 9.0 lower cases an explicit name like any other declaration."""
    with pytest.warns(DeprecationWarning, match="lower cases an explicit name"):
        param = click.Option(["--x", decl])

    assert param.name == decl
    assert decl.lower() == expect


@pytest.mark.parametrize(
    "decls",
    [
        pytest.param(["--x", "foo_bar"], id="already-lower"),
        pytest.param(["--x", "_from"], id="leading-underscore"),
        pytest.param(["--Foo-Bar"], id="derived-not-explicit"),
        pytest.param(["--x", "café"], id="lower-case-non-ascii"),
    ],
)
def test_normalized_explicit_name_not_deprecated(recwarn, decls):
    """A name already spelled the way 9.0 spells it says nothing."""
    click.Option(decls)
    assert [w for w in recwarn if issubclass(w.category, DeprecationWarning)] == []


def test_unnormalized_name_on_a_refused_option_is_silent():
    """An option that cannot be built at all warns about nothing."""
    with pytest.raises(TypeError, match="No options defined"):
        with warnings.catch_warnings(action="error", category=DeprecationWarning):
            click.Option(["Foo_Bar"])
