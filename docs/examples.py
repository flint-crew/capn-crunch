"""Options classes used as examples in the documentation."""

from __future__ import annotations

from enum import IntEnum
from typing import Literal

from pydantic_settings import BaseSettings, CliPositionalArg, SettingsConfigDict

from capn_crunch import BaseOptions


class ImagingOptions(BaseOptions):
    """Options for imaging a field."""

    target: str
    """Name of the field to image"""
    size: int = 1024
    """Image size in pixels"""
    weighting: Literal["natural", "uniform", "briggs"] = "briggs"
    """Visibility weighting"""
    clean: bool = True
    """Whether to clean the image"""
    channels: list[int] = []
    """Channels to image"""


class CleanOptions(BaseOptions):
    """Options for cleaning an image."""

    size: int = 8
    """Size of the clean box"""
    threshold: float = 3.0
    """Stop cleaning at this many sigma"""


class SailOptions(BaseOptions):
    """Options for the sails."""

    hoist: bool = False
    """Hoist the sails"""
    no_anchor: bool = False
    """Leave the anchor up"""


class LanternOptions(BaseOptions):
    """Options for the lantern."""

    lit: bool | None = None
    """Light the lantern"""


class ChartOptions(BaseOptions):
    """Options for charting a course."""

    ports: list[str] = []
    """Ports to visit"""
    position: tuple[float, float] = (0.0, 0.0)
    """Latitude and longitude"""


class Rank(IntEnum):
    """Ranks of the crew."""

    DECKHAND = 1
    BOSUN = 2
    CAPTAIN = 3


class CrewOptions(BaseOptions):
    """Options for a crew member."""

    rank: Rank = Rank.DECKHAND
    """Rank of the crew member"""
    duties: list[Literal["watch", "rigging", "galley"]] = []
    """Duties to take on"""


class DepthOptions(BaseOptions):
    """Options for sounding the depths."""

    depths: dict[str, int] = {}
    """Depth of each bay, in fathoms"""


class CannonOptions(BaseOptions):
    """Options for the cannons."""

    count: int = 10
    """Number of cannons"""
    loaded: bool = False
    """Whether the cannons are loaded"""


class GalleonOptions(BaseOptions):
    """Options for a galleon."""

    name: str = "Black Pearl"
    """Name of the ship"""
    cannons: CannonOptions = CannonOptions(count=32)
    """The ship's cannons"""


class VoyageOptions(BaseOptions):
    """Options for a voyage."""

    lit: bool | None = None
    """Light the lantern"""
    depths: dict[str, int] = {}
    """Depth of each bay, in fathoms"""
    cannons: CannonOptions = CannonOptions()
    """The ship's cannons"""


class ImagingSettings(BaseSettings):
    """The same options as ``ImagingOptions``, with pydantic-settings."""

    model_config = SettingsConfigDict(use_attribute_docstrings=True, cli_implicit_flags=True)

    target: CliPositionalArg[str]
    """Name of the field to image"""
    size: int = 1024
    """Image size in pixels"""
    weighting: Literal["natural", "uniform", "briggs"] = "briggs"
    """Visibility weighting"""
    clean: bool = True
    """Whether to clean the image"""
    channels: list[int] = []
    """Channels to image"""
