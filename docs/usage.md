---
file_format: mystnb
kernelspec:
  name: python3
---

# Getting started

```{code-cell} ipython3
:tags: [remove-cell]

from examples import CleanOptions, ImagingOptions
```

## Define the options

Options are a class derived from `BaseOptions`. Each field has a type and,
optionally, a default. The docstring under a field is its help text:

```{literalinclude} examples.py
:pyobject: ImagingOptions
```

:::{note}
Pydantic reads field docstrings from the source file, so they aren't found for
classes defined in a notebook or an interactive session. There, give the help
text with `Field(description=...)` instead:

```python
from pydantic import Field


class ImagingOptions(BaseOptions):
    size: int = Field(1024, description="Image size in pixels")
```
:::

Options are immutable. `with_options` gives a changed copy, and pydantic checks
the new values:

```{code-cell} ipython3
options = ImagingOptions(target="my-field")
options.with_options(size=2048)
```

## Build a command line

`add_options_to_parser` adds an argument for each field to an
`argparse.ArgumentParser`. A field without a default becomes a positional
argument, and every other field becomes a flag, with its default in the help:

```{code-cell} ipython3
from argparse import ArgumentParser

from capn_crunch import add_options_to_parser

parser = ArgumentParser(prog="image")
add_options_to_parser(parser, ImagingOptions)
parser.print_help()
```

`create_options_from_parser` turns the parsed arguments into options:

```{code-cell} ipython3
from capn_crunch import create_options_from_parser

args = parser.parse_args(["my-field", "--size", "2048", "--no-clean"])
create_options_from_parser(args, ImagingOptions)
```

A value that isn't one of a `Literal`'s values is rejected with a usage error:

```{code-cell} ipython3
try:
    parser.parse_args(["my-field", "--weighting", "robust"])
except SystemExit:
    pass
```

## Several options classes in one parser

Give each options class a prefix to share a parser, even when their field names
are the same, as `size` is here:

```{literalinclude} examples.py
:pyobject: CleanOptions
```

Pass the same prefix to `create_options_from_parser`:

```{code-cell} ipython3
parser = ArgumentParser(prog="pipeline")
add_options_to_parser(parser, ImagingOptions, prefix="imaging")
add_options_to_parser(parser, CleanOptions, prefix="clean")

args = parser.parse_args(["my-field", "--imaging-size", "512", "--clean-size", "16"])
print(create_options_from_parser(args, ImagingOptions, prefix="imaging"))
print(create_options_from_parser(args, CleanOptions, prefix="clean"))
```

## Back to the command line

`options_to_cli_args` gives the arguments that recreate a set of options, for
example to log the exact command a step ran with, or to start it again in
another process:

```{code-cell} ipython3
from capn_crunch import options_to_cli_args

options = ImagingOptions(target="my-field", weighting="uniform", clean=False)
cli_args = options_to_cli_args(options)
cli_args
```

Parsing them gives back the same options:

```{code-cell} ipython3
parser = add_options_to_parser(ArgumentParser(), ImagingOptions)
create_options_from_parser(parser.parse_args(cli_args), ImagingOptions) == options
```
