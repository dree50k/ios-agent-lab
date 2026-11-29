"""Calculate the future value of a compound-interest investment."""

import argparse
import math


def annual_balance_overview(principal, annual_rate, years, compounds_per_year=1, monthly_contribution=0):
    """Return (year, balance) pairs, including a final partial year.

    Contributions are deposited at the end of each completed month. Interest
    between deposits follows the specified compounding frequency.
    """
    if not all(math.isfinite(value) for value in (principal, annual_rate, years, monthly_contribution)):
        raise ValueError("principal, annual rate, years, and monthly contribution must be finite")
    if principal < 0 or years < 0 or monthly_contribution < 0:
        raise ValueError("principal, years, and monthly contribution must be non-negative")
    if isinstance(compounds_per_year, bool) or not isinstance(compounds_per_year, int) or compounds_per_year <= 0:
        raise ValueError("compounds per year must be a positive integer")
    factor = 1 + annual_rate / 100 / compounds_per_year
    if factor < 0:
        raise ValueError("annual rate produces a negative compounding factor")

    def balance_at(time):
        balance = principal * factor ** (compounds_per_year * time)
        for month in range(1, math.floor(time * 12) + 1):
            balance += monthly_contribution * factor ** (compounds_per_year * (time - month / 12))
        return balance

    overview = [(year, balance_at(year)) for year in range(1, math.floor(years) + 1)]
    if years > 0 and years != math.floor(years):
        overview.append((years, balance_at(years)))
    return overview


def compound_interest(principal, annual_rate, years, compounds_per_year=1, monthly_contribution=0):
    """Return the balance, with annual_rate expressed as a percentage."""
    overview = annual_balance_overview(principal, annual_rate, years, compounds_per_year, monthly_contribution)
    return overview[-1][1] if overview else principal


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("principal", type=float, help="initial investment")
    parser.add_argument("annual_rate", type=float, help="annual rate as a percentage")
    parser.add_argument("years", type=float, help="investment duration in years")
    parser.add_argument("--compounds-per-year", type=int, default=1)
    parser.add_argument("--monthly-contribution", type=float, default=0, help="deposit at the end of each month")
    args = parser.parse_args(argv)
    try:
        overview = annual_balance_overview(args.principal, args.annual_rate, args.years, args.compounds_per_year, args.monthly_contribution)
    except ValueError as error:
        parser.error(str(error))
    balance = overview[-1][1] if overview else args.principal
    contributions = math.floor(args.years * 12) * args.monthly_contribution
    print(f"Final balance: {balance:.2f}")
    print(f"Interest earned: {balance - args.principal - contributions:.2f}")
    print("Annual balance overview:")
    for year, annual_balance in overview:
        print(f"Year {year:g}: {annual_balance:.2f}")


if __name__ == "__main__":
    main()
