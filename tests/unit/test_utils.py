"""Tests for tokenlens.utils module."""

from tokenlens.utils import format_cost, format_monthly_cost


class TestFormatCost:
    def test_zero(self):
        assert format_cost(0) == "$0.00"

    def test_small_amount(self):
        assert format_cost(0.0012) == "$0.0012"

    def test_normal_amount(self):
        assert format_cost(1.50) == "$1.50"

    def test_large_amount(self):
        assert format_cost(1234.56) == "$1,235"

    def test_very_small(self):
        assert format_cost(0.0001) == "$0.0001"

    def test_just_under_penny(self):
        assert format_cost(0.009) == "$0.0090"

    def test_exactly_one_penny(self):
        assert format_cost(0.01) == "$0.01"


class TestFormatMonthlyCost:
    def test_appends_mo_suffix(self):
        assert format_monthly_cost(5.00) == "$5.00/mo"

    def test_zero(self):
        assert format_monthly_cost(0) == "$0.00/mo"

    def test_large(self):
        assert format_monthly_cost(2500) == "$2,500/mo"
