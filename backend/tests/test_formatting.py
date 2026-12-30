"""Indian number format for money shown to the officer."""

from decimal import Decimal as D

from app.formatting import inr


def test_indian_grouping():
    assert inr(D("133097.51")) == "Rs 1,33,097.51"
    assert inr(D("58400")) == "Rs 58,400.00"
    assert inr(D("10547")) == "Rs 10,547.00"
    assert inr(D("999")) == "Rs 999.00"
    assert inr(D("12345678.9")) == "Rs 1,23,45,678.90"


def test_negative_and_none():
    assert inr(D("-1500")) == "Rs -1,500.00"
    assert inr(None) is None
