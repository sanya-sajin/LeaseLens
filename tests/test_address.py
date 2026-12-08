import pytest

from leaselens.address import parse_address


@pytest.mark.parametrize(
    "text, number, street, unit, zip5",
    [
        ("45 Hemenway St", "45", "Hemenway St", None, None),
        ("45 hemenway street, apt 3, boston ma 02115", "45", "hemenway street", "3", "02115"),
        ("45 Hemenway St #3B", "45", "Hemenway St", "3B", None),
        ("Sunny 3BR in Fenway! 45 Hemenway St Unit 3 · $3,900/mo. Heat included.", "45", "Hemenway St", "3", None),
        ("10-12 Parker Hill Ave, Boston MA 02120", "10", "Parker Hill Ave", None, "02120"),
        ("326 E Broadway, South Boston", "326", "E Broadway", None, None),
        ("1234 Commonwealth Avenue Apt. 5, Allston 02134", "1234", "Commonwealth Avenue", "5", "02134"),
    ],
)
def test_parse_address(text, number, street, unit, zip5):
    p = parse_address(text)
    assert (p.number, p.street, p.unit, p.zip5) == (number, street, unit, zip5)


def test_rent_price_is_not_an_address():
    assert not parse_address("$3,900 per month, 3 bedrooms").ok
