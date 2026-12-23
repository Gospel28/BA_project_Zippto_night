
from decimal import Decimal


def decimal_value(value):
    return Decimal(str(value))


def variable_contribution(revenue, variable_cost):
    return decimal_value(revenue) - decimal_value(variable_cost)


def final_contribution(variable_cm, fixed_cost):
    return decimal_value(variable_cm) - decimal_value(fixed_cost)


def break_even_orders(fixed_cost, unit_contribution):

    fixed = decimal_value(fixed_cost)
    unit = decimal_value(unit_contribution)

    if fixed < 0:
        raise ValueError("Negative fixed cost")

    if fixed == 0:
        return 0

    if unit <= 0:
        return None

    quotient, remainder = divmod(fixed, unit)

    return int(quotient) + int(remainder > 0)


def fixed_cost_coverage(variable_cm, fixed_cost):

    fixed = decimal_value(fixed_cost)

    if fixed <= 0:
        return None

    return decimal_value(variable_cm) / fixed


def margin_of_safety(actual_orders, break_even_volume):

    if break_even_volume is None or actual_orders <= 0:
        return None

    actual = decimal_value(actual_orders)

    return (
        actual - decimal_value(break_even_volume)
    ) / actual
