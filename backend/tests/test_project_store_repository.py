from app import project_store


def test_get_repository_initializes_and_reuses_global_instance(monkeypatch):
    sentinel = object()
    project_store.repository = None
    monkeypatch.setattr(project_store, "ProjectRepository", lambda: sentinel)

    assert project_store.get_repository() is sentinel
    assert project_store.get_repository() is sentinel
