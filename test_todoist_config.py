from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest

from todoist_config import (
    ENV_SHOPPING_TASK_ID_KEY,
    ENV_TOKEN_KEY,
    ShoppingListCandidate,
    TodoistConfig,
    fetch_shopping_list_candidates,
    filter_candidates,
    load_env_config,
    parse_env_file,
    resolve_todoist_config,
)


class FakeTodoistClient:
    def __init__(self, task_pages, project_pages=None):
        self._task_pages = task_pages
        self._project_pages = project_pages if project_pages is not None else []

    def get_tasks(self):
        return iter(self._task_pages)

    def get_projects(self):
        return iter(self._project_pages)


class TodoistConfigTests(unittest.TestCase):
    def test_parse_env_file_handles_comments_exports_quotes_and_missing(self):
        missing = Path(__file__).resolve().parent / "missing_env_file.env"
        self.assertEqual(parse_env_file(missing), {})

        with tempfile.TemporaryDirectory() as tmpdir:
            env_file = Path(tmpdir) / ".env"
            env_file.write_text(
                "\n".join(
                    [
                        "# Comment line",
                        "",
                        'export TODOIST_API_TOKEN="demo-token-123"',
                        "TODOIST_SHOPPING_TASK_ID='task-456'",
                        "PLAIN_VALUE=abc # inline comment",
                        "INVALID_LINE_WITHOUT_EQUALS",
                    ]
                ),
                encoding="utf-8",
            )
            parsed = parse_env_file(env_file)
            self.assertEqual(
                parsed,
                {
                    ENV_TOKEN_KEY: "demo-token-123",
                    ENV_SHOPPING_TASK_ID_KEY: "task-456",
                    "PLAIN_VALUE": "abc",
                },
            )

    def test_load_env_config_prefers_environ_over_env_file(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            env_file = Path(tmpdir) / ".env"
            env_file.write_text(
                f"{ENV_TOKEN_KEY}=file-token\n{ENV_SHOPPING_TASK_ID_KEY}=file-task\n",
                encoding="utf-8",
            )

            from_file = load_env_config(env_path=env_file, environ={})
            self.assertEqual(
                from_file,
                TodoistConfig(api_token="file-token", shopping_task_id="file-task"),
            )

            overridden = load_env_config(
                env_path=env_file,
                environ={ENV_TOKEN_KEY: "env-token"},
            )
            self.assertEqual(
                overridden,
                TodoistConfig(api_token="env-token", shopping_task_id="file-task"),
            )

    def test_resolve_todoist_config_prefers_client_storage_with_partial_fallback(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            env_file = Path(tmpdir) / ".env"
            env_file.write_text(
                f"{ENV_TOKEN_KEY}=env-token\n{ENV_SHOPPING_TASK_ID_KEY}=env-task\n",
                encoding="utf-8",
            )

            resolved = resolve_todoist_config(
                stored_token="stored-token",
                stored_task_id="",
                env_path=env_file,
                environ={},
            )
            self.assertEqual(
                resolved,
                TodoistConfig(api_token="stored-token", shopping_task_id="env-task"),
            )
            self.assertTrue(resolved.is_complete)

            incomplete = resolve_todoist_config(
                stored_token="",
                stored_task_id="only-task",
                env_path=Path(tmpdir) / "missing.env",
                environ={},
            )
            self.assertFalse(incomplete.is_complete)

    def test_fetch_shopping_list_candidates_filters_counts_and_sorts(self):
        with self.assertRaises(ValueError):
            fetch_shopping_list_candidates("   ")

        projects = [
            [
                SimpleNamespace(id="p1", name="Privat"),
                SimpleNamespace(id="p2", name="Haushalt"),
            ]
        ]
        tasks = [
            [
                SimpleNamespace(id="t1", content="Steuererklärung", project_id="p1", parent_id=None),
                SimpleNamespace(id="t2", content="🛒 Einkaufswagen", project_id="p2", parent_id=None),
            ],
            [
                SimpleNamespace(id="t3", content="Milch", project_id="p2", parent_id="t2"),
                SimpleNamespace(id="t4", content="Brot", project_id="p2", parent_id="t2"),
                SimpleNamespace(id="t5", content="Wochenplanung", project_id="p1", parent_id=None),
                SimpleNamespace(id="t6", content="Notiz", project_id="p1", parent_id="t5"),
            ],
        ]
        client = FakeTodoistClient(task_pages=tasks, project_pages=projects)

        candidates = fetch_shopping_list_candidates("demo-token", api_client=client)
        self.assertEqual(
            candidates,
            [
                ShoppingListCandidate(
                    task_id="t2",
                    content="🛒 Einkaufswagen",
                    project_name="Haushalt",
                    subtask_count=2,
                ),
                ShoppingListCandidate(
                    task_id="t5",
                    content="Wochenplanung",
                    project_name="Privat",
                    subtask_count=1,
                ),
                ShoppingListCandidate(
                    task_id="t1",
                    content="Steuererklärung",
                    project_name="Privat",
                    subtask_count=0,
                ),
            ],
        )

    def test_filter_candidates_matches_content_project_and_id(self):
        items = [
            ShoppingListCandidate(
                task_id="abc123",
                content="🛒 Einkaufsliste",
                project_name="Haushalt",
                subtask_count=5,
            ),
            ShoppingListCandidate(
                task_id="xyz789",
                content="Urlaub packen",
                project_name="Reisen",
                subtask_count=2,
            ),
        ]

        self.assertEqual(filter_candidates(items, ""), items)
        self.assertEqual([c.task_id for c in filter_candidates(items, "einkauf")], ["abc123"])
        self.assertEqual([c.task_id for c in filter_candidates(items, "REISEN")], ["xyz789"])
        self.assertEqual([c.task_id for c in filter_candidates(items, "abc123")], ["abc123"])


if __name__ == "__main__":
    unittest.main()
