"""Smoke tests for the command line parser."""

import pytest

from furycube_g1 import __version__
from furycube_g1.cli import build_parser


def test_version_flag(capsys):
    with pytest.raises(SystemExit):
        build_parser().parse_args(["--version"])
    assert __version__ in capsys.readouterr().out


def test_set_arguments():
    args = build_parser().parse_args(
        ["set", "--dpi", "1600", "--rate", "1000", "--fire-delay", "10"]
    )
    assert (args.dpi, args.rate, args.fire_delay) == (1600, 1000, 10)


def test_invalid_rate_rejected():
    with pytest.raises(SystemExit):
        build_parser().parse_args(["set", "--rate", "333"])


def test_subcommand_required():
    with pytest.raises(SystemExit):
        build_parser().parse_args([])
