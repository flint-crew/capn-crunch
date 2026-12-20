"""
Capn-Crunch options.

Contains the core of the option class containers that are used to
hold stateful properties throughout the flint-crew codebases.
"""

from __future__ import annotations

import copy
import logging
import re
from argparse import OPTIONAL, Action, ArgumentError, BooleanOptionalAction
from collections.abc import Mapping
from dataclasses import dataclass
from enum import Enum, Flag
from types import NoneType, UnionType
from typing import (
    TYPE_CHECKING,
    Any,
    Literal,
    Self,
    TypeVar,
    Union,
    get_args,
    get_origin,
)

from pydantic import BaseModel, ConfigDict, TypeAdapter, ValidationError
from pydantic_core import PydanticUndefined

if TYPE_CHECKING:
    from argparse import ArgumentParser, Namespace
    from collections.abc import Iterator, Sequence

    from pydantic.fields import FieldInfo

logger = logging.getLogger(__name__)


class OptionsTypeError(TypeError, AssertionError):
    """
    Raised when a class given as an options class is not a pydantic model.

    It is also an ``AssertionError``, which these checks raised before, so
    existing ``except AssertionError`` blocks still catch it.
    """


def _negated_flag(option: str) -> str:
    """
    Give the flag that negates a ``--name`` style flag.

    The negation of ``--name`` is ``--no-name``, while the negation of a name
    that already starts with ``no`` drops it.

    Args:
        option (str): The flag to negate.

    Returns:
        str: The negating flag.

    """
    if option.startswith("--no-"):
        return "--" + option.removeprefix("--no-")
    return "--no-" + option.removeprefix("--")


class BooleanFlagPair(BooleanOptionalAction):
    """
    A pair of flags for a ``bool`` option.

    ``--name`` sets True and its negation sets False. The negation of ``--name``
    is ``--no-name``, while the negation of a name that already starts with
    ``no`` drops it, so ``--no-name`` pairs with ``--name`` rather than
    ``--no-no-name``.

    It is a ``BooleanOptionalAction``, with each flag followed by its negation,
    so tools that recognise that action (e.g. configargparse, which turns
    ``name = true`` in a config file into the flag) treat it the same way.
    """

    def __init__(
        self,
        option_strings: Sequence[str],
        dest: str,
        *,
        default: bool | None = None,
        required: bool = False,
        help: str | None = None,  # noqa: A002
    ) -> None:
        """
        Add the negation of each option string.

        Args:
            option_strings (Sequence[str]): The flags that set True.
            dest (str): Attribute the value is stored in.
            default (bool | None, optional): Value when neither flag is given. Defaults to None.
            required (bool, optional): Whether one of the flags must be given. Defaults to False.
            help (str | None, optional): Help text. Defaults to None.

        """
        self.true_option_strings = set(option_strings)
        paired = []
        for option in option_strings:
            paired.append(option)
            if option.startswith("--"):
                paired.append(_negated_flag(option))
        # BooleanOptionalAction would add --no-* to every flag, so set up the
        # pair here instead
        Action.__init__(
            self,
            option_strings=paired,
            dest=dest,
            nargs=0,
            default=default,
            required=required,
            help=help,
        )

    def __call__(
        self,
        _parser: ArgumentParser,
        namespace: Namespace,
        _values: object,
        option_string: str | None = None,
    ) -> None:
        """Store True for the flags given at construction, False for their negations."""
        setattr(namespace, self.dest, option_string in self.true_option_strings)

    def format_usage(self) -> str:
        """Show both flags of the pair in the usage line."""
        return " | ".join(self.option_strings)


class OptionalBooleanFlagPair(BooleanFlagPair):
    """
    A pair of flags for a ``bool | None`` option.

    As ``BooleanFlagPair``, ``--name`` sets True and ``--no-name`` sets False,
    and the default (usually ``None``) is kept when neither is given. The
    positive flag also takes an optional value, so ``--name true`` and
    ``--name false`` still work as they did before the pair was added: the
    value is passed on unchanged for pydantic to convert.

    As the value is optional, ``--name`` followed by a positional argument
    takes that argument as its value. Give the flag after positional arguments,
    or as ``--name=true``, to avoid this.
    """

    def __init__(
        self,
        option_strings: Sequence[str],
        dest: str,
        *,
        default: bool | None = None,
        required: bool = False,
        help: str | None = None,  # noqa: A002
    ) -> None:
        """
        Add the negation of each option string, and let the flags take a value.

        Args:
            option_strings (Sequence[str]): The flags that set True.
            dest (str): Attribute the value is stored in.
            default (bool | None, optional): Value when neither flag is given. Defaults to None.
            required (bool, optional): Whether one of the flags must be given. Defaults to False.
            help (str | None, optional): Help text. Defaults to None.

        """
        super().__init__(
            option_strings=option_strings,
            dest=dest,
            default=default,
            required=required,
            help=help,
        )
        self.nargs = OPTIONAL
        self.metavar = "BOOL"

    def __call__(
        self,
        _parser: ArgumentParser,
        namespace: Namespace,
        values: object,
        option_string: str | None = None,
    ) -> None:
        """Store True or the value given for the positive flags, False for their negations."""
        if option_string in self.true_option_strings:
            setattr(namespace, self.dest, True if values is None else values)
            return
        if values is not None:
            msg = f"takes no value, got {values!r}"
            raise ArgumentError(self, msg)
        setattr(namespace, self.dest, False)


class KeyValuePairs(Action):
    """
    Collect ``key=value`` arguments into a ``dict``.

    Each value is split at its first ``=``. Keys and values are stored as
    strings, for pydantic to convert to the field's types.
    """

    def __call__(
        self,
        _parser: ArgumentParser,
        namespace: Namespace,
        values: str | Sequence[Any] | None,
        _option_string: str | None = None,
    ) -> None:
        """Store the ``key=value`` pairs given as a ``dict``."""
        if values is None:
            values = []
        elif isinstance(values, str):
            values = [values]

        pairs: dict[str, str] = {}
        for item in values:
            key, separator, value = str(item).partition("=")
            if not separator:
                msg = f"expected KEY=VALUE, got {item!r}"
                raise ArgumentError(self, msg)
            pairs[key] = value
        setattr(namespace, self.dest, pairs)


def _is_union(origin: object) -> bool:
    """
    Whether the origin of an annotation (from ``typing.get_origin``) is a union.

    ``X | None`` gives ``types.UnionType``, but ``Optional[X]`` and ``Literal[...] | None``
    give ``typing.Union`` (until python 3.14 where these are unified).

    Args:
        origin (object): The origin of the annotation.

    Returns:
        bool: Whether the annotation is a union.

    """
    return origin is UnionType or origin is Union


class BaseOptions(BaseModel):
    """
    A base class that Options style flint classes can inherit from.

    This is derived from ``pydantic.BaseModel``,
    and can be used for validation of supplied values.

    Class derived from ``BaseOptions`` are immutable by
    default, and have the docstrings of attributes
    extracted.
    """

    model_config = ConfigDict(
        frozen=True,
        from_attributes=True,
        use_attribute_docstrings=True,
        extra="forbid",
        arbitrary_types_allowed=True,
    )

    def with_options(self, /, **kwargs: Any) -> Self:  # noqa: ANN401
        """
        Modify options.

        Returns a new instance of the options class.

        Returns:
            Self: A new instance of the options.

        """
        new_args = self.__dict__.copy()
        new_args.update(**kwargs)

        return self.__class__(**new_args)

    def _asdict(self) -> dict[str, Any]:
        return self.model_dump()


def options_to_dict(input_options: BaseOptions) -> dict:
    """
    Convert options to a dictionary.

    Most of `flint` `Option` and `Result` classes used `typing.NamedTuples`, which carry with
    it a `_asdict` method to convert them to a dictionary. Future roadmap plans to move over to
    pydantic type models. This is a place holder function to help transition to this.

    Args:
        input_options (Any): Item to convert to a dictionary

    Raises:
        TypeError: Raised if the conversion to a dictionary was not successful

    Returns:
        Dict: The dictionary version of the input options

    """
    if "_asdict" in dir(input_options):
        return input_options._asdict()

    try:
        if issubclass(input_options, BaseModel):
            return dict(**input_options.__dict__)
    except TypeError:
        logger.debug(f"can not use issubclass on {input_options}")

    try:
        return dict(**input_options)
    except TypeError as err:
        msg = f"Input options is not known: {type(input_options)}"
        raise TypeError(msg) from err


class EnumChoices:
    """
    The choices argparse shows and checks for ``Enum`` fields.

    Iterating gives the text of each member's value, which ``--help`` lists. A
    value is one of the choices if pydantic accepts it for one of the enums, so
    argparse rejects only what pydantic would reject, and the value given is
    passed on unchanged for pydantic to convert.
    """

    def __init__(self, enum_classes: Sequence[type[Enum]]) -> None:
        """
        Collect the values of the enums.

        Args:
            enum_classes (Sequence[type[Enum]]): The enums whose members are the choices.

        """
        values = (str(member.value) for enum_class in enum_classes for member in enum_class)
        self._values = tuple(dict.fromkeys(values))
        self._adapters = tuple(TypeAdapter(enum_class) for enum_class in enum_classes)

    def __iter__(self) -> Iterator[str]:
        """Give the text of each member's value."""
        return iter(self._values)

    def __len__(self) -> int:
        """Give the number of distinct member values."""
        return len(self._values)

    def __contains__(self, value: object) -> bool:
        """Whether pydantic accepts the value for one of the enums."""
        for adapter in self._adapters:
            try:
                adapter.validate_python(value)
            except ValidationError:
                continue
            return True
        return False

    def __repr__(self) -> str:
        """Show the member values."""
        return f"{type(self).__name__}({self._values!r})"


def _get_enum_classes(annotation: object) -> list[type[Enum]] | None:
    """
    Collect the ``Enum`` classes of an annotation.

    Enums nested inside unions (e.g. ``Color | None``) and containers (e.g.
    ``list[Color]``) are also searched. If any member of a union or container is
    not an ``Enum``, or is a ``Flag`` (which also accepts combinations of its
    members), the values are unrestricted.

    Args:
        annotation (object): The type annotation to inspect.

    Returns:
        list[type[Enum]] | None: The enums, or ``None`` if unrestricted.

    """
    if isinstance(annotation, type) and issubclass(annotation, Enum):
        return None if issubclass(annotation, Flag) else [annotation]

    origin = get_origin(annotation)
    if not _is_union(origin) and origin not in (list, tuple, set):
        return None

    enum_classes: list[type[Enum]] = []
    for arg in get_args(annotation):
        if arg is NoneType or arg is Ellipsis:
            continue
        arg_enum_classes = _get_enum_classes(arg)
        if arg_enum_classes is None:
            return None
        enum_classes.extend(arg_enum_classes)

    return list(dict.fromkeys(enum_classes)) or None


def _get_literal_choices(annotation: object) -> tuple[Any, ...] | None:
    """
    Collect the allowed values of a ``Literal`` annotation.

    ``Literal`` types nested inside unions (e.g. ``Literal[...] | None``) and
    containers (e.g. ``list[Literal[...]]``) are also searched. If any member of
    a union or container is not ``Literal`` based the values are unrestricted.

    Args:
        annotation (object): The type annotation to inspect.

    Returns:
        tuple[Any, ...] | None: The allowed values, or ``None`` if unrestricted.

    """
    origin = get_origin(annotation)
    if origin is Literal:
        return get_args(annotation)

    if not _is_union(origin) and origin not in (list, tuple, set):
        return None

    choices: list[Any] = []
    for arg in get_args(annotation):
        if arg is NoneType or arg is Ellipsis:
            continue
        arg_choices = _get_literal_choices(arg)
        if arg_choices is None:
            return None
        choices.extend(arg_choices)

    return tuple(dict.fromkeys(choices)) or None


def _create_choices_options(annotation: object) -> dict[str, Any]:
    """
    Create the ``choices`` (and ``type``) argparse options for a ``Literal`` or ``Enum``.

    For ``Literal`` annotations, only ``str``, ``int`` or ``float`` literals of a single
    type are supported, as argparse needs to convert the supplied string before checking
    it against the choices. Other literals (``bool``, ``Enum`` members, mixed types)
    are left unrestricted and are validated by pydantic. Choices of fixed length
    tuples with different literals in each position are merged together.

    ``Enum`` annotations list their values, and leave the check of each value to
    pydantic (see ``EnumChoices``).

    Args:
        annotation (object): The type annotation to inspect.

    Returns:
        dict[str, Any]: Argparse options, empty if no choices apply.

    """
    enum_classes = _get_enum_classes(annotation)
    if enum_classes is not None:
        return {"choices": EnumChoices(enum_classes)}

    choices = _get_literal_choices(annotation)
    if choices is None:
        return {}

    choice_types = {type(choice) for choice in choices}
    if choice_types == {str}:
        return {"choices": choices}
    if choice_types in ({int}, {float}):
        return {"choices": choices, "type": choice_types.pop()}

    return {}


def _is_optional_bool(annotation: object) -> bool:
    """Whether an annotation is ``bool | None`` (or ``Optional[bool]``)."""
    return _is_union(get_origin(annotation)) and set(get_args(annotation)) == {
        bool,
        NoneType,
    }


def _is_dict(annotation: object) -> bool:
    """Whether an annotation is a ``dict`` (or ``Mapping``), alone or in a union with ``None``."""
    if annotation in (dict, Mapping) or get_origin(annotation) in (dict, Mapping):
        return True
    if _is_union(get_origin(annotation)):
        args = [arg for arg in get_args(annotation) if arg is not NoneType]
        return len(args) == 1 and _is_dict(args[0])
    return False


def _join_prefix(prefix: str | None, name: str) -> str:
    """Join a prefix and an attribute name into an argparse ``dest``."""
    return f"{prefix.replace('-', '_')}_{name}" if prefix else name


def _iterable_nargs(name: str, field_type: object, field_args: tuple[Any, ...]) -> str | int:
    """
    Give the argparse ``nargs`` of a ``list``, ``tuple`` or ``set`` field.

    Args:
        name (str): Attribute name.
        field_type (object): The origin of the field's annotation.
        field_args (tuple[Any, ...]): The arguments of the field's annotation.

    Raises:
        ValueError: If `nargs` can't be determined.

    Returns:
        str | int: ``"+"``, or the length of a fixed length tuple.

    """
    nargs: str | int = "+"

    # If the field is a tuple, and the Ellipsis is not present
    # We can assume that the nargs is the length of the tuple
    if field_type is tuple and Ellipsis not in field_args:
        nargs = len(field_args)

    # Now we handle unions, but do the same check as above
    elif _is_union(field_type) and Ellipsis not in field_args:
        for arg in field_args:
            args = get_args(arg)
            if get_origin(arg) is tuple and Ellipsis not in args:
                nargs = len(args)

    if nargs == 0:
        msg = f"Unable to determine nargs for {name=}, got {nargs=}"
        raise ValueError(msg)
    return nargs


def _create_argparse_options(
    name: str,
    field: FieldInfo,
    *,
    prefix: str | None = None,
) -> tuple[str, dict[str, Any]]:
    """
    Convert a pydantic Field into ``dict`` to splat into ArgumentParser.add_argument.

    ``Literal`` and ``Enum`` annotations (including those inside containers or unions
    with ``None``) set the argparse ``choices``. ``bool`` fields become a pair of
    flags, ``--name`` and ``--no-name``, whatever their default (see
    ``BooleanFlagPair``), and so do ``bool | None`` fields with a default (see
    ``OptionalBooleanFlagPair``). ``dict`` fields take ``key=value`` pairs.

    Args:
        name (str): Attribute name.
        field (FieldInfo): Attribute information.
        prefix (str | None, optional): Prefix for the argument's flag and ``dest``,
            so ``prefix="imaging"`` gives ``--imaging-name``. Defaults to None.

    Raises:
        ValueError: If `nargs` can't be determined.

    Returns:
        tuple[str, dict[str, Any]]: Argparse options

    """
    dest = _join_prefix(prefix, name)
    flag = "--" + dest.replace("_", "-")
    field_name = dest if field.is_required() else flag

    field_type = get_origin(field.annotation)
    field_args = get_args(field.annotation)
    iterable_types = (list, tuple, set)

    options = {"action": "store", "help": field.description, "default": field.default}

    if field.annotation is bool:
        # A flag can not be positional, so a required bool must be given as
        # one of the pair
        field_name = flag
        options["action"] = BooleanFlagPair
        if field.is_required():
            options["required"] = True
            del options["default"]

    # A required ``bool | None`` stays positional, as it always has been
    elif _is_optional_bool(field.annotation) and not field.is_required():
        options["action"] = OptionalBooleanFlagPair

    # if field_type is in (list, tuple, set) OR if (list, tuple, set) | Any
    elif field_type in iterable_types or (
        _is_union(field_type) and any(get_origin(p) in iterable_types for p in field_args)
    ):
        options["nargs"] = _iterable_nargs(name, field_type, field_args)

    elif _is_dict(field.annotation):
        options["action"] = KeyValuePairs
        options["nargs"] = "+"
        options["metavar"] = "KEY=VALUE"

    options.update(_create_choices_options(field.annotation))

    # argparse works out the same dest from the flag without a prefix, and a
    # positional argument can not be given one
    if prefix and field_name.startswith("--"):
        options["dest"] = dest

    return field_name, options


def _field_default(field: FieldInfo) -> Any:  # noqa: ANN401
    """
    Give the default of a field, calling its default factory if it has one.

    Returns:
        Any: The default, or ``PydanticUndefined`` if there is none or the factory fails.

    """
    if field.default_factory is None:
        return field.default
    try:
        return field.get_default(call_default_factory=True)
    except Exception:  # noqa: BLE001
        return PydanticUndefined


def _help_with_default(
    help_text: str | None,
    field: FieldInfo,
    options: dict[str, Any],
) -> str | None:
    """
    Add the default value to an argument's help text.

    The ``%(default)s`` placeholder is used where possible. Its presence stops
    ``argparse.ArgumentDefaultsHelpFormatter`` from adding the default a second
    time. Where the text is written out instead (``Enum`` members, which show
    their value, and default factories), an empty ``%(default).0s`` does the same.

    Args:
        help_text (str | None): The argument's help text.
        field (FieldInfo): Attribute information.
        options (dict[str, Any]): The argparse options for the argument.

    Returns:
        str | None: The help text, with the default added where it has one.

    """
    if "default" not in options or field.is_required():
        return help_text
    if help_text is not None and "%(default)" in help_text:
        return help_text

    default = options["default"]
    if default is PydanticUndefined:
        default = _field_default(field)
        if default is PydanticUndefined:
            return help_text
        shown = str(default)
    elif isinstance(default, Enum):
        shown = str(default.value)
    else:
        shown = None

    if shown is None:
        default_text = "(default: %(default)s)"
    else:
        default_text = "(default: " + shown.replace("%", "%%") + ")%(default).0s"
    return f"{help_text} {default_text}" if help_text else default_text


@dataclass
class _ParserArgument:
    """One argument that a field adds to a parser."""

    dest: str
    """Attribute of the parsed namespace that holds the value"""
    field_name: str
    """Name or flag given to ``add_argument``"""
    options: dict[str, Any]
    """Keyword arguments given to ``add_argument``"""
    field: FieldInfo
    """The field the argument is for"""
    path: tuple[str, ...]
    """Attribute names leading from the options class to the field"""


def _nested_model(field: FieldInfo) -> type[BaseModel] | None:
    """
    Give the pydantic model of a field to expand into its own arguments.

    A field is expanded when its annotation is a pydantic model and its default,
    if it has one, is an instance of that model.

    Returns:
        type[BaseModel] | None: The model, or ``None`` if the field is not expanded.

    """
    annotation = field.annotation
    if not (isinstance(annotation, type) and issubclass(annotation, BaseModel)):
        return None
    if not field.is_required() and not isinstance(_field_default(field), annotation):
        return None
    return annotation


def _with_default(field: FieldInfo, default: Any) -> FieldInfo:  # noqa: ANN401
    """Copy a field, with a new default."""
    new_field = copy.copy(field)
    new_field.default = default
    new_field.default_factory = None
    return new_field


def _model_arguments(
    model: type[BaseModel],
    prefix: str | None,
    defaults: BaseModel | None = None,
    path: tuple[str, ...] = (),
) -> list[_ParserArgument]:
    """
    Give the arguments that the fields of a model add to a parser.

    A field holding another pydantic model is expanded into an argument for each
    of that model's fields, prefixed with the field's name (``--inner-x``). If
    that would clash with another argument, or fails, the field is added as a
    single argument instead, as it was before nested models were expanded.

    Args:
        model (type[BaseModel]): The model to add.
        prefix (str | None): Prefix for each argument's flag and ``dest``.
        defaults (BaseModel | None, optional): Instance to take defaults from,
            in place of the model's own. Defaults to None.
        path (tuple[str, ...], optional): Attribute names leading to the model. Defaults to ().

    Returns:
        list[_ParserArgument]: The arguments, in field order.

    """
    reserved = {_join_prefix(prefix, name) for name in model.model_fields}
    arguments: list[_ParserArgument] = []
    for name, model_field in model.model_fields.items():
        field = model_field
        if defaults is not None:
            field = _with_default(field, getattr(defaults, name))

        nested = _nested_model(field)
        if nested is not None:
            nested_defaults = None if field.is_required() else _field_default(field)
            try:
                nested_arguments = _model_arguments(
                    nested,
                    prefix=_join_prefix(prefix, name),
                    defaults=nested_defaults,
                    path=(*path, name),
                )
            except Exception:  # noqa: BLE001
                logger.debug(f"Unable to expand {name=} into its own arguments")
            else:
                used = reserved | {argument.dest for argument in arguments}
                if not used & {argument.dest for argument in nested_arguments}:
                    arguments.extend(nested_arguments)
                    continue
                logger.debug(f"Expanding {name=} would clash with another argument")

        field_name, options = _create_argparse_options(name=name, field=field, prefix=prefix)
        arguments.append(
            _ParserArgument(
                dest=_join_prefix(prefix, name),
                field_name=field_name,
                options=options,
                field=field,
                path=(*path, name),
            )
        )
    return arguments


def _check_options_class(options_class: object) -> None:
    """Raise ``OptionsTypeError`` if the options class is not a pydantic model."""
    if not (isinstance(options_class, type) and issubclass(options_class, BaseModel)):
        msg = f"{options_class=} is not a pydantic BaseModel"
        raise OptionsTypeError(msg)


def add_options_to_parser(
    parser: ArgumentParser,
    options_class: type[BaseOptions],
    description: str | None = None,
    prefix: str | None = None,
) -> ArgumentParser:
    """
    Add options to a parser.

    Given an established argument parser and a class derived
    from a ``pydantic.BaseModel``, populate the argument parser
    with the model properties.

    A field holding another pydantic model is expanded into an argument for each
    of its fields, prefixed with the field's name (``--inner-x``).

    Args:
        parser (ArgumentParser): Parser that arguments will be added to
        options_class (type[BaseModel]): A ``Options`` style class derived from
        ``BaseOptions``
        description (str | None, optional): parser description. Defaults to None.
        prefix (str | None, optional): Prefix for every argument, so several options
            classes with the same field names can share a parser. With
            ``prefix="imaging"`` the field ``name`` is given as ``--imaging-name``.
            Pass the same prefix to ``create_options_from_parser``. Defaults to None.

    Raises:
        OptionsTypeError: If ``options_class`` is not a pydantic model.
        ValueError: If an argument can not be added to the parser.

    Returns:
        ArgumentParser: Updated argument parser

    """
    _check_options_class(options_class)

    group = parser.add_argument_group(
        title=f"Inputs for {options_class.__name__}",
        description=description,
    )

    for argument in _model_arguments(options_class, prefix=prefix):
        field_name, options = argument.field_name, argument.options
        options["help"] = _help_with_default(options.get("help"), argument.field, options)
        try:
            group.add_argument(field_name, **options)
        except Exception as e:
            msg = f"{field_name=} {options=}"
            raise ValueError(msg) from e

    return parser


U = TypeVar("U", bound=BaseOptions)


def _values_from_args(
    args: Mapping[str, Any],
    model: type[BaseModel],
    prefix: str | None,
) -> dict[str, Any]:
    """
    Collect the values for a model's fields from parsed arguments.

    A nested model is gathered from its prefixed arguments (``inner_x``) when
    the arguments do not hold the whole model under its own name (``inner``).

    Returns:
        dict[str, Any]: The value of each field.

    Raises:
        KeyError: If the arguments hold no value for a field.

    """
    values = {}
    for name, field in model.model_fields.items():
        key = _join_prefix(prefix, name)
        nested = _nested_model(field)
        if key not in args and nested is not None:
            values[name] = _values_from_args(args, nested, prefix=key)
        else:
            values[name] = args[key]
    return values


def create_options_from_parser(
    parser_namespace: Namespace,
    options_class: type[U],
    prefix: str | None = None,
) -> U:
    """
    Create options class from an argparse parser.

    Given a ``BaseOptions`` derived class, extract the corresponding
    arguments from an ``argparse.Namespace``. These options correspond to
    ones generated by ``add_options_to_parser``.

    Args:
        parser_namespace (Namespace): The argument parser corresponding to those in the
        ``BaseOptions`` class
        options_class (U): A ``BaseOptions`` derived class
        prefix (str | None, optional): The prefix given to ``add_options_to_parser``.
            Defaults to None.

    Raises:
        OptionsTypeError: If ``options_class`` is not a pydantic model.

    Returns:
        U: An populated options class with arguments drawn from CLI argument parser

    """
    _check_options_class(options_class)

    args = vars(parser_namespace) if not isinstance(parser_namespace, dict) else parser_namespace

    return options_class(**_values_from_args(args, options_class, prefix=prefix))


def _enum_value(value: Any) -> Any:  # noqa: ANN401
    """Give the value of an ``Enum`` member, and any other value unchanged."""
    return value.value if isinstance(value, Enum) else value


def _value_to_text(value: Any, name: str) -> str:  # noqa: ANN401
    """
    Give the command line text for a single value given on its own.

    Raises:
        ValueError: If argparse would read the text as a flag.

    """
    text = str(value.value) if isinstance(value, Enum) else str(value)
    # The same pattern argparse uses to tell a negative number from a flag
    if text.startswith("-") and not re.match(r"^-\d+$|^-\d*\.\d+$", text):
        msg = f"{text!r} for {name!r} starts with '-', so can not be given on the command line"
        raise ValueError(msg)
    return text


def _iter_cli_args(argument: _ParserArgument, value: Any) -> Iterator[str]:  # noqa: ANN401, C901, PLR0912
    """
    Give the command line arguments that set one argument to a value.

    Raises:
        ValueError: If the value can not be given on the command line.

    """
    action = argument.options["action"]
    field_name = argument.field_name
    default = _field_default(argument.field)
    unsupported = f"{value!r} for {argument.dest!r} can not be given on the command line"

    if action is BooleanFlagPair or action is OptionalBooleanFlagPair:
        if value is None:
            if default is None:
                return
            raise ValueError(unsupported)
        if not isinstance(value, bool):
            raise ValueError(unsupported)
        yield field_name if value else _negated_flag(field_name)
        return

    positional = not field_name.startswith("--")
    if "nargs" in argument.options:
        if action is KeyValuePairs:
            if value is not None and not isinstance(value, Mapping):
                raise ValueError(unsupported)
            items = [
                _value_to_text(f"{key}={_enum_value(val)}", argument.dest)
                for key, val in (value or {}).items()
            ]
        else:
            items = (
                None if value is None else [_value_to_text(item, argument.dest) for item in value]
            )

        # nargs="+" or a fixed number needs at least one value, so an empty or
        # None value is only given by leaving out the default
        if not items:
            if not positional and value == default:
                return
            raise ValueError(unsupported)
        if not positional:
            yield field_name
        yield from items
        return

    if value is None:
        if not positional and default is None:
            return
        raise ValueError(unsupported)
    if positional:
        yield _value_to_text(value, argument.dest)
        return
    # ``--name=value`` keeps a value that starts with ``-`` from being read as a flag
    yield f"{field_name}={_enum_value(value)}"


def options_to_cli_args(options: BaseModel, prefix: str | None = None) -> list[str]:
    """
    Turn options into the command line arguments that recreate them.

    This is the reverse of ``add_options_to_parser`` and
    ``create_options_from_parser``: parsing the arguments with a parser
    made by ``add_options_to_parser`` gives back equal options. Positional
    arguments come first, then flags. Every field is given, apart from ``None``
    values and empty containers that match their default.

    Args:
        options (BaseModel): The options to convert, from a class derived from ``BaseOptions``.
        prefix (str | None, optional): The prefix given to ``add_options_to_parser``.
            Defaults to None.

    Raises:
        OptionsTypeError: If ``options`` is not a pydantic model.
        ValueError: If a value can not be given on the command line, e.g. an empty
            list for a field whose default is not empty.

    Returns:
        list[str]: The command line arguments.

    """
    if not isinstance(options, BaseModel):
        msg = f"{options=} is not a pydantic BaseModel"
        raise OptionsTypeError(msg)

    positionals: list[str] = []
    flags: list[str] = []
    for argument in _model_arguments(type(options), prefix=prefix):
        value: Any = options
        for name in argument.path:
            value = getattr(value, name)
        cli_args = list(_iter_cli_args(argument, value))
        if argument.field_name.startswith("--"):
            flags.extend(cli_args)
        else:
            positionals.extend(cli_args)
    return positionals + flags
