# API reference

```{eval-rst}
.. automodule:: capn_crunch
   :no-members:

.. autoclass:: capn_crunch.BaseOptions
   :members: with_options
   :exclude-members: model_config

.. autofunction:: capn_crunch.add_options_to_parser

.. autofunction:: capn_crunch.create_options_from_parser

.. autofunction:: capn_crunch.options_to_cli_args

.. autofunction:: capn_crunch.options_to_dict

.. autoexception:: capn_crunch.OptionsTypeError
```

## Argparse actions

These are used by `add_options_to_parser`, and can also be given to
`ArgumentParser.add_argument` directly.

```{eval-rst}
.. autoclass:: capn_crunch.core.BooleanFlagPair
   :members: __init__
   :no-show-inheritance:

.. autoclass:: capn_crunch.core.OptionalBooleanFlagPair
   :members: __init__
   :no-show-inheritance:

.. autoclass:: capn_crunch.core.KeyValuePairs
   :members: none
   :no-show-inheritance:

.. autoclass:: capn_crunch.core.EnumChoices
   :members: none
   :no-show-inheritance:
```
