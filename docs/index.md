# capn-crunch

The pirate ~~cereal~~ serialiser. Options handling using
[pydantic](https://docs.pydantic.dev) for the Flint Crew.

Describe a set of options as a class, and capn-crunch builds the command line
for it with [argparse](https://docs.python.org/3/library/argparse.html): each
field becomes an argument, its docstring becomes the help text, and pydantic
checks every value.

```bash
pip install capn-crunch
```

```{toctree}
:maxdepth: 2

usage
fields
configargparse
comparison
api
```
