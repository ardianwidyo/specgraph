import csv
import io

from todo.store import TodoStore


def export_csv(store: TodoStore) -> str:
    """Export every todo as CSV. Implements FR-005."""
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["id", "title", "done", "created_at"])
    for t in store.all():
        writer.writerow([t.id, t.title, t.done, t.created_at.isoformat()])
    return buf.getvalue()
