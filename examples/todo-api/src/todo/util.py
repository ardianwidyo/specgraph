def debug_dump(store) -> None:
    """Not linked to any requirement or task: SpecGraph lists it as untraced code."""
    for t in store.all():
        print(t)
