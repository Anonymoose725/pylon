from pylon_analyzer.rules.base import Finding
import ast

def find_improper_compares(filepath: str) -> list[Finding]:
    """given a python file path, return a list of Findings for improper comparisons using '==' rather than 'is' with keyword constants"""
    with open(filepath) as f:
        src = f.read()
    tree = ast.parse(src)

    result = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Compare):
            operands = [node.left, *node.comparators]
            for left, operator, right in zip(operands, node.ops, operands[1:]):
                if (isinstance(operator, (ast.Eq, ast.NotEq))
                        and (isValidConst(left) or isValidConst(right))):
                    result.append(Finding(
                        rule_id="improper-compares",
                        message=f"Improper comparison using operator '{'!=' if isinstance(operator, ast.NotEq) else '=='}' with keyword constant in line {node.lineno}",
                        line=node.lineno
                    ))

    return result

def isValidConst(node):
    if isinstance(node, ast.Constant):
        val = node.value
        if isinstance(val, bool) or val is None:
            return True
    else:
        return False
