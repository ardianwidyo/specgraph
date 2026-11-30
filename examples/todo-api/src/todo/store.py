from dataclasses import dataclass, field
from datetime import datetime, timezone
from itertools import count

from todo.validation import validate_title

_ids = count(1)


@dataclass
class Todo:
    id: int
    title: str
    done: bool = False
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


class TodoStore:
    def __init__(self) -> None:
        self._todos: dict[int, Todo] = {}

    def create_todo(self, title: str) -> Todo:
        """Create a todo. Implements 001-todo-api/FR-001."""
        todo = Todo(id=next(_ids), title=validate_title(title))
        self._todos[todo.id] = todo
        return todo

    def mark_done(self, todo_id: int) -> Todo:
        """Implements 001-todo-api/FR-003."""
        todo = self._todos[todo_id]
        todo.done = True
        return todo

    def all(self) -> list[Todo]:
        return list(self._todos.values())

    # T006 (FR-004, list only open todos) is still open — SpecGraph reports it as a gap.
