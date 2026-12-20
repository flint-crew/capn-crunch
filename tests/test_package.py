from __future__ import annotations

from argparse import (
    ArgumentDefaultsHelpFormatter,
    ArgumentParser,
    BooleanOptionalAction,
    HelpFormatter,
)
from enum import Enum, Flag, IntEnum, StrEnum
from pathlib import Path
from typing import Literal, Optional

import pytest
from pydantic import Field
from pydantic.fields import FieldInfo

from capn_crunch import (
    BaseOptions,
    OptionsTypeError,
    add_options_to_parser,
    create_options_from_parser,
    options_to_cli_args,
)
from capn_crunch import core
from capn_crunch.core import BooleanFlagPair, _create_argparse_options


@pytest.fixture(autouse=True)
def _plain_help_text(monkeypatch: pytest.MonkeyPatch) -> None:
    """Python 3.14's argparse colours help when FORCE_COLOR is set, as in CI.
    NO_COLOR takes precedence, so help text compares as plain text."""
    monkeypatch.setenv("NO_COLOR", "1")


class ShipOptions(BaseOptions):
    ship: str = "Black Pearl"


class CrewOptions(BaseOptions):
    cube_products: list[Literal["dirty", "clean", "model"]] = []
    """Which cubes to write"""
    mode: Literal["fast", "slow"] = "fast"
    """The sailing mode"""
    level: Literal[1, 2, 3] = 1
    """The crew level"""


def test_options():
    ship_options = ShipOptions()
    ship_options.with_options(ship="Interceptor")


def test_parser():
    parser = ArgumentParser()
    ship_parser = add_options_to_parser(parser=parser, options_class=ShipOptions)
    args = ship_parser.parse_args([])

    assert args.ship == "Black Pearl"


def test_fieldinfo_to_argparse_options():
    """The pydantic ``FieldInfo`` object is used to generate the options that would be
    splat into an ArgumentParser.add_argument method. Ensure the expected mappings from
    types to argument options make sense"""
    field = FieldInfo(default=1, annotation=int, description="An example description")
    field_name, field_options = _create_argparse_options(name="jack_sparrow", field=field)
    assert field_name == "--jack-sparrow"
    assert field_options["action"] == "store"
    assert field_options["default"] == 1
    assert field_options["help"] == "An example description"

    field = FieldInfo(annotation=int, description="An example description")
    field_name, field_options = _create_argparse_options(name="jack_sparrow", field=field)
    assert field_name == "jack_sparrow"
    assert field_options["action"] == "store"
    assert field_options["help"] == "An example description"

    field = FieldInfo(
        default=[1, 2, 3, 4], annotation=list[int], description="An example description"
    )
    field_name, field_options = _create_argparse_options(name="jack_sparrow", field=field)
    assert field_name == "--jack-sparrow"
    assert field_options["action"] == "store"
    assert field_options["default"] == [1, 2, 3, 4]
    assert field_options["help"] == "An example description"
    assert field_options["nargs"] == "+"

    field = FieldInfo(
        default=("foo", "bar", 3),
        annotation=tuple[str, str, int],
    )
    field_name, field_options = _create_argparse_options(name="jack_sparrow", field=field)
    assert field_options["default"] == ("foo", "bar", 3)
    assert field_options["nargs"] == 3

    field = FieldInfo(
        default=("foo", "bar"),
        annotation=tuple[str, ...],
    )
    field_name, field_options = _create_argparse_options(name="jack_sparrow", field=field)
    assert field_options["default"] == (
        "foo",
        "bar",
    )
    assert field_options["nargs"] == "+"

    field = FieldInfo(
        default=None,
        annotation=tuple[str, str] | None,
    )
    field_name, field_options = _create_argparse_options(name="jack_sparrow", field=field)
    assert field_options["default"] == None  # noqa E711
    assert field_options["nargs"] == 2


def test_optional_container_nargs():
    """Containers in a union with ``None`` should keep the right nargs"""
    field = FieldInfo(default=None, annotation=list[int] | None)
    _, field_options = _create_argparse_options(name="jack_sparrow", field=field)
    assert field_options["nargs"] == "+"

    field = FieldInfo(default=None, annotation=set[str] | None)
    _, field_options = _create_argparse_options(name="jack_sparrow", field=field)
    assert field_options["nargs"] == "+"

    field = FieldInfo(default=None, annotation=Optional[tuple[str, str]])
    _, field_options = _create_argparse_options(name="jack_sparrow", field=field)
    assert field_options["nargs"] == 2


def test_literal_choices_argparse_options():
    """``Literal`` annotations should set the argparse choices"""
    field = FieldInfo(default="a", annotation=Literal["a", "b"])
    _, field_options = _create_argparse_options(name="jack_sparrow", field=field)
    assert field_options["choices"] == ("a", "b")
    assert "nargs" not in field_options
    assert "type" not in field_options

    field = FieldInfo(default=[], annotation=list[Literal["dirty", "clean", "model"]])
    _, field_options = _create_argparse_options(name="jack_sparrow", field=field)
    assert field_options["choices"] == ("dirty", "clean", "model")
    assert field_options["nargs"] == "+"

    field = FieldInfo(default=("x",), annotation=tuple[Literal["x", "y"], ...])
    _, field_options = _create_argparse_options(name="jack_sparrow", field=field)
    assert field_options["choices"] == ("x", "y")
    assert field_options["nargs"] == "+"

    field = FieldInfo(default=None, annotation=Literal["a", "b"] | None)
    _, field_options = _create_argparse_options(name="jack_sparrow", field=field)
    assert field_options["choices"] == ("a", "b")
    assert "nargs" not in field_options

    field = FieldInfo(default=None, annotation=list[Literal["dirty", "clean"]] | None)
    _, field_options = _create_argparse_options(name="jack_sparrow", field=field)
    assert field_options["choices"] == ("dirty", "clean")
    assert field_options["nargs"] == "+"

    field = FieldInfo(default="a", annotation=Literal["a"] | Literal["b", "a"])
    _, field_options = _create_argparse_options(name="jack_sparrow", field=field)
    assert field_options["choices"] == ("a", "b")

    field = FieldInfo(default=1, annotation=Literal[1, 2, 3])
    _, field_options = _create_argparse_options(name="jack_sparrow", field=field)
    assert field_options["choices"] == (1, 2, 3)
    assert field_options["type"] is int

    # Literals that argparse can not convert to are left to pydantic
    for annotation in (Literal[True, False], Literal["auto", 1], Literal["a"] | int):
        field = FieldInfo(default="a", annotation=annotation)
        _, field_options = _create_argparse_options(name="jack_sparrow", field=field)
        assert "choices" not in field_options
        assert "type" not in field_options


def test_parser_literal_choices():
    """Choices should be enforced by the parser and survive conversion to options"""
    parser = add_options_to_parser(parser=ArgumentParser(), options_class=CrewOptions)

    help_text = parser.format_help()
    assert "{dirty,clean,model}" in help_text
    assert "{fast,slow}" in help_text

    args = parser.parse_args(["--cube-products", "dirty", "clean", "--level", "2"])
    crew_options = create_options_from_parser(args, CrewOptions)
    assert crew_options.cube_products == ["dirty", "clean"]
    assert crew_options.mode == "fast"
    assert crew_options.level == 2

    with pytest.raises(SystemExit):
        parser.parse_args(["--cube-products", "dirty", "bad"])

    with pytest.raises(SystemExit):
        parser.parse_args(["--level", "4"])


class SailOptions(BaseOptions):
    hoist: bool = False
    """Hoist the sails"""
    anchor: bool = True
    """Drop the anchor"""


class ReefOptions(BaseOptions):
    no_reef: bool = False
    """Avoid the reef"""


class MutinyOptions(BaseOptions):
    mutiny: bool
    """Whether the crew mutinies"""


def test_bool_argparse_options():
    field = FieldInfo(default=True, annotation=bool, description="Drop the anchor")
    field_name, field_options = _create_argparse_options(name="drop_anchor", field=field)
    assert field_name == "--drop-anchor"
    assert field_options["action"] is BooleanFlagPair
    assert field_options["default"] is True


def test_parser_bool_flags():
    """Every bool is a --name / --no-name pair, whatever its default"""
    parser = add_options_to_parser(parser=ArgumentParser(), options_class=SailOptions)

    options = create_options_from_parser(parser.parse_args([]), SailOptions)
    assert options.hoist is False
    assert options.anchor is True

    args = parser.parse_args(["--hoist", "--no-anchor"])
    options = create_options_from_parser(args, SailOptions)
    assert options.hoist is True
    assert options.anchor is False

    args = parser.parse_args(["--no-hoist", "--anchor"])
    options = create_options_from_parser(args, SailOptions)
    assert options.hoist is False
    assert options.anchor is True


def test_parser_required_bool():
    parser = add_options_to_parser(parser=ArgumentParser(), options_class=MutinyOptions)

    assert parser.parse_args(["--mutiny"]).mutiny is True
    assert parser.parse_args(["--no-mutiny"]).mutiny is False
    with pytest.raises(SystemExit):
        parser.parse_args([])


def test_parser_bool_named_no():
    """A bool named no_* pairs --no-name with --name, not --no-no-name"""
    parser = add_options_to_parser(parser=ArgumentParser(), options_class=ReefOptions)

    assert parser.parse_args([]).no_reef is False
    assert parser.parse_args(["--no-reef"]).no_reef is True
    assert parser.parse_args(["--reef"]).no_reef is False
    with pytest.raises(SystemExit):
        parser.parse_args(["--no-no-reef"])
    assert "[--no-reef | --reef]" in parser.format_usage()


def test_bool_flags_are_boolean_optional_actions():
    """Tools such as configargparse recognise BooleanOptionalAction and expect
    each flag to be followed by its negation"""
    parser = add_options_to_parser(parser=ArgumentParser(), options_class=ReefOptions)
    (action,) = [a for a in parser._actions if a.dest == "no_reef"]

    assert isinstance(action, BooleanOptionalAction)
    assert action.option_strings == ["--no-reef", "--reef"]


# Prefixes (#11)


class ImagingOptions(BaseOptions):
    verbose: bool = False
    """Talk more"""
    size: int = 1024
    """Image size"""


class CleanOptions(BaseOptions):
    verbose: bool = True
    """Talk more"""
    size: int = 8
    """Clean box size"""


class TargetOptions(BaseOptions):
    target: str
    """Required target"""


def test_prefix_shares_field_names():
    parser = ArgumentParser()
    add_options_to_parser(parser, ImagingOptions, prefix="imaging")
    add_options_to_parser(parser, CleanOptions, prefix="clean")

    args = parser.parse_args(["--imaging-verbose", "--clean-size", "16", "--no-clean-verbose"])
    imaging = create_options_from_parser(args, ImagingOptions, prefix="imaging")
    clean = create_options_from_parser(args, CleanOptions, prefix="clean")
    assert imaging == ImagingOptions(verbose=True, size=1024)
    assert clean == CleanOptions(verbose=False, size=16)
    assert args.imaging_size == 1024


def test_prefix_with_dashes_and_positional():
    parser = add_options_to_parser(ArgumentParser(), TargetOptions, prefix="my-step")
    args = parser.parse_args(["sea"])
    assert args.my_step_target == "sea"
    assert create_options_from_parser(args, TargetOptions, prefix="my-step").target == "sea"


def test_no_prefix_is_unchanged():
    field = FieldInfo(default=1, annotation=int)
    assert _create_argparse_options(name="jack_sparrow", field=field) == _create_argparse_options(
        name="jack_sparrow", field=field, prefix=None
    )
    assert "dest" not in _create_argparse_options(name="jack_sparrow", field=field)[1]


# Nested models (#12)


class CannonOptions(BaseOptions):
    count: int = 10
    """Number of cannons"""
    loaded: bool = False
    """Whether they are loaded"""


class GalleonOptions(BaseOptions):
    name: str = "Black Pearl"
    cannons: CannonOptions = CannonOptions(count=32)
    """The galleon's cannons"""
    spare: CannonOptions | None = None


class FleetOptions(BaseOptions):
    flagship: GalleonOptions = GalleonOptions()


class RequiredCannonsOptions(BaseOptions):
    cannons: CannonOptions


class ClashingOptions(BaseOptions):
    cannons: CannonOptions = CannonOptions()
    cannons_count: int = 1


def test_nested_options():
    parser = add_options_to_parser(ArgumentParser(), GalleonOptions)

    options = create_options_from_parser(parser.parse_args([]), GalleonOptions)
    # The default comes from the field's default, not the nested class
    assert options == GalleonOptions()
    assert options.cannons.count == 32

    args = parser.parse_args(["--cannons-count", "40", "--cannons-loaded"])
    options = create_options_from_parser(args, GalleonOptions)
    assert options.cannons == CannonOptions(count=40, loaded=True)
    assert "Number of cannons (default: 32)" in parser.format_help()


def test_nested_options_deeper_and_prefixed():
    parser = add_options_to_parser(ArgumentParser(), FleetOptions, prefix="fleet")
    args = parser.parse_args(["--fleet-flagship-cannons-count", "2"])
    options = create_options_from_parser(args, FleetOptions, prefix="fleet")
    assert options.flagship.cannons.count == 2
    assert options.flagship.name == "Black Pearl"


def test_nested_options_required():
    parser = add_options_to_parser(ArgumentParser(), RequiredCannonsOptions)
    args = parser.parse_args(["--cannons-count", "3"])
    options = create_options_from_parser(args, RequiredCannonsOptions)
    assert options.cannons == CannonOptions(count=3)


def test_nested_options_left_as_before():
    """Unions with None, and expansions that would clash, stay a single argument"""
    parser = add_options_to_parser(ArgumentParser(), GalleonOptions)
    assert parser.parse_args([]).spare is None

    parser = add_options_to_parser(ArgumentParser(), ClashingOptions)
    args = parser.parse_args([])
    assert args.cannons == CannonOptions()
    assert create_options_from_parser(args, ClashingOptions) == ClashingOptions()


def test_nested_options_from_whole_value():
    """A namespace holding the whole nested model under its name still works"""
    cannons = CannonOptions(count=5)
    options = create_options_from_parser(
        {"name": "Interceptor", "cannons": cannons, "spare": None}, GalleonOptions
    )
    assert options.cannons == cannons


# bool | None (#13)


class LanternOptions(BaseOptions):
    lit: bool | None = None
    """Light the lantern"""
    hung: Optional[bool] = True
    """Hang the lantern"""


def test_optional_bool_flags():
    parser = add_options_to_parser(ArgumentParser(), LanternOptions)

    def parse(*argv):
        return create_options_from_parser(parser.parse_args(argv), LanternOptions)

    assert parse().lit is None
    assert parse().hung is True
    assert parse("--lit").lit is True
    assert parse("--no-lit").lit is False
    assert parse("--no-hung").hung is False
    # Values given as before still work
    assert parse("--lit", "true").lit is True
    assert parse("--lit", "false").lit is False
    assert parse("--lit=no").lit is False

    with pytest.raises(SystemExit):
        parser.parse_args(["--no-lit", "true"])

    (action,) = [a for a in parser._actions if a.dest == "lit"]
    assert isinstance(action, BooleanOptionalAction)


# Enum choices (#14)


class Colour(Enum):
    RED = "red"
    BLUE = "blue"


class Speed(StrEnum):
    FAST = "fast"
    SLOW = "slow"


class Size(IntEnum):
    SMALL = 1
    LARGE = 2


class Permission(Flag):
    READ = 1
    WRITE = 2


class Wind(Enum):
    NORTH = "north"
    SOUTH = "south"

    @classmethod
    def _missing_(cls, value):
        return cls.__members__.get(str(value).upper())


class FlagOptions(BaseOptions):
    colour: Colour = Colour.RED
    """Sail colour"""
    speed: Speed = Speed.FAST
    size: Size = Size.SMALL
    colours: list[Colour] = []
    maybe_size: Size | None = None
    permission: Permission = Permission.READ
    wind: Wind = Wind.NORTH


def test_enum_choices():
    parser = add_options_to_parser(ArgumentParser(), FlagOptions)
    help_text = parser.format_help()
    assert "{red,blue}" in help_text
    assert "{fast,slow}" in help_text
    assert "{1,2}" in help_text
    assert "{north,south}" in help_text

    def parse(*argv):
        return create_options_from_parser(parser.parse_args(argv), FlagOptions)

    assert parse("--colour", "blue").colour is Colour.BLUE
    assert parse("--speed", "slow").speed is Speed.SLOW
    assert parse("--size", "2").size is Size.LARGE
    assert parse("--colours", "red", "blue").colours == [Colour.RED, Colour.BLUE]
    assert parse("--maybe-size", "1").maybe_size is Size.SMALL
    # Flag enums are left to pydantic, as their members are not the only values
    assert parser.parse_args(["--permission", "3"]).permission == "3"

    # Anything pydantic accepts is still accepted, and passed on unchanged
    assert parser.parse_args(["--size", "2.0"]).size == "2.0"
    assert parse("--size", "2.0").size is Size.LARGE
    assert parse("--wind", "SOUTH").wind is Wind.SOUTH

    for argv in (["--colour", "green"], ["--size", "3"], ["--colours", "red", "pink"]):
        with pytest.raises(SystemExit):
            parser.parse_args(argv)


def test_enum_choices_unrestricted():
    for annotation in (Permission, Colour | int, Literal[Colour.RED]):
        field = FieldInfo(default=None, annotation=annotation)
        _, field_options = _create_argparse_options(name="jack_sparrow", field=field)
        assert "choices" not in field_options


# Defaults in help (#15)


class HelpOptions(BaseOptions):
    count: int = 5
    """Number of things"""
    no_docstring: str = "plain"
    percent: str = "50%"
    """A percentage"""
    colour: Colour = Colour.BLUE
    items: list[int] = Field(default_factory=lambda: [1, 2])
    own: int = 3
    """Own default %(default)s here"""
    flag: bool = True
    """A flag"""
    target: str
    """Required, no default"""


def _option_help(help_text, flag):
    lines = help_text.splitlines()
    # The argument's own help comes after any mention in the usage lines
    index = [i for i, line in enumerate(lines) if line.split()[:1] in ([flag], [flag + ","])][-1]
    text = lines[index]
    for line in lines[index + 1 :]:
        if line.strip().startswith("-") or not line.startswith(" " * 6):
            break
        text += " " + line.strip()
    return " ".join(text.split())


@pytest.mark.parametrize("formatter_class", [HelpFormatter, ArgumentDefaultsHelpFormatter])
def test_help_shows_defaults(formatter_class):
    parser = ArgumentParser(formatter_class=formatter_class)
    add_options_to_parser(parser, HelpOptions)
    help_text = parser.format_help()

    assert _option_help(help_text, "--count").endswith("Number of things (default: 5)")
    assert _option_help(help_text, "--no-docstring").endswith("(default: plain)")
    assert _option_help(help_text, "--percent").endswith("A percentage (default: 50%)")
    assert _option_help(help_text, "--colour").endswith("(default: blue)")
    assert _option_help(help_text, "--items").endswith("(default: [1, 2])")
    assert _option_help(help_text, "--own").endswith("Own default 3 here")
    assert _option_help(help_text, "--flag").endswith("A flag (default: True)")
    assert _option_help(help_text, "target").endswith("Required, no default")
    # The defaults formatter does not add a second default
    assert help_text.count("(default:") == 6


def test_help_unchanged_in_argparse_options():
    field = FieldInfo(default=1, annotation=int, description="An example description")
    _, field_options = _create_argparse_options(name="jack_sparrow", field=field)
    assert field_options["help"] == "An example description"


# dict fields (#16)


class ChartOptions(BaseOptions):
    depths: dict[str, int] = {}
    """Depth of each bay"""
    notes: dict[str, str] | None = None
    """Notes"""


def test_dict_fields():
    parser = add_options_to_parser(ArgumentParser(), ChartOptions)

    options = create_options_from_parser(parser.parse_args([]), ChartOptions)
    assert options == ChartOptions()

    args = parser.parse_args(["--depths", "north=10", "south=20", "--notes", "eq=a=b"])
    options = create_options_from_parser(args, ChartOptions)
    assert options.depths == {"north": 10, "south": 20}
    assert options.notes == {"eq": "a=b"}

    with pytest.raises(SystemExit):
        parser.parse_args(["--depths", "north"])
    assert "KEY=VALUE" in parser.format_help()


# options_to_cli_args (#17)


class VoyageOptions(BaseOptions):
    destination: str
    """Where to"""
    stops: list[str]
    """Ports on the way"""
    crew: int = 10
    heading: float = -45.5
    """Negative headings must survive"""
    path: Path = Path("charts/sea")
    tags: list[str] = []
    pair: tuple[int, int] = (1, 2)
    fast: bool = False
    no_sleep: bool = True
    lit: bool | None = None
    mode: Literal["calm", "storm"] = "calm"
    colour: Colour = Colour.RED
    speeds: list[Speed] = [Speed.FAST]
    depths: dict[str, int] = {}
    cannons: CannonOptions = CannonOptions()
    maybe: int | None = None


@pytest.mark.parametrize(
    "options",
    [
        VoyageOptions(destination="Tortuga", stops=["Nassau"]),
        VoyageOptions(
            destination="Port Royal",
            stops=["a", "b"],
            crew=-3,
            heading=12.25,
            path=Path("/tmp/x y"),
            tags=["t1"],
            pair=(-1, 4),
            fast=True,
            no_sleep=False,
            lit=False,
            mode="storm",
            colour=Colour.BLUE,
            speeds=[Speed.SLOW, Speed.FAST],
            depths={"bay": 3},
            cannons=CannonOptions(count=1, loaded=True),
            maybe=0,
        ),
    ],
)
@pytest.mark.parametrize("prefix", [None, "voyage"])
def test_options_to_cli_args_round_trip(options, prefix):
    cli_args = options_to_cli_args(options, prefix=prefix)
    parser = add_options_to_parser(ArgumentParser(), VoyageOptions, prefix=prefix)
    assert (
        create_options_from_parser(parser.parse_args(cli_args), VoyageOptions, prefix=prefix)
        == options
    )


def test_options_to_cli_args_output():
    options = VoyageOptions(destination="Tortuga", stops=["Nassau"], lit=True, fast=True)
    cli_args = options_to_cli_args(options)
    assert cli_args[:2] == ["Tortuga", "Nassau"]
    assert "--crew=10" in cli_args
    assert "--lit" in cli_args
    assert "--fast" in cli_args
    assert "--no-sleep" in cli_args
    assert "--tags" not in cli_args
    assert "--maybe" not in " ".join(cli_args)
    assert "--cannons-count=10" in cli_args


def test_options_to_cli_args_unsupported():
    class EmptyNotDefault(BaseOptions):
        items: list[int] = [1]

    with pytest.raises(ValueError, match="can not be given"):
        options_to_cli_args(EmptyNotDefault(items=[]))

    class NoneNotDefault(BaseOptions):
        lit: bool | None = True

    with pytest.raises(ValueError, match="can not be given"):
        options_to_cli_args(NoneNotDefault(lit=None))

    class Dashed(BaseOptions):
        target: str
        names: list[str] = []

    with pytest.raises(ValueError, match="starts with '-'"):
        options_to_cli_args(Dashed(target="-x"))
    with pytest.raises(ValueError, match="starts with '-'"):
        options_to_cli_args(Dashed(target="x", names=["-y"]))
    # Negative numbers are read back as values
    assert options_to_cli_args(Dashed(target="-1", names=["-2.5"])) == ["-1", "--names", "-2.5"]

    with pytest.raises(OptionsTypeError):
        options_to_cli_args("not options")


# Cleanups (#18)


def test_options_type_error():
    for bad in (int, "not a class"):
        with pytest.raises(OptionsTypeError):
            add_options_to_parser(ArgumentParser(), bad)
        with pytest.raises(AssertionError):
            add_options_to_parser(ArgumentParser(), bad)
        with pytest.raises(TypeError):
            create_options_from_parser({}, bad)


def test_logger_name():
    assert core.logger.name == "capn_crunch.core"
