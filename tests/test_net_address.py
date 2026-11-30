import re

from racing.net.address import describe, local_address


def test_local_address_is_an_ipv4_or_none():
    address = local_address()
    assert address is None or re.fullmatch(r"\d{1,3}(\.\d{1,3}){3}", address)


def test_describe_puts_the_port_on_the_host():
    assert describe("192.168.1.5", 7777) == "192.168.1.5:7777"


def test_describe_falls_back_when_the_address_is_unknown():
    assert describe(None, 7777) == "this machine's IP:7777"
