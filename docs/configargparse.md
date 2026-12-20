---
file_format: mystnb
kernelspec:
  name: python3
---

# Config files with ConfigArgParse

[ConfigArgParse](https://github.com/bw2/ConfigArgParse) is a drop-in
replacement for `argparse.ArgumentParser` that also reads values from config
files and environment variables. `add_options_to_parser` works with its
parsers unchanged, so options can come from a config file, with the command
line taking precedence.

```bash
pip install configargparse
```

## Reading a config file

A config file key is the argument's flag without the leading `--`. Booleans
take `true` or `false`, and lists are written in square brackets:

```{code-cell} ipython3
import tempfile
from pathlib import Path

config_file = Path(tempfile.mkdtemp()) / "imaging.cfg"
config_file.write_text(
    """
size = 2048
weighting = uniform
clean = false
channels = [1, 2, 3]
"""
)
print(config_file.read_text())
```

These options are used:

```{literalinclude} examples.py
:pyobject: ImagingOptions
```

```{code-cell} ipython3
:tags: [remove-cell]

from examples import CleanOptions, ImagingOptions, VoyageOptions
```

```{code-cell} ipython3
import configargparse

from capn_crunch import add_options_to_parser, create_options_from_parser

parser = configargparse.ArgumentParser(prog="image")
parser.add_argument("--config", is_config_file=True, help="Config file to read")
add_options_to_parser(parser, ImagingOptions)

args = parser.parse_args(["my-field", "--config", str(config_file)])
create_options_from_parser(args, ImagingOptions)
```

## The command line takes precedence

A value given on the command line replaces the one from the config file.
`format_values` shows where each value came from:

```{code-cell} ipython3
args = parser.parse_args(["my-field", "--config", str(config_file), "--size", "512"])
print(parser.format_values())
create_options_from_parser(args, ImagingOptions)
```

Values from a config file are checked the same way as the command line, so a
value that isn't allowed is rejected:

```{code-cell} ipython3
bad_config_file = config_file.with_name("bad.cfg")
bad_config_file.write_text("weighting = robust\n")
print(bad_config_file.read_text())

try:
    parser.parse_args(["my-field", "--config", str(bad_config_file)])
except SystemExit:
    pass
```

## Other field types

Every kind of field can be set from a config file. For `bool | None` fields,
`true` and `false` set the value, and leaving the key out keeps the default. A
`dict` field takes its `key=value` pairs as a list, and a nested options class
takes a key for each of its fields:

```{literalinclude} examples.py
:pyobject: VoyageOptions
```

```{code-cell} ipython3
voyage_config_file = config_file.with_name("voyage.cfg")
voyage_config_file.write_text(
    """
lit = true
depths = [north=10, south=20]
cannons-count = 32
cannons-loaded = true
"""
)
print(voyage_config_file.read_text())

parser = configargparse.ArgumentParser(default_config_files=[str(voyage_config_file)])
add_options_to_parser(parser, VoyageOptions)
create_options_from_parser(parser.parse_args([]), VoyageOptions)
```

## Several options classes in one config file

With prefixes, one config file can hold the options of several steps:

```{code-cell} ipython3
pipeline_config_file = config_file.with_name("pipeline.cfg")
pipeline_config_file.write_text(
    """
imaging-size = 4096
clean-size = 32
clean-threshold = 5
"""
)
print(pipeline_config_file.read_text())

parser = configargparse.ArgumentParser(default_config_files=[str(pipeline_config_file)])
add_options_to_parser(parser, ImagingOptions, prefix="imaging")
add_options_to_parser(parser, CleanOptions, prefix="clean")

args = parser.parse_args(["my-field"])
print(create_options_from_parser(args, ImagingOptions, prefix="imaging"))
print(create_options_from_parser(args, CleanOptions, prefix="clean"))
```
