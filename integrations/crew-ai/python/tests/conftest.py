"""Shared pytest fixtures for the ag_ui_crewai tests.

Primary concern: isolate the module-level ``QUEUES`` mapping (and the
global crewai event-bus listener singleton) from test-to-test leakage. A
ghost queue from one test is harmless in isolation, but in a long test
suite it can obscure the provenance of flaky teardown races.

Intentionally we do NOT swallow the import error (finding #27). If
``ag_ui_crewai.endpoint`` cannot be imported, every downstream test will
fail with the same traceback — a clearer diagnostic than a confused test
suite running against a half-initialised module.
"""

from contextlib import nullcontext

import pytest

from ag_ui_crewai import endpoint as ep

try:
    # The crewai global event bus — used below to isolate handlers
    # registered by our listener singleton so they don't accumulate
    # across tests (R5 MEDIUM #10).
    from crewai.events import crewai_event_bus as _crewai_event_bus
except Exception:  # pragma: no cover - import-time failure is a real bug
    _crewai_event_bus = None


@pytest.fixture(autouse=True)
def _clear_endpoint_queues():
    """Isolate the module-level ``QUEUES`` dict, the listener singleton,
    and the crewai event bus between tests.

    Event-bus isolation is delegated to crewai's public
    ``scoped_handlers()`` context manager: handlers registered during a
    test are removed when the scope exits, while any pre-existing
    subscribers are restored — so listeners don't accumulate across the
    suite (R5 MEDIUM #10) and other libraries sharing the process bus are
    left untouched (CR9 MEDIUM). The module-level bridge state is reset
    directly: ``QUEUES`` and ``_ALIAS_WARN_SEEN`` are cleared, and
    ``GLOBAL_EVENT_LISTENER`` is nulled so a test that patches or probes
    it starts from a known-clean baseline (finding #22).
    """
    scope = (
        _crewai_event_bus.scoped_handlers()
        if _crewai_event_bus is not None
        else nullcontext()
    )
    with scope:
        ep.QUEUES.clear()
        try:
            ep._ALIAS_WARN_SEEN.clear()
        except AttributeError:  # pragma: no cover - symbol removed in refactor
            pass
        ep.GLOBAL_EVENT_LISTENER = None
        try:
            yield
        finally:
            ep.QUEUES.clear()
            try:
                ep._ALIAS_WARN_SEEN.clear()
            except AttributeError:  # pragma: no cover
                pass
            ep.GLOBAL_EVENT_LISTENER = None
