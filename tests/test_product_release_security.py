from web.backend.services.product_release_security import product_release_issues


def test_release_review_uses_files_outside_the_manifest(tmp_path):
    (tmp_path / "code_manifest.json").write_text('{"files":[]}')
    (tmp_path / "config.py").write_text("# fixture\n" * 800 + 'secret_key: str = "fixture"\n')
    (tmp_path / "ui.tsx").write_text("const pw = import.meta.env.VITE_DEMO_PASSWORD")
    (tmp_path / "compose.yml").write_text("services:\n  store:\n    image: redis:7\n    ports: [6379]\n")
    assert product_release_issues(tmp_path) == [
        "compose.yml: database_port_published (store)", "config.py: literal_signing_key",
        "ui.tsx: password_in_browser_environment",
    ]


def test_release_review_flags_unbounded_spa_path(tmp_path):
    (tmp_path / "main.py").write_text(
        "def serve(full_path):\n"
        "    file_path = os.path.join('frontend/dist', full_path)\n"
        "    return FileResponse(file_path)\n"
    )
    assert product_release_issues(tmp_path) == ["main.py: unchecked_static_file_path"]
