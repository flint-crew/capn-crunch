# Capn Crunch

The pirate ~~cereal~~ serialiser. Options handling using Pydantic for the Flint Crew.

## Installation

```
pip install capn-crunch
```

## Usage

Describe a set of options as a class derived from `BaseOptions`. Each field is
type checked by [pydantic](https://docs.pydantic.dev), and the docstring under a
field becomes its help text.

```python
from argparse import ArgumentParser
from typing import Literal

from capn_crunch import (
    BaseOptions,
    add_options_to_parser,
    create_options_from_parser,
    options_to_cli_args,
)


class ImagingOptions(BaseOptions):
    target: str
    """Name of the field to image"""
    size: int = 1024
    """Image size in pixels"""
    weighting: Literal["natural", "uniform", "briggs"] = "briggs"
    """Visibility weighting"""
    clean: bool = True
    """Whether to clean the image"""


parser = ArgumentParser()
add_options_to_parser(parser, ImagingOptions)
args = parser.parse_args(["my-field", "--size", "2048", "--no-clean"])
options = create_options_from_parser(args, ImagingOptions)

# Options are immutable: with_options gives a changed copy
uniform = options.with_options(weighting="uniform")

# The command line arguments that recreate the options
print(options_to_cli_args(uniform))
```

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

Several options classes can share a parser, even with the same field names, by
giving each a prefix:

```python
parser = ArgumentParser()
add_options_to_parser(parser, ImagingOptions, prefix="imaging")
add_options_to_parser(parser, CleanOptions, prefix="clean")
args = parser.parse_args()
imaging = create_options_from_parser(args, ImagingOptions, prefix="imaging")
clean = create_options_from_parser(args, CleanOptions, prefix="clean")
```
