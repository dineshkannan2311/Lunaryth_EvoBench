import pytest

import click
from click.testing import CliRunner


@pytest.fixture
def runner():
    return CliRunner()


def _cli():
    @click.command()
    @click.option("--rate", type=click.PERCENT, default="10%")
    def cli(rate):
        click.echo(repr(rate))

    return cli


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("45%", 0.45),
        ("45", 0.45),
        ("12.5%", 0.125),
        ("0%", 0.0),
        ("100", 1.0),
        ("  50 % ", 0.5),
        ("7 %", 0.07),
    ],
)
def test_converts_to_fraction(runner, raw, expected):
    result = runner.invoke(_cli(), ["--rate", raw])
    assert result.exit_code == 0, result.output
    assert float(result.output.strip()) == pytest.approx(expected)


def test_default_value_is_converted(runner):
    result = runner.invoke(_cli(), [])
    assert result.exit_code == 0, result.output
    assert float(result.output.strip()) == pytest.approx(0.10)


@pytest.mark.parametrize("raw", ["abc", "%", "", "4 5%"])
def test_rejects_non_numbers(runner, raw):
    result = runner.invoke(_cli(), ["--rate", raw])
    assert result.exit_code == 2
    assert "is not a valid percentage." in result.output


@pytest.mark.parametrize("raw", ["-1%", "100.5", "250%"])
def test_rejects_out_of_range(runner, raw):
    result = runner.invoke(_cli(), ["--rate", raw])
    assert result.exit_code == 2
    assert "is not between 0% and 100%." in result.output


def test_name_and_repr():
    assert click.PERCENT.name == "percent"
    assert repr(click.PERCENT) == "PERCENT"


def test_direct_convert_and_failure():
    assert click.PERCENT.convert("20%", None, None) == pytest.approx(0.2)
    with pytest.raises(click.BadParameter):
        click.PERCENT.convert("200%", None, None)


def test_argument_multiple_and_envvar(runner):
    @click.command()
    @click.argument("values", type=click.PERCENT, nargs=-1)
    @click.option("--cap", type=click.PERCENT, envvar="CAP")
    def cli(values, cap):
        click.echo(" ".join(f"{v:.3f}" for v in values))
        click.echo(f"{cap:.3f}")

    result = runner.invoke(cli, ["5%", "50"], env={"CAP": "80%"})
    assert result.exit_code == 0, result.output
    assert result.output.splitlines() == ["0.050 0.500", "0.800"]
