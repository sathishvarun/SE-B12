"""The owner can set a new password from the server, and the CEO home shows tester feedback with an Excel download."""
import pytest

from app.reset_owner import reset
from conftest import login


def test_reset_owner_password_then_feedback_strip(started):
    with pytest.raises(ValueError):
        reset("owner@skminimart.com", "short")
    assert reset("owner@skminimart.com", "BrandNewOwner2027") == "owner@skminimart.com"
    c = login("owner@skminimart.com", "BrandNewOwner2027")
    html = c.get("/").text
    assert "Tester feedback" in html and "/platform/feedback.xlsx" in html
    assert c.get("/platform/feedback.xlsx").status_code == 200
    reset("owner@skminimart.com", "OwnerPass2026")  # put the test password back
