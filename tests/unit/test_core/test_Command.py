import pytest

import click


@pytest.mark.parametrize(
    ("help_option_names", "params", "expected"),
    [
        # A single default name is returned unchanged.
        (["--help"], [], ["--help"]),
        # Declaration order is preserved verbatim, whatever it is.
        (["-h", "--help"], [], ["-h", "--help"]),
        (["--help", "-h"], [], ["--help", "-h"]),
        (["--help", "-h", "-?"], [], ["--help", "-h", "-?"]),
        (["-?", "--help", "-h"], [], ["-?", "--help", "-h"]),
        # Duplicate names collapse to their first occurrence, keeping order.
        (["--help", "--help"], [], ["--help"]),
        (["-h", "--help", "-h"], [], ["-h", "--help"]),
        # A name already claimed by another parameter's option is dropped.
        (["-h", "--help"], [["--help"]], ["-h"]),
        (["-h", "--help"], [["-h", "--verbose"]], ["--help"]),
        # Both options of a feature-switch flag are removed too.
        (["--shout", "--help"], [["--shout/--no-shout"]], ["--help"]),
        (["--no-shout", "--help"], [["--shout/--no-shout"]], ["--help"]),
        # Filtering every name out yields an empty list.
        (["-h", "--help"], [["-h"], ["--help"]], []),
        # Deduplication and conflict removal combine, order still preserved.
        (["-h", "--help", "-h", "--assist"], [["--assist"]], ["-h", "--help"]),
    ],
    ids=[
        "default",
        "order-short-long",
        "order-long-short",
        "order-three",
        "order-three-shuffled",
        "dedupe-adjacent",
        "dedupe-spread",
        "conflict-long",
        "conflict-short",
        "conflict-flag-on",
        "conflict-flag-off",
        "all-removed",
        "dedupe-and-conflict",
    ],
)
def test_get_help_option_names(help_option_names, params, expected):
    """Check help option names are deduplicated but keep stable order."""
    cli = click.Command("cli", params=[click.Option(decls) for decls in params])
    ctx = click.Context(cli, help_option_names=help_option_names)
    assert cli.get_help_option_names(ctx) == expected


@pytest.mark.parametrize(
    ("args", "params", "extra"),
    [
        pytest.param(["-a", "--nope"], {"opt": None, "point": None}, [], id="unknown"),
        pytest.param(
            ["-a", "--opt"], {"opt": None, "point": None}, [], id="missing value"
        ),
        pytest.param(
            ["-a", "--flag=1"], {"opt": None, "point": None}, [], id="flag value"
        ),
        pytest.param(
            ["-a", "1"], {"opt": None, "point": None}, ["1"], id="partial nargs"
        ),
        pytest.param(
            ["-a", "1", "2", "3"],
            {"opt": None, "point": ("1", "2")},
            ["3"],
            id="extra args",
        ),
    ],
)
def test_resilient_parsing_suppresses_usage_errors(args, params, extra):
    @click.command()
    @click.option("-a", is_flag=True)
    @click.option("--opt")
    @click.option("--flag", is_flag=True)
    @click.argument("point", nargs=2, required=False)
    def cli(a, opt, flag, point):
        pass

    with pytest.raises(click.UsageError):
        cli.make_context("cli", args.copy())

    ctx = cli.make_context("cli", args, resilient_parsing=True)
    assert ctx.params == {"a": True, "flag": False, **params}
    assert ctx.args == extra


def test_resilient_parsing_keeps_consumed_args():
    """When a later argument has partial values, the values already assigned to
    earlier arguments aren't left over as extra args.
    """

    @click.command()
    @click.argument("a", nargs=2)
    @click.argument("b", nargs=2)
    def cli(a, b):
        pass

    with pytest.raises(click.UsageError):
        cli.make_context("cli", ["x", "y", "z"])

    ctx = cli.make_context("cli", ["x", "y", "z"], resilient_parsing=True)
    assert ctx.params == {"a": ("x", "y"), "b": None}
    assert ctx.args == ["z"]


def test_command_default_prefixes():
    ctx = click.Command("cli").make_context("cli", [])
    assert ctx._opt_prefixes == {"-", "--"}


def test_command_collects_prefixes():
    @click.command()
    @click.option("+p", is_flag=True)
    @click.option("!e", is_flag=True)
    def cli(p, e):
        pass

    ctx = cli.make_context("cli", [])
    assert ctx._opt_prefixes == {"-", "--", "+", "!"}


def test_command_parse_args_collects_option_prefixes():
    @click.command()
    @click.option("+p", is_flag=True)
    @click.option("!e", is_flag=True)
    def test(p, e):
        pass

    ctx = click.Context(test)
    test.parse_args(ctx, [])

    assert ctx._opt_prefixes == {"-", "--", "+", "!"}


def test_repr():
    @click.command()
    def command():
        pass

    @click.group()
    def group():
        pass

    @group.command()
    def subcommand():
        pass

    assert repr(command) == "<Command command>"
    assert repr(group) == "<Group group>"
    assert repr(subcommand) == "<Command subcommand>"


def test_return_values():
    @click.command()
    def cli():
        return 42

    with cli.make_context("foo", []) as ctx:
        rv = cli.invoke(ctx)
        assert rv == 42
