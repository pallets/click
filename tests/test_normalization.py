import pytest

import click

CONTEXT_SETTINGS = dict(token_normalize_func=lambda x: x.lower())


def test_option_normalization(runner):
    @click.command(context_settings=CONTEXT_SETTINGS)
    @click.option("--foo")
    @click.option("-x")
    def cli(foo, x):
        click.echo(foo)
        click.echo(x)

    result = runner.invoke(cli, ["--FOO", "42", "-X", 23])
    assert result.output == "42\n23\n"


def test_choice_normalization(runner):
    @click.command(context_settings=CONTEXT_SETTINGS)
    @click.option(
        "--method",
        type=click.Choice(
            ["SCREAMING_SNAKE_CASE", "snake_case", "PascalCase", "kebab-case"],
            case_sensitive=False,
        ),
    )
    def cli(method):
        click.echo(method)

    result = runner.invoke(cli, ["--METHOD=snake_case"])
    assert not result.exception, result.output
    assert result.output == "snake_case\n"

    # Even though it's case sensitive, the choice's original value is preserved
    result = runner.invoke(cli, ["--method=pascalcase"])
    assert not result.exception, result.output
    assert result.output == "PascalCase\n"

    result = runner.invoke(cli, ["--method=meh"])
    assert result.exit_code == 2
    assert (
        "Invalid value for '--method': 'meh' is not one of "
        "'screaming_snake_case', 'snake_case', 'pascalcase', 'kebab-case'."
    ) in result.output

    result = runner.invoke(cli, ["--help"])
    assert (
        "--method [screaming_snake_case|snake_case|pascalcase|kebab-case]"
        in result.output
    )


def test_command_normalization(runner):
    @click.group(context_settings=CONTEXT_SETTINGS)
    def cli():
        pass

    @cli.command()
    def foo():
        click.echo("here!")

    result = runner.invoke(cli, ["FOO"])
    assert result.output == "here!\n"


@pytest.mark.parametrize(
    ("args", "expect"),
    [
        pytest.param(["--rippe"], "Did you mean '--ripe'?", id="option-lowercase"),
        pytest.param(["--RIPPE"], "Did you mean '--ripe'?", id="option-uppercase"),
        pytest.param(["peeel"], "Did you mean 'peel'?", id="command-lowercase"),
        pytest.param(["PEEEL"], "Did you mean 'peel'?", id="command-uppercase"),
    ],
)
def test_suggestion_with_normalize_func(runner, args, expect):
    @click.group(context_settings={"token_normalize_func": str.lower})
    @click.option("--ripe", is_flag=True)
    def cli(ripe):
        pass

    @cli.command()
    def peel():
        pass

    result = runner.invoke(cli, args)
    assert result.exit_code == 2
    assert expect in result.output
