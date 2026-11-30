MAX_TITLE = 200


class InvalidTitle(ValueError):
    pass


def validate_title(title: str) -> str:
    """Return a cleaned title or raise. Implements FR-002."""
    cleaned = (title or "").strip()
    if not cleaned:
        raise InvalidTitle("title must not be empty")
    if len(cleaned) > MAX_TITLE:
        raise InvalidTitle(f"title must be at most {MAX_TITLE} characters")
    return cleaned
