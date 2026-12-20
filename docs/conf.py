"""Sphinx configuration for capn-crunch."""

from __future__ import annotations

import os
from importlib.metadata import version as package_version

# Python 3.14's argparse colours help when FORCE_COLOR is set, as in CI. The
# notebook kernels inherit this, so help text in the docs stays plain.
os.environ["NO_COLOR"] = "1"

project = "capn-crunch"
author = "Alec Thomson"
copyright = "Alec Thomson"  # noqa: A001
release = package_version("capn-crunch")
version = release

extensions = [
    "myst_nb",
    "sphinx.ext.autodoc",
    "sphinx.ext.napoleon",
]

exclude_patterns = ["_build", "Thumbs.db", ".DS_Store", "jupyter_execute"]

# Run every notebook on each build, and fail the build if a cell raises
nb_execution_mode = "force"
nb_execution_raise_on_error = True
nb_execution_show_tb = True
nb_execution_timeout = 120

myst_enable_extensions = ["colon_fence"]

autodoc_member_order = "bysource"
autodoc_typehints = "description"
autodoc_default_options = {"members": True, "show-inheritance": True}
napoleon_google_docstring = True
napoleon_numpy_docstring = False

html_theme = "furo"
html_title = "capn-crunch"
