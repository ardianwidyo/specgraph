import pytest

from todo.store import TodoStore
from todo.validation import InvalidTitle


@pytest.mark.req("FR-001")
def test_create_todo_appears_in_list():
    store = TodoStore()
    todo = store.create_todo("buy milk")
    assert store.all() == [todo]
    assert not todo.done


@pytest.mark.req("FR-002")
def test_blank_title_is_rejected():
    store = TodoStore()
    with pytest.raises(InvalidTitle, match="empty"):
        store.create_todo("   ")
