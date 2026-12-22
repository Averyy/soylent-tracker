"""Tests for checker parsing logic."""

from lib.soylent_checker import _parse_waitlist


def test_parse_waitlist_theme_class():
    """Real markup from soylent.ca subscriber-only waitlist (2026-07)."""
    html = ('<div class="alternative-products">'
            '<p class="alt-p-title">due to high demand, we’re prioritizing '
            "current inventory for our subscribers. drop your email below to be "
            "notified when we're back in stock.</p></div>")
    assert _parse_waitlist(html) is True


def test_parse_waitlist_text_only():
    """Message text alone triggers detection (theme class may change)."""
    html = "<p>we're prioritizing current inventory for our subscribers</p>"
    assert _parse_waitlist(html) is True


def test_parse_waitlist_absent_on_buyable_page():
    html = '<button class="add-to-cart-pdp">Add to Cart</button> subscribe & save'
    assert _parse_waitlist(html) is False


def test_parse_waitlist_horizon_theme_block():
    html = ('<soylent-out-of-stock class="soylent-oos" data-variant="41029987270846" data-klaviyo="V9AunC">'
            '<p class="soylent-oos__message">this product is currently out of stock.</p>')
    assert _parse_waitlist(html) is True


def test_parse_waitlist_absent_on_buyable_horizon_page():
    html = ("<style>/* Live CA's sold-out suggestion radios (blocks/soylent-out-of-stock). */ "
            "--soylent-oos-radio: 14.1875px;</style>"
            '<button type="submit" name="add" class="button add-to-cart-button">Add to cart</button>')
    assert _parse_waitlist(html) is False
