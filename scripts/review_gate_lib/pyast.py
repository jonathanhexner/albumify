"""AST helpers shared by the review gate's Python checks: what counts as a log call."""
from __future__ import annotations

import ast
import re
from typing import Optional

LOG_LEVELS = {"debug", "info", "warning", "warn", "error", "exception", "critical", "log"}
ERROR_LEVELS = {"error", "exception", "critical"}
LOGGER_NAME = re.compile(r"log", re.IGNORECASE)


def _receiver_name(node: ast.expr) -> str:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return node.attr
    return ""


def log_level(node: ast.AST) -> Optional[str]:
    """``logger.info(...)`` / ``self._log.error(...)`` / ``logging.warning(...)`` -> the level, else None."""
    if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)):
        return None
    if node.func.attr in LOG_LEVELS and LOGGER_NAME.search(_receiver_name(node.func.value)):
        return node.func.attr
    return None


def is_log_statement(stmt: ast.stmt) -> bool:
    return isinstance(stmt, ast.Expr) and log_level(stmt.value) is not None
