# Upgrade Guides

```{contents}
:depth: 1
:local: true
```

## Upgrading 8.3.X to 9.0
**This is under active construction and will not be finalized until 9.0.0 is released.**

This guide assumes the user is on version 8.3.X.

### Deprecations

For each deprecation, provide a brief explanation, and direct users to new function / class if available.
- A parameter name that is not a valid Python identifier, or that is a [Python keyword](https://docs.python.org/3/reference/lexical_analysis.html#keywords), is deprecated and will raise `TypeError` in a future release. [`str.isidentifier()`](https://docs.python.org/3/library/stdtypes.html#str.isidentifier) decides the first case, so `click.argument("0foo")` fails it. It accepts a keyword, so `click.option("--from")` names a parameter `from`, which no callback can declare. [Soft keywords](https://docs.python.org/3/reference/lexical_analysis.html#soft-keywords) such as `match` and `type` are contextual and unaffected, and `--True` and `--None` lower case out of the keyword set. To migrate, pass an explicit name (`click.option("--from", "source")`, `click.option("--0-file", "zero_file")`). An argument takes one declaration and has no explicit-name channel, so rename it and pass `metavar` to keep its old display (`click.argument("zero_file", metavar="0-FILE")`). See [#3827](https://github.com/pallets/click/pull/3827) and [#3866](https://github.com/pallets/click/pull/3866).
- An option name written as a Python identifier is deprecated when it is not already lower cased: `click.option("--x", "Foo_Bar")` names `Foo_Bar`, and a future release will name it `foo_bar`. To migrate, spell the name the way the callback declares it. See [#3827](https://github.com/pallets/click/pull/3827).
- `Parameter.human_readable_name` is deprecated and will be removed in a future release. Use `Parameter.spec` instead, which returns how the user spells the parameter on the command line. For an argument the two agree, since both return the metavar. For an option the old property returned the internal `name`, so the value changes from `my_option` to `--my-option`. Click no longer reads the property, so an override in a subclass has no effect: override `Parameter.spec` instead. Defining a subclass that still overrides `human_readable_name` emits a `DeprecationWarning`. See the [parameter names](parameters.md#parameter-names) section for the three strings that designate a parameter.
- `Parameter.consume_value` is deprecated and will be removed.

### Removals with prior deprecation

For each removal, provide a brief explanation, and direct users to new function / class if available. If possible, deprecate and remove in 10.0.0, rather than removing outright.
- The old parser is removed: the `click.parser` module, with `OptionParser`, and `Parameter.add_to_parser`. They were deprecated in 8.2. `Command.parse_args` parses the arguments directly, and `split_arg_string` is available as `click.split_arg_string`. Click no longer calls an override of `add_to_parser`, and gives no warning about it. Use `optparse` from the standard library if you need the old parser.
- `Context.protected_args` is removed. It was deprecated in 8.2. `Context.args` holds the subcommand name and its arguments: for `cli forecast paris`, the `ctx.args` of the group `cli` is `['forecast', 'paris']`, where it was `['paris']`, with `forecast` in `protected_args`.
- `BaseCommand` is removed. It was deprecated in 8.2, when `Command` became the base class for all commands. Use `Command` instead.
- `MultiCommand` is removed. It was deprecated in 8.2, when it was merged into `Group`. Use `Group` instead.
- `get_binary_stream` and `get_text_stream` are removed from `click` and `click.utils`. They were deprecated in 8.5. Use `sys.stdin.buffer` / `sys.stdout.buffer` for binary streams, and `sys.stdin` / `sys.stdout` (or `click.echo`) for text.
- `click.utils.LazyFile`, `KeepOpenFile`, `make_default_short_help`, `PacifyFlushWrapper` and `safecall` are removed. They were never intended to be public and were deprecated in 8.5. There is no public replacement.
- `CliRunner.isolated_filesystem()` is removed. It was deprecated in 8.5. It relied on `os.chdir`, which mutates process-global state and is not thread-safe. Replace it with a temporary directory (`tempfile.TemporaryDirectory`, or pytest's `tmp_path` fixture) and pass absolute paths to the command instead of relying on the current working directory. If a test does need a different working directory, use pytest's `monkeypatch.chdir()` or `contextlib.chdir()`. To run commands in parallel, use process-based isolation (such as `pytest-xdist`) rather than threads, since `CliRunner.invoke()` also redirects the process-global standard streams. See [#3700](https://github.com/pallets/click/issues/3700), [#3501](https://github.com/pallets/click/issues/3501) and the [testing guide](testing.md#running-tests-in-parallel).

### Removals with no prior deprecation

The changes were not able to be deprecated prior to removal. Explain clearly why then were not able to be deprecated first.
- The private helpers behind `get_binary_stream` and `get_text_stream` are removed: `click.utils._get_binary_stream`, and `binary_streams`, `text_streams` and `get_binary_stderr` from `click._compat`. They were private, so they were not deprecated first. Use `sys.stdin.buffer`, `sys.stdout.buffer` and `sys.stderr.buffer` for binary streams, and `sys.stdin`, `sys.stdout` and `sys.stderr` for text.

### Changes

- Error messages and deprecation warnings name an option by its spec rather than its internal name, so `The option 'my_option' is deprecated.` now reads `The option '--my-option' is deprecated.` Tests asserting on the old wording need updating.
- An option name used by two options, including as the on or off name of a boolean flag, raises a `TypeError` when parsing. Same for two option names that only become equal after `token_normalize_func`, and an optional argument declared before a required variadic argument. Instead, give each option a unique name, and use an option in place of the optional argument.
- Parser errors print the usage header, like other usage errors. Some messages change: `Option '--name' requires an argument.` now renders as `Option '--name' requires a value.`, `Option '--pair' requires 2 arguments.` renders to `Option '--pair' requires 2 values but 1 was given.`, and `Argument 'point' takes 2 values.` renders to `Argument '[POINT]...' requires 2 values but 1 was given.` Extra arguments raise `BadArgumentUsage` instead of its parent class `UsageError`. Tests asserting on the old wording need updating.

### Fixes

- An option with an optional value accepts a value that starts with a dash when it is attached, like `--level=-2` or `-l-2`. Before, Click read the value as an unknown option.
