from datetime import datetime, timedelta, timezone
import unittest

import requests

from todoist_cleanup import (
    TODOIST_API_BASE_URL,
    TODOIST_COMPLETED_URL,
    TODOIST_SYNC_URL,
    delete_completed_subtasks,
    delete_tasks_in_todoist,
    get_completed_subtask_ids,
)


class FakeResponse:
    def __init__(self, status_code=200, json_data=None, headers=None):
        self.status_code = status_code
        self._json_data = json_data if json_data is not None else {}
        self.headers = headers or {}

    def json(self):
        return self._json_data

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"HTTP {self.status_code}", response=self)


class FakeSession:
    def __init__(self, handler):
        self.handler = handler
        self.requests = []

    def request(self, method, url, headers=None, params=None, json=None, timeout=None):
        self.requests.append(
            {
                "method": method,
                "url": url,
                "headers": headers,
                "params": params,
                "json": json,
                "timeout": timeout,
            }
        )
        return self.handler(method, url, headers=headers, params=params, json=json, timeout=timeout)

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False


class TodoistCleanupTests(unittest.TestCase):
    def test_get_completed_subtask_ids_paginates_windows_and_filters_safely(self):
        parent_id = "parent_123"
        now = datetime(2026, 12, 17, 9, 0, 0, tzinfo=timezone.utc)
        added_at = (now - timedelta(days=200)).strftime("%Y-%m-%dT%H:%M:%SZ")
        completed_calls = []

        def handler(method, url, **kwargs):
            if url == f"{TODOIST_API_BASE_URL}/tasks/{parent_id}":
                return FakeResponse(200, {"id": parent_id, "added_at": added_at})

            self.assertEqual(url, TODOIST_COMPLETED_URL)
            params = kwargs["params"]
            completed_calls.append(params)
            call_index = len(completed_calls)
            cursor = params.get("cursor")

            if call_index == 1 and cursor is None:
                return FakeResponse(
                    200,
                    {
                        "items": [
                            {
                                "id": "sub_1",
                                "parent_id": parent_id,
                                "completed_at": "2026-12-16T10:00:00Z",
                            },
                            {
                                "id": "other_sub",
                                "parent_id": "other_parent",
                                "completed_at": "2026-12-16T10:00:00Z",
                            },
                            {
                                "id": parent_id,
                                "parent_id": parent_id,
                                "completed_at": "2026-12-16T10:00:00Z",
                            },
                        ],
                        "next_cursor": "page_2",
                    },
                )
            if cursor == "page_2":
                return FakeResponse(
                    200,
                    {
                        "items": [
                            {
                                "id": "sub_2",
                                "parent_id": parent_id,
                                "completed_at": "2026-11-01T10:00:00Z",
                            },
                            {
                                "id": "sub_no_completed_at",
                                "parent_id": parent_id,
                                "completed_at": None,
                            },
                        ],
                        "next_cursor": None,
                    },
                )
            if len(completed_calls) == 3:
                return FakeResponse(
                    200,
                    {
                        "items": [
                            {
                                "id": "sub_2",
                                "parent_id": parent_id,
                                "completed_at": "2026-11-01T10:00:00Z",
                            },
                            {
                                "id": "sub_3",
                                "parent_id": parent_id,
                                "completed_at": "2026-08-01T10:00:00Z",
                            },
                        ],
                        "next_cursor": None,
                    },
                )
            return FakeResponse(200, {"items": [], "next_cursor": None})

        session = FakeSession(handler)
        ids = get_completed_subtask_ids("tok", parent_id, session=session, now=now)

        self.assertEqual(ids, ["sub_1", "sub_2", "sub_3"])
        self.assertGreaterEqual(len(completed_calls), 3)
        self.assertEqual(completed_calls[1].get("cursor"), "page_2")

    def test_delete_tasks_in_todoist_batches_and_reports_progress(self):
        task_ids = [f"task_{i}" for i in range(205)]
        progress_calls = []

        def handler(method, url, **kwargs):
            self.assertEqual(method, "POST")
            self.assertEqual(url, TODOIST_SYNC_URL)
            commands = kwargs["json"]["commands"]
            return FakeResponse(
                200,
                {"sync_status": {cmd["uuid"]: "ok" for cmd in commands}},
            )

        session = FakeSession(handler)
        deleted = delete_tasks_in_todoist(
            "tok",
            task_ids,
            batch_size=100,
            session=session,
            on_progress=lambda done, total: progress_calls.append((done, total)),
        )

        self.assertEqual(deleted, 205)
        self.assertEqual(len(session.requests), 3)
        batch_sizes = [len(req["json"]["commands"]) for req in session.requests]
        self.assertEqual(batch_sizes, [100, 100, 5])
        all_uuids = [
            cmd["uuid"]
            for req in session.requests
            for cmd in req["json"]["commands"]
        ]
        self.assertEqual(len(set(all_uuids)), 205)
        self.assertEqual(progress_calls, [(100, 205), (200, 205), (205, 205)])

    def test_delete_tasks_tolerates_404_and_raises_on_other_errors(self):
        def handler_404(method, url, **kwargs):
            commands = kwargs["json"]["commands"]
            return FakeResponse(
                200,
                {
                    "sync_status": {
                        commands[0]["uuid"]: "ok",
                        commands[1]["uuid"]: {"http_code": 404, "error": "Item not found"},
                    }
                },
            )

        session_ok = FakeSession(handler_404)
        deleted = delete_tasks_in_todoist("tok", ["t1", "t2"], session=session_ok)
        self.assertEqual(deleted, 1)

        def handler_500(method, url, **kwargs):
            commands = kwargs["json"]["commands"]
            return FakeResponse(
                200,
                {
                    "sync_status": {
                        commands[0]["uuid"]: {"http_code": 500, "error": "Server error"},
                    }
                },
            )

        session_err = FakeSession(handler_500)
        with self.assertRaises(RuntimeError):
            delete_tasks_in_todoist("tok", ["t1"], session=session_err)

    def test_request_retries_on_429(self):
        attempts = []
        sleeps = []

        def handler(method, url, **kwargs):
            attempts.append(url)
            if len(attempts) == 1:
                return FakeResponse(429, headers={"Retry-After": "1"})
            return FakeResponse(200, {"id": "parent_1", "added_at": "2026-12-16T00:00:00Z"})

        # After parent succeeds, completed query returns empty list
        def combined_handler(method, url, **kwargs):
            if url == f"{TODOIST_API_BASE_URL}/tasks/parent_1":
                return handler(method, url, **kwargs)
            return FakeResponse(200, {"items": [], "next_cursor": None})

        session = FakeSession(combined_handler)
        ids = get_completed_subtask_ids(
            "tok",
            "parent_1",
            session=session,
            now=datetime(2026, 12, 17, 9, 0, 0, tzinfo=timezone.utc),
            sleep_fn=sleeps.append,
        )

        self.assertEqual(ids, [])
        self.assertEqual(len(attempts), 2)
        self.assertEqual(sleeps, [1.0])

    def test_delete_completed_subtasks_empty_makes_no_sync_post(self):
        def handler(method, url, **kwargs):
            if url == f"{TODOIST_API_BASE_URL}/tasks/parent_1":
                return FakeResponse(200, {"id": "parent_1", "added_at": "2026-12-16T00:00:00Z"})
            return FakeResponse(200, {"items": [], "next_cursor": None})

        session = FakeSession(handler)
        deleted = delete_completed_subtasks(
            "tok",
            "parent_1",
            session=session,
            now=datetime(2026, 12, 17, 9, 0, 0, tzinfo=timezone.utc),
        )

        self.assertEqual(deleted, 0)
        self.assertFalse(any(req["url"] == TODOIST_SYNC_URL for req in session.requests))


if __name__ == "__main__":
    unittest.main()
