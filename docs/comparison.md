---
file_format: mystnb
kernelspec:
  name: python3
---

# Comparison with pydantic-settings

[pydantic-settings](https://docs.pydantic.dev/latest/concepts/pydantic_settings/)
and capn-crunch both fill a pydantic model from the command line, but they
start from different places:

- **pydantic-settings** loads an application's settings from many sources at
  once: environment variables, `.env` files, secrets, config files and the
  command line, in a set order of priority.
- **capn-crunch** adds an options class to an argparse parser you already have,
  and turns the parsed arguments into options. The command line is its only
  source, unless the parser adds more (see
  [Config files with ConfigArgParse](configargparse.md)).

## At a glance

| | capn-crunch | pydantic-settings |
| --- | --- | --- |
| Starts from | An argparse parser you build | The settings class: `CliApp.run` builds the parser, or `CliSettingsSource` adds to yours |
| Sources | The command line, plus config files and environment variables through ConfigArgParse | Environment variables, `.env` files, secrets, TOML, YAML and JSON files, cloud secret stores and the command line |
| Environment variables | Only if you ask for them | Read by default: a field `size` is set by `SIZE` |
| Lists | `--channels 1 2` | `--channels 1,2`, `--channels 1 --channels 2` or JSON |
| Dictionaries | `--depths a=1 b=2` | `--depths a=1,b=2` or JSON |
| Nested models | `--cannons-count 3` | `--cannons.count 3` or JSON |
| `bool \| None` | `--lit`, `--no-lit` or `--lit true` | `--lit true` or `--lit null` |
| A value not allowed by a `Literal` | Usage error from argparse | Pydantic `ValidationError` |
| Several classes in one parser | `prefix=` | `cli_prefix`, with a shared root parser |
| Subcommands | argparse subparsers, one options class each | `CliSubCommand` fields |
| Back to the command line | `options_to_cli_args` | `CliApp.serialize` |
| Options after creation | Immutable, changed with `with_options` | Mutable, unless the class sets `frozen=True` |
| Dependencies | pydantic | pydantic, python-dotenv, typing-inspection |

## When to choose capn-crunch

- You already have argparse or ConfigArgParse command lines, and want to add
  options to them without changing how they parse.
- A pipeline has several steps, each with its own options class, and one
  command line or config file sets them all.
- Values should come only from the sources you set up. A stray environment
  variable such as `SIZE` or `TARGET` can't change a run.
- Options are passed through a pipeline, and should not change once created.
- Command lines should read the way argparse users expect: space-separated
  lists, `key=value` pairs and `--name` / `--no-name` flags.

## When to choose pydantic-settings

- The values mainly come from the environment: a service or container
  configured with environment variables, `.env` files or secrets.
- You want config files and their priority handled by pydantic itself, without
  ConfigArgParse.
- You're building a new command line from scratch, especially one built around
  subcommands, and are happy for the settings classes to define it.
- You need sources such as AWS, Azure or Google Cloud secret stores.

The two work together too. Both are pydantic models, so an application can
read its environment with pydantic-settings and give each processing step
capn-crunch options.

## Side by side

The examples below run on every build of these docs, against the version of
pydantic-settings the docs are built with. The same options, written for each:

```{literalinclude} examples.py
:pyobject: ImagingOptions
```

```{literalinclude} examples.py
:pyobject: ImagingSettings
```

```{code-cell} ipython3
:tags: [remove-cell]

import os

from examples import ImagingOptions, ImagingSettings
```

### The command line

The same values, in each one's syntax:

```{code-cell} ipython3
from argparse import ArgumentParser

from capn_crunch import add_options_to_parser, create_options_from_parser

parser = add_options_to_parser(ArgumentParser(prog="image"), ImagingOptions)
args = parser.parse_args(["my-field", "--size", "2048", "--no-clean", "--channels", "1", "2"])
create_options_from_parser(args, ImagingOptions)
```

```{code-cell} ipython3
from pydantic_settings import CliApp

CliApp.run(
    ImagingSettings,
    cli_args=["my-field", "--size", "2048", "--no-clean", "--channels", "1,2"],
)
```

### Environment variables

pydantic-settings reads the environment by default, so a variable named after a
field sets it. capn-crunch only reads the command line it's given:

```{code-cell} ipython3
os.environ["SIZE"] = "64"

print(CliApp.run(ImagingSettings, cli_args=["my-field"]))
print(create_options_from_parser(parser.parse_args(["my-field"]), ImagingOptions))

del os.environ["SIZE"]
```

### Back to the command line

Both can turn values back into the arguments that recreate them:

```{code-cell} ipython3
from capn_crunch import options_to_cli_args

options_to_cli_args(ImagingOptions(target="my-field", size=2048, channels=[1, 2]))
```

```{code-cell} ipython3
CliApp.serialize(ImagingSettings(target="my-field", size=2048, channels=[1, 2]))
```
