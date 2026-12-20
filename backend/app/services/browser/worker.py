import logging
import threading
from concurrent.futures import Future, ThreadPoolExecutor

logger = logging.getLogger(__name__)

# Playwright's sync API must always be used from the same thread, so all
# browser work runs on one dedicated worker thread (one job at a time).
_executor: ThreadPoolExecutor | None = None
_lock = threading.Lock()

# browser left open for the user to review and submit (non-headless only).
# only touched from the worker thread.
_open_session = None


def run_in_browser_thread(fn, *args, **kwargs) -> Future:
    global _executor

    with _lock:
        if _executor is None:
            _executor = ThreadPoolExecutor(
                max_workers=1,
                thread_name_prefix="browser-worker",
            )

        return _executor.submit(fn, *args, **kwargs)


def _safe_close(session):
    try:
        session.close()
    except Exception:
        logger.warning("Could not close browser session.", exc_info=True)


def keep_session_open(session):
    """Keep this browser open; the previous one (if any) is closed."""
    global _open_session

    previous, _open_session = _open_session, session

    if previous is not None and previous is not session:
        _safe_close(previous)


def close_open_session():
    global _open_session

    session, _open_session = _open_session, None

    if session is not None:
        _safe_close(session)


def shutdown_browser_worker():
    """Close any open browser and stop the worker thread."""
    global _executor

    with _lock:
        executor, _executor = _executor, None

    if executor is None:
        return

    try:
        executor.submit(close_open_session).result(timeout=30)
    except Exception:
        logger.warning("Browser cleanup on shutdown failed.", exc_info=True)

    executor.shutdown(wait=False)
