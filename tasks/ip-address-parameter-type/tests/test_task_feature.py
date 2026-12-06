import pytest
import click
from click.testing import CliRunner


class TestIPAddress:
    def test_example1_both_versions_accepted(self):
        """R1, R3, R7: Example 1 - both IP versions accepted with default version=None."""
        from click import IPAddress

        @click.command()
        @click.option('--ip', type=IPAddress(), required=True)
        def cli(ip):
            click.echo(f'{type(ip).__name__} {ip}')

        runner = CliRunner()
        result_ipv4 = runner.invoke(cli, ['--ip', '192.168.1.1'])
        result_ipv6 = runner.invoke(cli, ['--ip', '::1'])
        assert result_ipv4.output == 'IPv4Address 192.168.1.1\n'
        assert result_ipv6.output == 'IPv6Address ::1\n'

    def test_example2_version_4_rejects_ipv6(self):
        """R4, R6: Example 2 - version=4 rejects an IPv6 address."""
        from click import IPAddress

        @click.command()
        @click.option('--ip', type=IPAddress(version=4))
        def cli(ip):
            pass

        result = CliRunner().invoke(cli, ['--ip', '::1'])
        assert result.exit_code == 2
        expected_output = (
            "Usage: cli [OPTIONS]\n"
            "Try 'cli --help' for help.\n"
            "\n"
            "Error: Invalid value for '--ip': '::1' is not a valid IPv4 address.\n"
        )
        assert result.output == expected_output

    def test_example3_invalid_string_and_help_metavar(self):
        """R4, R6, R7: Example 3 - invalid string and help metavar."""
        from click import IPAddress

        @click.command()
        @click.option('--ip', type=IPAddress(version=4), help='An IPv4 address.')
        def cli(ip):
            pass

        runner = CliRunner()
        result_invalid = runner.invoke(cli, ['--ip', 'not-an-ip'])
        assert result_invalid.output.splitlines()[-1] == "Error: Invalid value for '--ip': 'not-an-ip' is not a valid IPv4 address."
        result_help = runner.invoke(cli, ['--help'])
        expected_help = (
            "Usage: cli [OPTIONS]\n"
            "\n"
            "Options:\n"
            "  --ip IPV4  An IPv4 address.\n"
            "  --help     Show this message and exit.\n"
        )
        assert result_help.output == expected_help

    def test_example4_info_dict(self):
        """R8: Example 4 - to_info_dict returns correct dict."""
        from click import IPAddress

        info = IPAddress(version=6).to_info_dict()
        assert info == {'param_type': 'IPAddress', 'name': 'ipv6', 'version': 6}

    def test_version_none_accepts_ipv4(self):
        """R3: version=None accepts a valid IPv4 string."""
        from click import IPAddress
        import ipaddress

        ip_type = IPAddress()
        result = ip_type.convert('192.168.1.1', param=None, ctx=None)
        assert isinstance(result, ipaddress.IPv4Address)
        assert str(result) == '192.168.1.1'

    def test_version_none_accepts_ipv6(self):
        """R3: version=None accepts a valid IPv6 string."""
        from click import IPAddress
        import ipaddress

        ip_type = IPAddress()
        result = ip_type.convert('::1', param=None, ctx=None)
        assert isinstance(result, ipaddress.IPv6Address)
        assert str(result) == '::1'

    def test_version_4_accepts_ipv4(self):
        """R4: version=4 accepts a valid IPv4 string."""
        from click import IPAddress
        import ipaddress

        ip_type = IPAddress(version=4)
        result = ip_type.convert('10.0.0.1', param=None, ctx=None)
        assert isinstance(result, ipaddress.IPv4Address)
        assert str(result) == '10.0.0.1'

    def test_version_4_rejects_ipv6_string(self):
        """R4: version=4 rejects a valid IPv6 string."""
        from click import IPAddress
        import pytest

        ip_type = IPAddress(version=4)
        with pytest.raises(click.BadParameter) as exc_info:
            ip_type.convert('::1', param=None, ctx=None)
        assert "'::1' is not a valid IPv4 address." in str(exc_info.value)

    def test_version_6_accepts_ipv6(self):
        """R4: version=6 accepts a valid IPv6 string."""
        from click import IPAddress
        import ipaddress

        ip_type = IPAddress(version=6)
        result = ip_type.convert('2001:db8::1', param=None, ctx=None)
        assert isinstance(result, ipaddress.IPv6Address)
        assert str(result) == '2001:db8::1'

    def test_version_6_rejects_ipv4_string(self):
        """R4: version=6 rejects a valid IPv4 string."""
        from click import IPAddress
        import pytest

        ip_type = IPAddress(version=6)
        with pytest.raises(click.BadParameter) as exc_info:
            ip_type.convert('192.168.1.1', param=None, ctx=None)
        assert "'192.168.1.1' is not a valid IPv6 address." in str(exc_info.value)

    def test_invalid_string_version_none(self):
        """R6: version=None gives correct error message for invalid string."""
        from click import IPAddress
        import pytest

        ip_type = IPAddress()
        with pytest.raises(click.BadParameter) as exc_info:
            ip_type.convert('not-an-ip', param=None, ctx=None)
        assert "'not-an-ip' is not a valid IP address." in str(exc_info.value)

    def test_invalid_string_version_4(self):
        """R6: version=4 gives correct error message for invalid string."""
        from click import IPAddress
        import pytest

        ip_type = IPAddress(version=4)
        with pytest.raises(click.BadParameter) as exc_info:
            ip_type.convert('not-an-ip', param=None, ctx=None)
        assert "'not-an-ip' is not a valid IPv4 address." in str(exc_info.value)

    def test_invalid_string_version_6(self):
        """R6: version=6 gives correct error message for invalid string."""
        from click import IPAddress
        import pytest

        ip_type = IPAddress(version=6)
        with pytest.raises(click.BadParameter) as exc_info:
            ip_type.convert('not-an-ip', param=None, ctx=None)
        assert "'not-an-ip' is not a valid IPv6 address." in str(exc_info.value)

    def test_accepts_ipv4_object_version_none(self):
        """R5: version=None returns IPv4Address object unchanged."""
        from click import IPAddress
        import ipaddress

        ip_type = IPAddress()
        addr = ipaddress.IPv4Address('10.0.0.1')
        result = ip_type.convert(addr, param=None, ctx=None)
        assert result is addr

    def test_accepts_ipv6_object_version_none(self):
        """R5: version=None returns IPv6Address object unchanged."""
        from click import IPAddress
        import ipaddress

        ip_type = IPAddress()
        addr = ipaddress.IPv6Address('::1')
        result = ip_type.convert(addr, param=None, ctx=None)
        assert result is addr

    def test_accepts_ipv4_object_version_4(self):
        """R5: version=4 returns IPv4Address object unchanged."""
        from click import IPAddress
        import ipaddress

        ip_type = IPAddress(version=4)
        addr = ipaddress.IPv4Address('10.0.0.1')
        result = ip_type.convert(addr, param=None, ctx=None)
        assert result is addr

    def test_rejects_ipv6_object_version_4(self):
        """R5: version=4 rejects IPv6Address object."""
        from click import IPAddress
        import ipaddress
        import pytest

        ip_type = IPAddress(version=4)
        addr = ipaddress.IPv6Address('::1')
        with pytest.raises(click.BadParameter) as exc_info:
            ip_type.convert(addr, param=None, ctx=None)
        assert "'::1' is not a valid IPv4 address." in str(exc_info.value)

    def test_accepts_ipv6_object_version_6(self):
        """R5: version=6 returns IPv6Address object unchanged."""
        from click import IPAddress
        import ipaddress

        ip_type = IPAddress(version=6)
        addr = ipaddress.IPv6Address('::1')
        result = ip_type.convert(addr, param=None, ctx=None)
        assert result is addr

    def test_rejects_ipv4_object_version_6(self):
        """R5: version=6 rejects IPv4Address object."""
        from click import IPAddress
        import ipaddress
        import pytest

        ip_type = IPAddress(version=6)
        addr = ipaddress.IPv4Address('10.0.0.1')
        with pytest.raises(click.BadParameter) as exc_info:
            ip_type.convert(addr, param=None, ctx=None)
        assert "'10.0.0.1' is not a valid IPv6 address." in str(exc_info.value)

    def test_name_version_none(self):
        """R7: name is 'ip' for version=None."""
        from click import IPAddress

        ip_type = IPAddress()
        assert ip_type.name == 'ip'

    def test_name_version_4(self):
        """R7: name is 'ipv4' for version=4."""
        from click import IPAddress

        ip_type = IPAddress(version=4)
        assert ip_type.name == 'ipv4'

    def test_name_version_6(self):
        """R7: name is 'ipv6' for version=6."""
        from click import IPAddress

        ip_type = IPAddress(version=6)
        assert ip_type.name == 'ipv6'

    def test_metavar_in_help_version_none(self):
        """R7: help shows IP for version=None."""
        from click import IPAddress

        @click.command()
        @click.option('--ip', type=IPAddress(), help='An IP address.')
        def cli(ip):
            pass

        runner = CliRunner()
        result = runner.invoke(cli, ['--help'])
        assert '--ip IP' in result.output

    def test_metavar_in_help_version_4(self):
        """R7: help shows IPV4 for version=4."""
        from click import IPAddress

        @click.command()
        @click.option('--ip', type=IPAddress(version=4), help='An IPv4 address.')
        def cli(ip):
            pass

        runner = CliRunner()
        result = runner.invoke(cli, ['--help'])
        assert '--ip IPV4' in result.output

    def test_metavar_in_help_version_6(self):
        """R7: help shows IPV6 for version=6."""
        from click import IPAddress

        @click.command()
        @click.option('--ip', type=IPAddress(version=6), help='An IPv6 address.')
        def cli(ip):
            pass

        runner = CliRunner()
        result = runner.invoke(cli, ['--help'])
        assert '--ip IPV6' in result.output

    def test_to_info_dict_version_none(self):
        """R8: to_info_dict for version=None."""
        from click import IPAddress

        info = IPAddress().to_info_dict()
        assert info == {'param_type': 'IPAddress', 'name': 'ip', 'version': None}

    def test_to_info_dict_version_4(self):
        """R8: to_info_dict for version=4."""
        from click import IPAddress

        info = IPAddress(version=4).to_info_dict()
        assert info == {'param_type': 'IPAddress', 'name': 'ipv4', 'version': 4}

    def test_to_info_dict_version_6(self):
        """R8: to_info_dict for version=6."""
        from click import IPAddress

        info = IPAddress(version=6).to_info_dict()
        assert info == {'param_type': 'IPAddress', 'name': 'ipv6', 'version': 6}

    def test_invalid_version_raises_valueerror(self):
        """R2: invalid version raises ValueError."""
        from click import IPAddress
        import pytest

        with pytest.raises(ValueError):
            IPAddress(version=5)
        with pytest.raises(ValueError):
            IPAddress(version='4')

    def test_exit_code_2_on_invalid(self):
        """R6: failure exits with code 2."""
        from click import IPAddress

        @click.command()
        @click.option('--ip', type=IPAddress())
        def cli(ip):
            pass

        runner = CliRunner()
        result = runner.invoke(cli, ['--ip', 'invalid'])
        assert result.exit_code == 2

    def test_existing_behavior_unchanged(self):
        """R9: existing types and commands behave as before."""
        @click.command()
        @click.option('--name', type=click.STRING)
        def cli(name):
            click.echo(f'Hello {name}')

        runner = CliRunner()
        result = runner.invoke(cli, ['--name', 'World'])
        assert result.output == 'Hello World\n'
        assert result.exit_code == 0
