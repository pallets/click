import itertools
import sys
import warnings

import pytest

import click

PARAM_KINDS = [
    pytest.param(click.Argument, "{decl}", id="argument"),
    pytest.param(click.Option, "--{decl}", id="option"),
]


# Declarations whose lower casing is neither one-to-one nor length-preserving.
UNICODE_CASE_DECLS = [
    pytest.param("Ω", "ω", id="omega"),
    pytest.param("İ", "i\N{COMBINING DOT ABOVE}", id="dotted-capital-i"),
    pytest.param("ΟΔΟΣ", "οδος", id="final-sigma"),
    pytest.param("ẞ", "ß", id="capital-sharp-s"),
    pytest.param("\N{KELVIN SIGN}", "k", id="kelvin-sign"),
    pytest.param("foo-٣", "foo_٣", id="arabic-indic-digit"),
]


NAME_TRANSFORM_DECLS = UNICODE_CASE_DECLS + [
    pytest.param("a-b-c", "a_b_c", id="interior-singles"),
    pytest.param("a-----b", "a_____b", id="interior-run"),
    pytest.param("a--", "a__", id="trailing"),
    pytest.param("-a-", "_a_", id="leading-survives-the-prefix"),
    pytest.param("-a----b--", "_a____b__", id="everywhere"),
    pytest.param("--", "__", id="dashes-only"),
    pytest.param("_-_", "___", id="around-an-underscore"),
]


# Declarations covering every shape the naming transform accepts.
NAME_SWEEP_DECLS = [
    "",
    "-",
    "--",
    "---",
    "0",
    "--0",
    "0-file",
    "--0-file",
    "foo.bar",
    "--foo.bar",
    "foo bar",
    "x",
    "--x",
    "X_Y",
    "--X-Y",
]


@pytest.mark.parametrize("count", [1, 2])
@pytest.mark.parametrize("expose_value", [True, False])
def test_parameter_name_is_an_identifier_or_deprecated(count, expose_value):
    built = 0

    for decls in itertools.product(NAME_SWEEP_DECLS, repeat=count):
        for cls in (click.Option, click.Argument):
            with warnings.catch_warnings(record=True, action="always") as caught:
                try:
                    param = cls(list(decls), expose_value=expose_value)
                except (TypeError, ValueError):
                    continue

            built += 1

            if param.name.isidentifier():
                continue

            assert any(issubclass(w.category, DeprecationWarning) for w in caught), (
                f"{cls.__name__}({list(decls)!r}, expose_value={expose_value})"
                f" named its parameter {param.name!r} without a warning"
            )

    assert built, "the sweep built no parameter, so it proves nothing"


@pytest.mark.parametrize(("cls", "form"), PARAM_KINDS)
@pytest.mark.parametrize(("decl", "expect"), NAME_TRANSFORM_DECLS)
def test_parameter_name_transform(cls, form, decl, expect):
    """``str.lower()`` is neither one-to-one nor length-preserving, and a
    dash becomes an underscore everywhere except an option's prefix.
    """
    assert cls([form.format(decl=decl)]).name == expect


@pytest.mark.parametrize(("cls", "form"), PARAM_KINDS)
@pytest.mark.parametrize(
    "decl",
    [
        pytest.param("0foo", id="leading-digit"),
        pytest.param("0", id="digit-only"),
        pytest.param("foo.bar", id="dot"),
        pytest.param("foo bar", id="space"),
        pytest.param("\u0663foo", id="leading-arabic-indic-digit"),
        # Separators that read as a hyphen but are not the one replaced.
        pytest.param("foo\N{NON-BREAKING HYPHEN}bar", id="non-breaking-hyphen"),
        pytest.param("foo\u2013bar", id="en-dash"),
        pytest.param("foo\u2212bar", id="minus-sign"),
        # Characters that occupy no width at all.
        pytest.param("a\N{ZERO WIDTH SPACE}b", id="zero-width-space"),
        pytest.param("a\N{SOFT HYPHEN}b", id="soft-hyphen"),
        pytest.param("a\N{RIGHT-TO-LEFT OVERRIDE}b", id="right-to-left-override"),
        # Even nothing at all, which reaches an option as a bare ``--``.
        pytest.param("", id="empty"),
    ],
)
def test_parameter_name_not_an_identifier_is_deprecated(cls, form, decl):
    """A future release will refuse every one of these; 9.0 keeps them and says so.

    An exposed option is the exception, since it already refuses them.
    """
    spec = form.format(decl=decl)

    if cls is click.Option:
        with pytest.raises(TypeError, match="Could not determine name"):
            cls([spec])
        return

    with pytest.warns(DeprecationWarning, match="not a valid Python identifier"):
        param = cls([spec])

    assert not param.name.isidentifier()


@pytest.mark.parametrize(("cls", "form"), PARAM_KINDS)
@pytest.mark.parametrize(
    "char",
    [
        pytest.param("\N{ZERO WIDTH JOINER}", id="zero-width-joiner"),
        pytest.param("\N{ZERO WIDTH NON-JOINER}", id="zero-width-non-joiner"),
    ],
)
def test_parameter_name_identifier_check_follows_the_unicode_table(cls, form, char):
    """Python 3.13 allows unicode zero-width joiner and non-joiner in identifiers."""
    name = f"a{char}b"
    assert name.isidentifier() == (sys.version_info >= (3, 13))
    decl = form.format(decl=name)

    if name.isidentifier():
        assert cls([decl]).name == name
        return

    if cls is click.Option:
        with pytest.raises(TypeError, match="Could not determine name"):
            cls([decl])
        return

    with pytest.warns(DeprecationWarning, match="not a valid Python identifier"):
        assert cls([decl]).name == name
