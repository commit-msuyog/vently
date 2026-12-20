from app.services.browser import worker


class FakeSession:
    def __init__(self, fail=False):
        self.closed = 0
        self.fail = fail

    def close(self):
        self.closed += 1

        if self.fail:
            raise RuntimeError("already closed")


def setup_function():
    worker._open_session = None


def test_new_session_closes_the_previous_one():
    first, second = FakeSession(), FakeSession()

    worker.keep_session_open(first)
    worker.keep_session_open(second)

    assert first.closed == 1
    assert second.closed == 0


def test_same_session_is_not_closed_again():
    session = FakeSession()

    worker.keep_session_open(session)
    worker.keep_session_open(session)

    assert session.closed == 0


def test_close_open_session_ignores_errors():
    session = FakeSession(fail=True)

    worker.keep_session_open(session)
    worker.close_open_session()
    worker.close_open_session()  # nothing left, must not fail

    assert session.closed == 1


def test_jobs_run_on_one_background_thread():
    import threading

    names = {
        worker.run_in_browser_thread(lambda: threading.current_thread().name).result()
        for _ in range(3)
    }

    try:
        assert len(names) == 1
        assert names != {threading.current_thread().name}
    finally:
        worker.shutdown_browser_worker()
