"""Compile a bounded arithmetic expression over recorded signal columns."""
import ast
import math

import numpy as np


BINARY_OPERATIONS = {
    ast.Add: np.add,
    ast.Sub: np.subtract,
    ast.Mult: np.multiply,
    ast.Div: np.divide,
}
UNARY_OPERATIONS = {ast.UAdd: np.positive, ast.USub: np.negative}


def compile_formula(formula):
    """Build an arithmetic evaluator without executing Python expressions."""
    if not isinstance(formula, str) or not 1 <= len(formula.strip()) <= 256:
        raise ValueError("Enter a calculated signal formula of up to 256 characters.")
    try:
        expression = ast.parse(formula.strip(), mode="eval").body
    except SyntaxError as exc:
        raise ValueError("Invalid calculated signal formula.") from exc
    return compile_term(expression)


def formula_work_units(formula):
    """Estimate per-row formula work, including materializing and consuming the result."""
    expression = ast.parse(formula.strip(), mode="eval")
    array_work = sum(3 for term in ast.walk(expression) if isinstance(term, (ast.Name, ast.BinOp, ast.UnaryOp)))
    return 4 + array_work


def compile_term(term):
    if isinstance(term, ast.Constant) and type(term.value) in (int, float) and math.isfinite(term.value):
        value = float(term.value)
        return lambda resolve: value
    if isinstance(term, ast.Name):
        return lambda resolve: resolve(term.id)
    if (isinstance(term, ast.Call) and isinstance(term.func, ast.Name)
            and term.func.id == "signal" and not term.keywords and len(term.args) == 1
            and isinstance(term.args[0], ast.Constant) and isinstance(term.args[0].value, str)
            and 1 <= len(term.args[0].value) <= 255 and term.args[0].value.strip()):
        name = term.args[0].value
        return lambda resolve: resolve(name)
    if isinstance(term, ast.BinOp) and type(term.op) in BINARY_OPERATIONS:
        operation = BINARY_OPERATIONS[type(term.op)]
        left, right = compile_term(term.left), compile_term(term.right)
        return lambda resolve: finite_or_nan(operation(left(resolve), right(resolve)))
    if isinstance(term, ast.UnaryOp) and type(term.op) in UNARY_OPERATIONS:
        operation = UNARY_OPERATIONS[type(term.op)]
        operand = compile_term(term.operand)
        return lambda resolve: operation(operand(resolve))
    raise ValueError('Use numbers, recorded tags, +, -, *, /, parentheses, or signal("tag name").')


def finite_or_nan(values):
    return np.where(np.isfinite(values), values, np.nan)


def evaluate_formula(evaluator, resolve, row_count):
    """Evaluate using float64 arithmetic and broadcast constants to every row."""
    with np.errstate(divide="ignore", invalid="ignore", over="ignore", under="ignore"):
        result = evaluator(resolve)
    return np.broadcast_to(result, (row_count,))
