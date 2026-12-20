---
file_format: mystnb
kernelspec:
  name: python3
---

# Field types

How each kind of field becomes a command line argument:

| Field | Argument |
| --- | --- |
| Required field | Positional argument |
| Field with a default | `--name value`, with the default shown in `--help` |
| `bool` | `--name` / `--no-name` |
| `bool \| None` | `--name` / `--no-name`, or `--name true` |
| `list`, `set`, `tuple` | `--name a b c` |
| `Literal` or `Enum` | `--name value`, with the allowed values shown in `--help` |
| `dict` | `--name key=value key2=value2` |
| Another options class | One argument per field, e.g. `--inner-name value` |

The examples on this page parse a command line with this function:

```{code-cell} ipython3
from argparse import ArgumentParser

from capn_crunch import add_options_to_parser, create_options_from_parser


def parse(options_class, *argv):
    """Parse a command line into options"""
    parser = add_options_to_parser(ArgumentParser(prog="ship"), options_class)
    return create_options_from_parser(parser.parse_args(argv), options_class)
```

```{code-cell} ipython3
:tags: [remove-cell]

from examples import (
    ChartOptions,
    CrewOptions,
    DepthOptions,
    GalleonOptions,
    LanternOptions,
    SailOptions,
)
```

## Booleans

A `bool` field is a pair of flags, whatever its default. A field whose name
starts with `no` pairs `--no-name` with `--name`:

```{literalinclude} examples.py
:pyobject: SailOptions
```

```{code-cell} ipython3
print(parse(SailOptions, "--hoist", "--no-anchor"))
print(parse(SailOptions, "--no-hoist", "--anchor"))
```

A `bool | None` field keeps its default (usually `None`) when neither flag is
given. The flag can also take a value:

```{literalinclude} examples.py
:pyobject: LanternOptions
```

```{code-cell} ipython3
print(parse(LanternOptions))
print(parse(LanternOptions, "--lit"))
print(parse(LanternOptions, "--no-lit"))
print(parse(LanternOptions, "--lit", "false"))
```

## Lists, sets and tuples

These take several values. A fixed length tuple takes exactly that many:

```{literalinclude} examples.py
:pyobject: ChartOptions
```

```{code-cell} ipython3
parse(ChartOptions, "--ports", "Nassau", "Tortuga", "--position", "18.5", "-72.3")
```

## Choices

`Literal` and `Enum` fields, including `StrEnum` and `IntEnum`, list their
values in `--help`, and other values are rejected. Inside a list or a union
with `None`, each value is checked:

```{literalinclude} examples.py
:pyobject: Rank
```

```{literalinclude} examples.py
:pyobject: CrewOptions
```

```{code-cell} ipython3
parser = add_options_to_parser(ArgumentParser(prog="ship"), CrewOptions)
parser.print_help()
```

```{code-cell} ipython3
parse(CrewOptions, "--rank", "3", "--duties", "watch", "galley")
```

For an `Enum`, a value is allowed when pydantic accepts it, so the check never
rejects a value that pydantic would convert. `Flag` enums aren't restricted,
because combinations of their members are valid too.

## Dictionaries

A `dict` field takes `key=value` pairs. Each pair is split at its first `=`,
and pydantic converts the keys and values to the field's types:

```{literalinclude} examples.py
:pyobject: DepthOptions
```

```{code-cell} ipython3
parse(DepthOptions, "--depths", "north=10", "south=20")
```

## Nested options

A field holding another options class becomes one argument per field of that
class, named after both fields. Defaults come from the field's default:

```{literalinclude} examples.py
:pyobject: CannonOptions
```

```{literalinclude} examples.py
:pyobject: GalleonOptions
```

```{code-cell} ipython3
parser = add_options_to_parser(ArgumentParser(prog="ship"), GalleonOptions)
parser.print_help()
```

```{code-cell} ipython3
parse(GalleonOptions, "--cannons-count", "40", "--cannons-loaded")
```

A field whose type is a union, such as `CannonOptions | None`, stays a single
argument, as does one whose arguments would clash with another field's.
