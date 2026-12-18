from __future__ import annotations

from collections.abc import Callable
from contextlib import nullcontext
from datetime import datetime, timedelta, timezone
import time
import uuid

import requests

TODOIST_API_BASE_URL = "https://api.todoist.com/api/v1"
TODOIST_SYNC_URL = f"{TODOIST_API_BASE_URL}/sync"
TODOIST_COMPLETED_URL = f"{TODOIST_API_BASE_URL}/tasks/completed/by_completion_date"
MAX_WINDOW_DAYS = 89
SYNC_DELETE_BATCH_SIZE = 100


def _parse_utc_datetime(value: str) -> datetime:
    """Parse an ISO-8601 timestamp string into a UTC-aware datetime."""
    normalized = value.strip()
    if normalized.endswith("Z"):
        normalized = normalized[:-1] + "+00:00"
    dt = datetime.fromisoformat(normalized)
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _ensure_utc_datetime(dt: datetime | None) -> datetime:
    """Return a UTC-aware datetime, defaulting to the current UTC time."""
    if dt is None:
        return datetime.now(timezone.utc)
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _request_with_retry(
    session: requests.Session,
    method: str,
    url: str,
    *,
    headers: dict[str, str],
    params: dict[str, str | int] | None = None,
    json: dict | None = None,
    timeout: int = 15,
    max_retries: int = 3,
    sleep_fn: Callable[[float], None] = time.sleep,
) -> requests.Response:
    """Send an HTTP request with retry handling for HTTP 429 rate limits."""
    for attempt in range(max_retries + 1):
        response = session.request(
            method,
            url,
            headers=headers,
            params=params,
            json=json,
            timeout=timeout,
        )
        if response.status_code == 429 and attempt < max_retries:
            retry_after = response.headers.get("Retry-After")
            try:
                delay = float(retry_after) if retry_after is not None else float(2 ** (attempt + 1))
            except (TypeError, ValueError):
                delay = float(2 ** (attempt + 1))
            sleep_fn(delay)
            continue
        response.raise_for_status()
        return response

    raise RuntimeError("Exceeded maximum retries for Todoist API request")


def _session_context(session: requests.Session | None):
    """Return a context manager yielding an existing or newly created Session."""
    if session is not None:
        return nullcontext(session)
    return requests.Session()


def get_completed_subtask_ids(
    token: str,
    parent_task_id: str,
    *,
    session: requests.Session | None = None,
    now: datetime | None = None,
    sleep_fn: Callable[[float], None] = time.sleep,
) -> list[str]:
    """Return deduplicated IDs of all completed subtasks of parent_task_id."""
    headers = {"Authorization": f"Bearer {token}"}
    now_utc = _ensure_utc_datetime(now)

    with _session_context(session) as active_session:
        parent_resp = _request_with_retry(
            active_session,
            "GET",
            f"{TODOIST_API_BASE_URL}/tasks/{parent_task_id}",
            headers=headers,
            timeout=15,
            sleep_fn=sleep_fn,
        )
        parent_data = parent_resp.json()
        parent_ts = parent_data.get("added_at") or parent_data.get("created_at")
        if parent_ts:
            start_limit = _parse_utc_datetime(parent_ts) - timedelta(days=1)
        else:
            start_limit = now_utc - timedelta(days=365 * 5)

        until = now_utc + timedelta(minutes=5)
        task_ids: list[str] = []
        seen: set[str] = set()

        while until > start_limit:
            since = max(start_limit, until - timedelta(days=MAX_WINDOW_DAYS))
            cursor: str | None = None
            while True:
                params: dict[str, str | int] = {
                    "since": since.strftime("%Y-%m-%dT%H:%M:%SZ"),
                    "until": until.strftime("%Y-%m-%dT%H:%M:%SZ"),
                    "limit": 200,
                }
                if cursor:
                    params["cursor"] = cursor

                completed_resp = _request_with_retry(
                    active_session,
                    "GET",
                    TODOIST_COMPLETED_URL,
                    headers=headers,
                    params=params,
                    timeout=15,
                    sleep_fn=sleep_fn,
                )
                data = completed_resp.json()
                for item in data.get("items", []):
                    item_id = item.get("id")
                    if (
                        item_id
                        and str(item.get("parent_id")) == str(parent_task_id)
                        and str(item_id) != str(parent_task_id)
                        and item.get("completed_at")
                    ):
                        item_id_str = str(item_id)
                        if item_id_str not in seen:
                            seen.add(item_id_str)
                            task_ids.append(item_id_str)

                cursor = data.get("next_cursor")
                if not cursor:
                    break

            until = since

    return task_ids


def delete_tasks_in_todoist(
    token: str,
    task_ids: list[str],
    *,
    batch_size: int = SYNC_DELETE_BATCH_SIZE,
    session: requests.Session | None = None,
    on_progress: Callable[[int, int], None] | None = None,
    sleep_fn: Callable[[float], None] = time.sleep,
) -> int:
    """Permanently delete the given task IDs via Todoist Sync API batches."""
    if not task_ids:
        return 0

    headers = {"Authorization": f"Bearer {token}"}
    total = len(task_ids)
    deleted_count = 0
    processed = 0

    with _session_context(session) as active_session:
        for start in range(0, total, batch_size):
            batch = task_ids[start : start + batch_size]
            commands = [
                {
                    "type": "item_delete",
                    "uuid": str(uuid.uuid4()),
                    "args": {"id": str(task_id)},
                }
                for task_id in batch
            ]
            response = _request_with_retry(
                active_session,
                "POST",
                TODOIST_SYNC_URL,
                headers=headers,
                json={"commands": commands},
                timeout=30,
                sleep_fn=sleep_fn,
            )
            sync_status = response.json().get("sync_status", {})
            for cmd in commands:
                status = sync_status.get(cmd["uuid"])
                if status == "ok":
                    deleted_count += 1
                elif isinstance(status, dict) and status.get("http_code") == 404:
                    # Task was already deleted; do not treat as an error.
                    continue
                else:
                    raise RuntimeError(f"Todoist item_delete failed: {status}")

            processed += len(batch)
            if on_progress is not None:
                on_progress(min(processed, total), total)

    return deleted_count


def delete_completed_subtasks(
    token: str,
    parent_task_id: str,
    *,
    session: requests.Session | None = None,
    on_progress: Callable[[int, int], None] | None = None,
    now: datetime | None = None,
    sleep_fn: Callable[[float], None] = time.sleep,
) -> int:
    """Fetch and permanently delete all completed subtasks of parent_task_id."""
    with _session_context(session) as active_session:
        task_ids = get_completed_subtask_ids(
            token,
            parent_task_id,
            session=active_session,
            now=now,
            sleep_fn=sleep_fn,
        )
        if not task_ids:
            return 0
        if on_progress is not None:
            on_progress(0, len(task_ids))
        return delete_tasks_in_todoist(
            token,
            task_ids,
            session=active_session,
            on_progress=on_progress,
            sleep_fn=sleep_fn,
        )
