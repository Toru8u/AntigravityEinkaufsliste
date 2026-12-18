from __future__ import annotations

from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
import os
from pathlib import Path
from typing import Any

from todoist_api_python.api import TodoistAPI

ENV_TOKEN_KEY = "TODOIST_API_TOKEN"
ENV_SHOPPING_TASK_ID_KEY = "TODOIST_SHOPPING_TASK_ID"
TOKEN_STORAGE_KEY = "einkaufsliste.todoist_api_token"
SHOPPING_TASK_ID_STORAGE_KEY = "einkaufsliste.shopping_task_id"

_SHOPPING_KEYWORDS = ("einkauf", "shopping", "supermarkt", "🛒")


@dataclass(frozen=True)
class TodoistConfig:
    """Resolved Todoist API token and target shopping list task ID."""

    api_token: str = ""
    shopping_task_id: str = ""

    @property
    def is_complete(self) -> bool:
        """Return True when both token and shopping task ID are non-empty."""
        return bool(self.api_token.strip() and self.shopping_task_id.strip())


@dataclass(frozen=True)
class ShoppingListCandidate:
    """A Todoist task that can be selected as the shopping list parent task."""

    task_id: str
    content: str
    project_name: str = ""
    subtask_count: int = 0


def _strip_unquoted_comment(raw_value: str) -> str:
    """Strip trailing `# comment` from an unquoted env value."""
    for index, char in enumerate(raw_value):
        if char == "#" and (index == 0 or raw_value[index - 1].isspace()):
            return raw_value[:index].strip()
    return raw_value.strip()


def _parse_env_value(raw_value: str) -> str:
    """Parse a single `.env` value, handling quotes and inline comments."""
    value = raw_value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
        return value[1:-1]
    return _strip_unquoted_comment(value)


def parse_env_file(path: Path) -> dict[str, str]:
    """Parse KEY=VALUE pairs from a `.env` file, returning {} if missing."""
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return {}

    parsed: dict[str, str] = {}
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[len("export ") :].lstrip()
        if "=" not in line:
            continue
        key, raw_value = line.split("=", 1)
        clean_key = key.strip()
        if not clean_key:
            continue
        parsed[clean_key] = _parse_env_value(raw_value)
    return parsed


def load_env_config(
    env_path: Path | None = None,
    environ: Mapping[str, str] | None = None,
) -> TodoistConfig:
    """Load Todoist config from environment variables with `.env` fallback."""
    resolved_env_path = env_path or (Path(__file__).resolve().parent / ".env")
    file_values = parse_env_file(resolved_env_path)
    env_values = os.environ if environ is None else environ

    token = (env_values.get(ENV_TOKEN_KEY) or file_values.get(ENV_TOKEN_KEY) or "").strip()
    task_id = (
        env_values.get(ENV_SHOPPING_TASK_ID_KEY)
        or file_values.get(ENV_SHOPPING_TASK_ID_KEY)
        or ""
    ).strip()
    return TodoistConfig(api_token=token, shopping_task_id=task_id)


def resolve_todoist_config(
    stored_token: str | None = None,
    stored_task_id: str | None = None,
    *,
    env_path: Path | None = None,
    environ: Mapping[str, str] | None = None,
) -> TodoistConfig:
    """Resolve config preferring persisted client storage over env/`.env`."""
    env_config = load_env_config(env_path=env_path, environ=environ)
    clean_stored_token = stored_token.strip() if isinstance(stored_token, str) else ""
    clean_stored_task_id = (
        stored_task_id.strip() if isinstance(stored_task_id, str) else ""
    )
    return TodoistConfig(
        api_token=clean_stored_token or env_config.api_token,
        shopping_task_id=clean_stored_task_id or env_config.shopping_task_id,
    )


def flatten_paginator(paginator: Iterable[Any]) -> list[Any]:
    """Flatten Todoist SDK paginated responses into a single list."""
    items: list[Any] = []
    for entry in paginator:
        if isinstance(entry, list):
            items.extend(entry)
        else:
            items.append(entry)
    return items


def _candidate_sort_key(candidate: ShoppingListCandidate) -> tuple[int, int, str, str]:
    lowered = candidate.content.casefold()
    has_shopping_hint = any(keyword in lowered for keyword in _SHOPPING_KEYWORDS)
    return (
        0 if has_shopping_hint else 1,
        -candidate.subtask_count,
        candidate.project_name.casefold(),
        lowered,
    )


def fetch_shopping_list_candidates(
    api_token: str,
    *,
    api_client: Any = None,
) -> list[ShoppingListCandidate]:
    """Fetch open Todoist tasks suitable as the shopping list parent task."""
    token = (api_token or "").strip()
    if not token:
        raise ValueError("Todoist API-Token darf nicht leer sein.")

    client = api_client if api_client is not None else TodoistAPI(token)
    tasks = flatten_paginator(client.get_tasks())

    project_names: dict[str, str] = {}
    try:
        projects = flatten_paginator(client.get_projects())
        for project in projects:
            proj_id = getattr(project, "id", None)
            proj_name = getattr(project, "name", None)
            if proj_id is not None and proj_name:
                project_names[str(proj_id)] = str(proj_name)
    except Exception:
        # Project names improve readability in the picker; task selection still works without them.
        project_names = {}

    subtask_counts: Counter[str] = Counter()
    for task in tasks:
        parent_id = getattr(task, "parent_id", None)
        if parent_id:
            subtask_counts[str(parent_id)] += 1

    top_level_tasks = [task for task in tasks if not getattr(task, "parent_id", None)]
    source_tasks = top_level_tasks if top_level_tasks else tasks

    candidates: list[ShoppingListCandidate] = []
    for task in source_tasks:
        task_id = getattr(task, "id", None)
        if task_id is None:
            continue
        task_id_str = str(task_id)
        project_id = getattr(task, "project_id", None)
        project_name = project_names.get(str(project_id), "") if project_id is not None else ""
        candidates.append(
            ShoppingListCandidate(
                task_id=task_id_str,
                content=str(getattr(task, "content", "") or ""),
                project_name=project_name,
                subtask_count=subtask_counts.get(task_id_str, 0),
            )
        )

    candidates.sort(key=_candidate_sort_key)
    return candidates


def filter_candidates(
    candidates: Sequence[ShoppingListCandidate],
    query: str,
) -> list[ShoppingListCandidate]:
    """Filter candidates case-insensitively by task content, project name, or ID."""
    needle = (query or "").strip().casefold()
    if not needle:
        return list(candidates)
    return [
        candidate
        for candidate in candidates
        if needle in candidate.content.casefold()
        or needle in candidate.project_name.casefold()
        or needle in candidate.task_id.casefold()
    ]
