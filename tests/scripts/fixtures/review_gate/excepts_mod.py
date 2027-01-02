"""Fixture: bare except (FAIL), broad pass (FAIL), broad log-only (WARN); specific pass and re-raise are fine."""
import logging

logger = logging.getLogger(__name__)


def bare():
    try:
        return 1
    except:  # noqa: E722
        return 0


def swallowed():
    try:
        return 1
    except Exception:
        pass


def log_only():
    try:
        return 1
    except Exception as exc:
        logger.warning("failed: %s", exc)


def specific():
    try:
        return 1
    except FileNotFoundError:
        pass


def reraised():
    try:
        return 1
    except Exception:
        logger.error("failed")
        raise
