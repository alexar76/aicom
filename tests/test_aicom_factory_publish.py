"""Tests for aicom factory vs satellite publish excludes."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from aicom_publish_config import (
    DEFAULT_RSYNC_EXCLUDES,
    PUBLIC_FACTORY_ROOTS,
    YUTAO_PRIVATE_FACTORY_FOLDERS,
    check_roots,
    classify_root,
    factory_exclude_paths,
    factory_local_exclude_paths,
    LETTERS_PUBLIC,
    letter_hits,
    private_correspondence_hits,
    purge_factory_local_paths,
    rsync_exclude_args,
    satellite_export_paths,
    FACTORY_ARTIFACT_KEEP,
    seller_record_names,
    unreviewed_seller_records,
)


def test_factory_excludes_all_satellite_roots():
    excludes = set(factory_exclude_paths())
    for p in (
        "acex",
        "ai-service-mesh",
        "aimarket-hub",
        "aimarket-protocol",
        "aimarket-sdks",
        "aimarket-widget",
        "aimarket-agent",
        "desktop-integrations",
        "apps/pulse-terminal",
        "plugins",
        "wiki",
        "scripts/wiki-gitea",
    ):
        assert p in excludes, p


def test_publish_all_repos_script_exists():
    assert (ROOT / "scripts" / "publish_all_repos.sh").is_file()


def test_satellite_map_includes_wiki():
    import yaml

    data = yaml.safe_load((ROOT / "scripts" / "satellite-map.yaml").read_text())
    ids = {s["id"] for s in data.get("satellites", [])}
    assert "aicom-wiki" in ids


def test_satellite_map_has_github_descriptions():
    import yaml

    data = yaml.safe_load((ROOT / "scripts" / "satellite-map.yaml").read_text())
    missing = [
        sat.get("id")
        for sat in data.get("satellites", [])
        if not (sat.get("description") or "").strip()
    ]
    assert not missing, f"missing description: {missing}"


def test_publish_scripts_exist():
    assert (ROOT / "scripts" / "publish_aicom_factory.sh").is_file()
    assert (ROOT / "scripts" / "publish_satellite.sh").is_file()
    assert (ROOT / "scripts" / "aicom_publish_config.py").is_file()


def test_factory_publish_is_live_append_only():
    """GitHub factory matches metis live mode: append, never orphan/--force."""
    text = (ROOT / "scripts" / "publish_aicom_factory.sh").read_text()
    assert "git_auth push --force" not in text
    assert 'rm -rf "$CLONE/.git"' not in text
    assert "chore(factory): sync" in text
    assert "import_factory_pr.sh" in text
    assert "_inject_factory_live_banner" in text
    assert "FACTORY_ARTIFACT_KEEP" in text
    assert "kaggle-histor notebook missing" in text
    # Shallow tip clone avoids OOM on full history packs; still append-only push.
    assert "clone --depth 1 --branch" in text
    assert (ROOT / "scripts" / "import_factory_pr.sh").is_file()


def test_factory_rsync_excludes_cursor_and_github():
    """Factory publish uses rsync; .gitignore does not apply."""
    assert "independent" in DEFAULT_RSYNC_EXCLUDES
    assert "unused" in DEFAULT_RSYNC_EXCLUDES
    assert "build" in DEFAULT_RSYNC_EXCLUDES
    assert ".build" in DEFAULT_RSYNC_EXCLUDES
    assert ".venv-quality" in DEFAULT_RSYNC_EXCLUDES
    assert "independent" in factory_exclude_paths()
    locals_ = set(factory_local_exclude_paths())
    assert ".cursor" in locals_
    assert ".kilo" in locals_
    assert ".github" in locals_
    assert "contracts/zk/.tools" in locals_
    assert "independent" in locals_
    args = rsync_exclude_args()
    excludes = {
        args[i + 1]
        for i in range(len(args) - 1)
        if args[i] == "--exclude"
    }
    assert ".cursor" in excludes
    assert ".kilo" in excludes
    assert ".github" in excludes
    assert "contracts/zk/.tools" in excludes
    assert "data/funnel" in excludes
    assert ".runtime" in excludes
    assert "data/uni_settlements.jsonl" in excludes
    assert "data/water_quality_history.json" in excludes
    assert "independent" in excludes
    assert ".venv-quality" in excludes
    assert "docs/evidence/mcp-sdk-recovery-2026-10-24" in excludes
    assert "docs/evidence/external-presence-2026-10-24" in excludes
    assert "artifacts/security-audit-2026-10-25" in excludes
    assert "artifacts/security-audit-*" in excludes
    assert "docs/security-audit-*" in excludes
    assert "artifacts/security-followup-*" in excludes
    assert "artifacts/x402-paid-volume-*" in excludes
    assert "artifacts/security-bincode-2026-10-25" in excludes
    assert "artifacts/security-migration-2026-10-25" in excludes
    assert "artifacts/quality-audit-2026-10-24" in excludes
    assert "cite-desks" in factory_local_exclude_paths()
    assert "cite-desks" in DEFAULT_RSYNC_EXCLUDES
    assert "cite-desks" in factory_exclude_paths()
    assert "deploy/backup/README.md" in locals_
    assert "deploy/nginx/esim.modelmarket.dev.conf" in locals_
    assert "artifacts/stripe-reversals-sandbox" in locals_
    assert "artifacts/stripe-tax-sandbox" in locals_
    assert "artifacts/histor-zenodo-*" in locals_
    assert "artifacts/histor-web-reader-rollout-2026-12-28" in locals_
    assert "artifacts/independent-start-link-2026-12-22" in locals_
    assert "artifacts/lottery-demo-2026-12-27" in locals_
    assert "artifacts/npm-security-2026-10-28" in locals_
    assert "artifacts/version-lab-studies-2026-12-30" in locals_
    assert "artifacts/version-lab-laptop-2026-12-28" in locals_
    assert "artifacts/version-lab-2026-12-27" in locals_
    assert "artifacts/version-lab-2026-12-26" in locals_
    assert "artifacts/hub-3240-ard10-2026-12-21" in locals_
    assert "artifacts/histor-v2-takeover-2026-12-20" in locals_
    assert "artifacts/*" in locals_
    assert "artifacts/kaggle-histor" in FACTORY_ARTIFACT_KEEP
    assert "artifacts/hub-delivery-record-yutao-*" in locals_
    assert "artifacts/hub-yutao-route-reconciliation-*" in locals_
    assert "artifacts/hub-probe-ms-2026-11-25" in locals_
    assert "artifacts/hub-observed-priorseal-2026-11-11" in locals_
    assert "**/private-review*" in locals_
    assert "**/*correspondence*" in locals_
    assert "**/*.mbox" in locals_
    assert "**/*.eml" in locals_
    assert "scripts/ops/version-lab/edits.jsonl" in locals_
    assert "security/vendor/elliptic/p521-leading-zero.fixture.json" in locals_
    assert "capture-20261229T165918Z" in locals_
    assert "scripts/delivery-survey/buy.jsonl" in locals_
    assert "iphone-awg.conf" in locals_
    assert "killswitch-*.sh" in locals_
    assert "killswitch-on.sh" in locals_
    assert "killswitch-off.sh" in locals_
    assert "data/logos" in locals_
    assert "artifacts" in PUBLIC_FACTORY_ROOTS


def test_satellite_export_includes_provenance():
    paths = set(satellite_export_paths())
    assert "aimarket-hub/plugins/aimarket-provenance" in paths


def test_local_connection_profiles_are_ignored_by_git(tmp_path):
    import subprocess

    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    (tmp_path / ".gitignore").write_bytes((ROOT / ".gitignore").read_bytes())
    profiles = ["sample-mnemosyne-reality.json", "sample-mnemosyne-vless.txt"]
    result = subprocess.run(
        ["git", "-C", str(tmp_path), "-c", "core.excludesFile=/dev/null", "check-ignore",
         "--stdin"], input="\n".join([*profiles, "mnemosyne-example.json"]) + "\n",
        capture_output=True, text=True,
    )
    assert result.stdout.splitlines() == profiles


def test_factory_rsync_omits_internal_evidence_and_keeps_public_content(tmp_path):
    import subprocess

    source = tmp_path / "source"
    target = tmp_path / "export"
    reports = (
        "sample-mnemosyne-reality.json",
        "sample-mnemosyne-vless.txt",
        "docs/growth/publication-2026-10-25/launchgate/article.published.md",
        "artifacts/external-signals-2026-11-09/audience/youtube-public-shorts-summary.json",
        "artifacts/youtube-reshoot-audit-future/frames/preview.jpg",
        "artifacts/quality-audit-2026-10-23/factory-tests.xml",
        "artifacts/quality-audit-2026-10-23/followup/factory-tests.xml",
        "artifacts/quality-audit-2026-10-24/factory-tests.xml",
        "artifacts/oracle-metis-rollout-2026-10-28/postdeploy-install/cache/ssh.py",
        "artifacts/system-verification-2026-10-28/python/gateway/mcp.stderr.log",
        "artifacts/external-deep-2026-10-29/social/identity-search-log.json",
        "docs/growth/publication-2026-10-25/launchgate/prepare_blog.py",
        "docs/evidence/histor-full-observations-2026-10-27/hub/baseline-wire.json",
        "docs/evidence/histor-full-observations-2026-10-27/hub/recheck-wire.json",
        "docs/evidence/histor-release-0.4.2-2026-10-27/release.json",
        "docs/evidence/histor-release-0.4.2-2026-10-27/sandboxes.json",
        "artifacts/security-rollout-2026-10-30/admin-inventory.txt",
        "artifacts/hub-delivery-record-yutao-2026-12-31/README.md",
        "artifacts/hub-3269-2026-12-25/tree/app/aimarket_hub/crawler.py",
        "artifacts/hub-yutao-route-reconciliation-2026-11-24/private-review.txt",
        "artifacts/hub-probe-ms-2026-11-25/README.md",
        "artifacts/hub-observed-priorseal-2026-11-11/ROLLOUT.md",
        "artifacts/hub-outside-records-2026-11-14/README.md",
        "docs/evidence/fleet-cleanup-2026-10-29/snapshot.json",
        "docs/evidence/fleet-resource-check-2026-10-29/collect.py",
        "docs/evidence/external-use-pass4-2026-10-30/social/lobsters-native-stories.html",
        "docs/evidence/external-signals-2026-10-30/social/raw/youtube-channel.html",
        "scripts/.mirror-forbidden-hosts",
    )
    for rel in reports:
        path = source / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("<testsuite name='local-audit'/>\n", encoding="utf-8")
    # histor-full-observations-* and external-signals-* are whole-tree omits
    # (publish stall / secret-scan walk); only keep clearly public fixtures here.
    public = {
        "artifacts/kaggle-histor/public-example.txt": "public example\n",
        "docs/product-example.md": "# Product documentation\n",
    }
    for rel, content in public.items():
        path = source / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")

    subprocess.run(
        ["rsync", "-a", "--delete", *rsync_exclude_args(), f"{source}/", f"{target}/"],
        check=True, capture_output=True, text=True, timeout=15,
    )

    assert not (target / "artifacts/quality-audit-2026-10-23").exists()
    assert not (target / "artifacts/quality-audit-2026-10-24").exists()
    for rel in reports:
        assert not (target / rel).exists(), rel
    for rel, content in public.items():
        assert (target / rel).read_text(encoding="utf-8") == content, rel


def test_reused_factory_tree_removes_old_internal_glob_matches(tmp_path):
    internal = (
        "sample-mnemosyne-reality.json",
        "sample-mnemosyne-vless.txt",
        "docs/growth/publication-2026-10-25/launchgate/article.published.md",
        "artifacts/external-signals-2026-11-09/audience/youtube-public-shorts-summary.json",
        "artifacts/youtube-reshoot-audit-future/frames/preview.jpg",
        "artifacts/security-rollout-2026-10-30/inventory.txt",
        "artifacts/hub-delivery-record-yutao-2026-12-31/record.py",
        "artifacts/hub-3269-2026-12-25/tree/app/aimarket_hub/crawler.py",
        "artifacts/hub-yutao-route-reconciliation-2026-11-24/yutao-findings-2026-11-25.md",
        "artifacts/hub-probe-ms-2026-11-25/README.md",
        "artifacts/hub-observed-priorseal-2026-11-11/sellers-after.json",
        "artifacts/hub-outside-records-2026-11-14/prepare.log",
        "docs/evidence/fleet-cleanup-2026-10-29/snapshot.json",
        "docs/evidence/external-signals-2026-10-30/social/raw/page.html",
        "scripts/.mirror-forbidden-hosts",
    )
    for rel in (*internal, ".git/config", "README.md", "artifacts/kaggle-histor/public.txt"):
        p = tmp_path / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("fixture\n")
    purge_factory_local_paths(tmp_path)
    assert all(not (tmp_path / rel).exists() for rel in internal)
    for rel in (".git/config", "README.md", "artifacts/kaggle-histor/public.txt"):
        assert (tmp_path / rel).read_text() == "fixture\n"


def test_factory_purge_refuses_workspace_and_symlink_escape(tmp_path):
    import pytest

    with pytest.raises(ValueError, match="workspace"):
        purge_factory_local_paths(ROOT)
    external = tmp_path / "outside"
    external.mkdir()
    secret = external / "fleet-snapshot.txt"
    secret.write_text("must stay\n")
    tree = tmp_path / "candidate"
    (tree / "docs").mkdir(parents=True)
    (tree / "docs/evidence").symlink_to(external, target_is_directory=True)
    with pytest.raises(ValueError, match="symlink"):
        purge_factory_local_paths(tree)
    assert secret.read_text() == "must stay\n"


def test_rsync_omits_local_environments_and_host_policy_at_any_depth(tmp_path):
    import subprocess

    source = tmp_path / "source"
    dependency_paths = (
        ".venv-test/lib/python3.11/site-packages/cryptography/ssh.py",
        "apps/example/.venv-test/lib/python3.11/site-packages/cryptography/ssh.py",
        ".mirror-forbidden-hosts",
        "scripts/.mirror-forbidden-hosts",
    )
    public_sources = {"app.py": "# application\n", "apps/example/main.py": "# example\n"}
    for rel in dependency_paths:
        path = source / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("# installed dependency snapshot\n", encoding="utf-8")
    for rel, content in public_sources.items():
        path = source / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")

    # Satellite exports use the canonical defaults; factory exports add their
    # own exclusions. Both must omit local environments and private host policy.
    defaults = [part for pattern in DEFAULT_RSYNC_EXCLUDES for part in ("--exclude", pattern)]
    for name, excludes in (("satellite", defaults), ("factory", rsync_exclude_args())):
        target = tmp_path / name
        subprocess.run(
            ["rsync", "-a", *excludes, f"{source}/", f"{target}/"],
            check=True, capture_output=True, text=True, timeout=15,
        )
        for rel in dependency_paths:
            assert not (target / rel).exists(), (name, rel)
        for rel, content in public_sources.items():
            assert (target / rel).read_text(encoding="utf-8") == content, (name, rel)



def test_every_tracked_repo_root_is_classified():
    """A deny-list leaks by omission; this makes a new root an explicit decision.

    plans/, promo/ and .momus/ reached the public mirror because nothing required anyone
    to say whether a new top-level directory was public. Now every tracked root is either
    excluded, a satellite, or named in PUBLIC_FACTORY_ROOTS — or this fails.
    """
    stray = check_roots(ROOT)
    assert not stray, (
        "unclassified repo roots (decide: exclude list, satellite-map.yaml, or "
        f"PUBLIC_FACTORY_ROOTS): {stray}"
    )


def test_root_audit_reads_one_configuration_snapshot(monkeypatch):
    import aicom_publish_config as config

    reads = []

    def excludes():
        reads.append(True)
        return ["satellite-a", "satellite-b"]

    monkeypatch.setattr(config, "factory_exclude_paths", excludes)
    monkeypatch.setattr(config, "_shipped_roots", lambda _: ["satellite-a", "satellite-b", "README.md", "unknown"])
    assert config.check_roots(ROOT) == ["unknown"]
    assert len(reads) == 1


def test_an_untracked_root_is_classified_too(tmp_path):
    """The factory export rsyncs the working tree and the clone runs `git add -A`, so an
    untracked root that .gitignore does not cover ships exactly like a tracked one."""
    import subprocess
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    (tmp_path / "README.md").write_text("x\n", encoding="utf-8")
    subprocess.run(["git", "-C", str(tmp_path), "add", "README.md"], check=True)
    (tmp_path / ".gitignore").write_text("ignored-dir/\n", encoding="utf-8")
    (tmp_path / "ignored-dir").mkdir()
    (tmp_path / "ignored-dir" / "f").write_text("x", encoding="utf-8")
    (tmp_path / ".stray-keys").mkdir()
    (tmp_path / ".stray-keys" / "signing_key").write_text("x", encoding="utf-8")
    stray = check_roots(tmp_path)
    assert ".stray-keys" in stray
    assert "ignored-dir" not in stray


def test_root_classification_is_exhaustive_and_secrets_are_never_public():
    for name in ("independent", "pantheon", "modelmarket-blog", "cite-desks", "attested", "saas-compose.yml", "domain-kit"):
        assert classify_root(name) != "public", name
    assert classify_root("domain-kit") == "excluded"
    assert classify_root("capture-20261229T165918Z") == "excluded"
    assert classify_root(".env") == "excluded"
    assert classify_root("aimarket-hub") == "satellite"
    assert "README.md" in PUBLIC_FACTORY_ROOTS
    assert "attested" not in PUBLIC_FACTORY_ROOTS
    assert "agent-skills" in PUBLIC_FACTORY_ROOTS
    assert "okx-a2mcp" in PUBLIC_FACTORY_ROOTS
    assert "multica" in PUBLIC_FACTORY_ROOTS


def test_factory_publish_overlays_public_cursor_skills():
    """rsync drops .cursor; GitHub clones still need Cursor skills without a copy step."""
    text = (ROOT / "scripts" / "publish_aicom_factory.sh").read_text()
    assert "copy_factory_cursor_skills" in text
    assert "agent-skills/skills" in text
    assert "aimarket-hub-mcp" in text
    assert "warden-mcp-firewall" in text
    assert text.count("copy_factory_cursor_skills") >= 3



# ── Records about a seller who reviews what is published about them ──────────────────────────


def _names() -> list[str]:
    return [name for names in seller_record_names().values() for name in names]


def test_every_registered_seller_has_names_for_the_record_check():
    names = seller_record_names()
    assert names and all(names.values())
    assert {"priorseal", "oracleinsight"} <= set(names["yutao"])


def test_a_new_record_about_a_registered_seller_stops_the_publish(tmp_path):
    files = {
        # by its text, wherever it lies and however the name is cased
        "artifacts/hub-roll-2027-01-05/README.md": "PRIORSEAL answered 402 on 3 of 4 routes\n",
        "docs/notes/mail.txt": "He wrote from OracleInsight.xyz about the 503s\n",
        # by its path alone
        "artifacts/reply-to-yutao-2027-01-05/draft.md": "no name inside\n",
        # a name split across two read blocks is still found
        "artifacts/big/dump.bin": "x" * ((1 << 20) - 4) + "priorseal" + "y" * 100,
        # visible HTML still counts; the same letters inside a screenshot data URI do not
        "docs/encyclopedia/en/index.html":
            "<p>catalog note</p><img src=\"data:image/png;base64,aaaayutaobbbb\">\n",
        "artifacts/kaggle-histor/public.txt": "nothing about any seller\n",
        # listed with its reason
        "scripts/seller_review_registry.json": "PriorSeal oracleinsight imokokok\n",
        "artifacts/hub-3299-2027-01-05/tree/app/aimarket_hub/observed_sellers.py": "# (PriorSeal, 2026-11-10)\n",
        ".git/objects/pack/x": "priorseal inside git's own files is not the tree\n",
    }
    for rel, text in files.items():
        path = tmp_path / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    assert unreviewed_seller_records(tmp_path) == [
        ("artifacts/big/dump.bin", "yutao"),
        ("artifacts/hub-roll-2027-01-05/README.md", "yutao"),
        ("artifacts/reply-to-yutao-2027-01-05/draft.md", "yutao"),
        ("docs/notes/mail.txt", "yutao"),
    ]


def test_the_check_command_refuses_such_a_tree_and_passes_a_clean_one(tmp_path):
    import subprocess

    config = str(ROOT / "scripts" / "aicom_publish_config.py")
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "ok.md").write_text("public text\n", encoding="utf-8")
    clean = subprocess.run([sys.executable, config, "check-seller-records", str(tmp_path)],
                           capture_output=True, text=True, timeout=60)
    assert clean.returncode == 0, clean.stderr
    (tmp_path / "docs" / "note.md").write_text("Insight listing: priorseal.xyz had 4 routes\n", encoding="utf-8")
    refused = subprocess.run([sys.executable, config, "check-seller-records", str(tmp_path)],
                             capture_output=True, text=True, timeout=60)
    assert refused.returncode == 5
    assert "docs/note.md" in refused.stderr and "refusing to publish" in refused.stderr
    (tmp_path / "docs" / "note.md").unlink()
    (tmp_path / "docs" / "page.html").write_text(
        "<p>YuTao reviewed the listing</p>\n", encoding="utf-8")
    visible = subprocess.run([sys.executable, config, "check-seller-records", str(tmp_path)],
                             capture_output=True, text=True, timeout=60)
    assert visible.returncode == 5
    assert "docs/page.html" in visible.stderr
    (tmp_path / "docs" / "page.html").write_text(
        "<img src=\"data:image/png;base64,xxxYuTaoyyy\">\n", encoding="utf-8")
    embedded = subprocess.run([sys.executable, config, "check-seller-records", str(tmp_path)],
                              capture_output=True, text=True, timeout=60)
    assert embedded.returncode == 0, embedded.stderr


def test_the_publish_script_runs_the_check_before_it_exports_or_commits():
    text = (ROOT / "scripts" / "publish_aicom_factory.sh").read_text(encoding="utf-8")
    export, push = text.index('run_factory_seller_records "$TARGET"'), text.index('run_factory_seller_records "$CLONE"')
    assert export < text.index('echo "OK exported factory tree')
    assert push < text.index("git add -A", push)
    assert "check-seller-records" in text


def test_no_tracked_file_that_would_ship_names_a_registered_seller_unreviewed(tmp_path):
    """The repository as it is: every tracked file that names a registered seller is either kept
    out of the public tree or listed with its reason. This is the check a new record fails."""
    import subprocess

    if not (ROOT / ".git").exists():
        return  # an export without history: the publish script has already checked this tree
    grep = ["git", "-C", str(ROOT), "grep", "-l", "-i", "-I", "--untracked", "-F"]
    for name in _names():
        grep += ["-e", name]
    by_text = subprocess.run(grep, capture_output=True, text=True, timeout=120).stdout.splitlines()
    tracked = subprocess.run(["git", "-C", str(ROOT), "ls-files"], capture_output=True, text=True,
                             timeout=120).stdout.splitlines()
    by_path = [f for f in tracked if any(n in f.lower() for n in _names())]
    named = sorted({f for f in (*by_text, *by_path) if (ROOT / f).is_file()})
    assert named, "the registry names a seller that no file mentions: the search is broken"
    source, target = tmp_path / "source", tmp_path / "export"
    target.mkdir()
    for rel in named:
        dest = source / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes((ROOT / rel).read_bytes())
    subprocess.run(["rsync", "-a", "--delete", *rsync_exclude_args(), f"{source}/", f"{target}/"],
                   check=True, capture_output=True, text=True, timeout=120)
    assert unreviewed_seller_records(target) == []


# ── Private correspondence must not reach the public factory ─────────────────────────────────


YUTAO_FOLDER_FIXTURES = (
    "artifacts/hub-delivery-record-yutao-2026-12-31/README.md",
    "artifacts/hub-yutao-route-reconciliation-2026-11-24/private-review.txt",
    "artifacts/hub-probe-ms-2026-11-25/README.md",
    "artifacts/hub-observed-priorseal-2026-11-11/ROLLOUT.md",
)


def _write_tree(root, files: dict[str, str]) -> None:
    for rel, text in files.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")


def test_private_review_txt_stops_the_publish(tmp_path):
    _write_tree(tmp_path, {
        "docs/product.md": "public documentation\n",
        "docs/private-review.txt": "route-level notes for a seller\n",
        "notes/Private Review.md": "same class, spaced name\n",
    })
    hits = dict(private_correspondence_hits(tmp_path))
    assert "docs/private-review.txt" in hits
    assert "notes/Private Review.md" in hits
    assert "docs/product.md" not in hits


def test_the_four_yutao_folders_stop_the_publish(tmp_path):
    files = {rel: "private pack\n" for rel in YUTAO_FOLDER_FIXTURES}
    files["artifacts/kaggle-histor/public.txt"] = "public notebook fixture\n"
    files["README.md"] = "factory readme\n"
    _write_tree(tmp_path, files)
    hits = {rel for rel, _reason in private_correspondence_hits(tmp_path)}
    for rel in YUTAO_FOLDER_FIXTURES:
        assert rel in hits, rel
        folder = rel.split("/", 2)[1]
        assert f"artifacts/{folder}" in hits
    assert "artifacts/kaggle-histor/public.txt" not in hits
    assert "README.md" not in hits
    assert YUTAO_PRIVATE_FACTORY_FOLDERS


def test_correspondence_and_mailbox_dumps_stop_the_publish(tmp_path):
    _write_tree(tmp_path, {
        "docs/owner-correspondence.md": "mail thread\n",
        "data/mailbox-dump.txt": "inbox export\n",
        "inbox/thread.mbox": "From: a@example.test\n",
        "inbox/note.eml": "From: a@example.test\n",
        "artifacts/seller-review-2027-01-05/README.md": "review pack\n",
        "artifacts/kaggle-histor/notebook.ipynb": "{}\n",
        "okx-a2mcp/src/web/review.js": "// public review page\n",
    })
    hits = {rel for rel, _reason in private_correspondence_hits(tmp_path)}
    assert "docs/owner-correspondence.md" in hits
    assert "data/mailbox-dump.txt" in hits
    assert "inbox/thread.mbox" in hits
    assert "inbox/note.eml" in hits
    assert "artifacts/seller-review-2027-01-05/README.md" in hits
    assert "artifacts/kaggle-histor/notebook.ipynb" not in hits
    assert "okx-a2mcp/src/web/review.js" not in hits


def test_the_correspondence_check_command_refuses_and_passes(tmp_path):
    import subprocess

    config = str(ROOT / "scripts" / "aicom_publish_config.py")
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "ok.md").write_text("public text\n", encoding="utf-8")
    clean = subprocess.run(
        [sys.executable, config, "check-private-correspondence", str(tmp_path)],
        capture_output=True, text=True, timeout=60,
    )
    assert clean.returncode == 0, clean.stderr
    (tmp_path / "docs" / "private-review.txt").write_text("not for GitHub\n", encoding="utf-8")
    refused = subprocess.run(
        [sys.executable, config, "check-private-correspondence", str(tmp_path)],
        capture_output=True, text=True, timeout=60,
    )
    assert refused.returncode == 6
    assert "docs/private-review.txt" in refused.stderr
    assert "refusing to publish" in refused.stderr
    yutao = tmp_path / "artifacts" / "hub-yutao-route-reconciliation-2026-11-24"
    yutao.mkdir(parents=True)
    (yutao / "routes.csv").write_text("route,status\n", encoding="utf-8")
    refused_folder = subprocess.run(
        [sys.executable, config, "check-private-correspondence", str(tmp_path)],
        capture_output=True, text=True, timeout=60,
    )
    assert refused_folder.returncode == 6
    assert "hub-yutao-route-reconciliation-2026-11-24" in refused_folder.stderr


def test_the_publish_script_runs_the_correspondence_check_before_export_or_commit():
    text = (ROOT / "scripts" / "publish_aicom_factory.sh").read_text(encoding="utf-8")
    export = text.index('run_factory_private_correspondence "$TARGET"')
    push = text.index('run_factory_private_correspondence "$CLONE"')
    assert export < text.index('echo "OK exported factory tree')
    assert push < text.index("git add -A", push)
    assert "check-private-correspondence" in text
    # Existing gates stay in place.
    assert 'run_factory_seller_records "$TARGET"' in text
    assert 'run_factory_seller_records "$CLONE"' in text
    assert "run_factory_gitleaks" in text
    assert "check-seller-records" in text


def test_rsync_drops_private_review_and_the_yutao_folders(tmp_path):
    import subprocess

    source, target = tmp_path / "source", tmp_path / "export"
    reports = (
        *YUTAO_FOLDER_FIXTURES,
        "docs/private-review.txt",
        "artifacts/seller-review-2026-11-14/README.md",
        "mail/thread.mbox",
    )
    public = {
        "artifacts/kaggle-histor/public-example.txt": "public example\n",
        "docs/product-example.md": "# Product documentation\n",
        "tests/test_aicom_factory_publish.py": "# names private-review.txt in assertions\n",
    }
    _write_tree(source, {rel: "private\n" for rel in reports})
    _write_tree(source, public)
    subprocess.run(
        ["rsync", "-a", "--delete", *rsync_exclude_args(), f"{source}/", f"{target}/"],
        check=True, capture_output=True, text=True, timeout=15,
    )
    for rel in reports:
        assert not (target / rel).exists(), rel
    for rel, content in public.items():
        assert (target / rel).read_text(encoding="utf-8") == content, rel
    assert private_correspondence_hits(target) == []


def test_the_intended_factory_tree_has_no_private_correspondence(tmp_path):
    """The working tree as factory publish would trim it: correspondence stays on Gitea."""
    import subprocess

    if not (ROOT / ".git").exists():
        return
    target = tmp_path / "export"
    target.mkdir()
    subprocess.run(
        ["rsync", "-a", "--delete", *rsync_exclude_args(), f"{ROOT}/", f"{target}/"],
        check=True, capture_output=True, text=True, timeout=180,
    )
    purge_factory_local_paths(target)
    hits = private_correspondence_hits(target)
    assert hits == [], hits
    letters = letter_hits(target)
    assert letters == [], letters
    for folder in (
        "artifacts/hub-delivery-record-yutao-2026-12-31",
        "artifacts/hub-yutao-route-reconciliation-2026-11-24",
        "artifacts/hub-probe-ms-2026-11-25",
        "artifacts/hub-observed-priorseal-2026-11-11",
    ):
        assert not (target / folder).exists(), folder
        assert (ROOT / folder).exists(), f"Gitea copy must stay: {folder}"
    assert (ROOT / "artifacts/hub-yutao-route-reconciliation-2026-11-24/private-review.txt").is_file()


LETTER = """# Notes

Hi Jordan,

Thank you for the log excerpt. We will compare it with ours.

Best regards,
Sam
"""


def test_a_letter_in_an_ordinary_readme_stops_the_publish(tmp_path):
    """A mail pasted into README.md is found by its text, not by the file's name."""
    _write_tree(tmp_path, {
        "docs/evidence/example-2027-01-02/README.md": LETTER,
        "docs/quoted.md": "As received:\n\n> Dear Jordan Example,\n>\n> Text.\n>\n> Thanks,\n> Sam\n",
        "docs/page.html": "<p>Hi Jordan,</p><p>Text.</p><p>Best,<br>Sam</p>",
        "docs/russian.md": "Здравствуйте, Иван!\n\nТекст.\n\nС уважением,\nСэм\n",
        "docs/thread.txt": "From: Jordan <jordan@example.test>\nDate: Mon, 4 Jan 2027\nSubject: logs\n\ntext\n",
        "docs/notes.md": "Reply draft: the owner " "sends it in the same " "thread.\n",
        "docs/notes.ru.md": "Ответ продавцу " "отправляет владелец.\n",
    })
    hits = {rel.rsplit(":", 1)[0] for rel, _why in letter_hits(tmp_path)}
    assert hits == {p.relative_to(tmp_path).as_posix() for p in tmp_path.rglob("*") if p.is_file()}


def test_ordinary_documents_are_not_letters(tmp_path):
    _write_tree(tmp_path, {
        "docs/greeting.md": "Hi there,\n\nThis page explains the kit.\n\nThanks,\nThe team\n",
        "docs/template.md": "Hi Jordan,\n\nan example without a closing.\n",
        "docs/mail-feature.md": "ARGUS reads mail from your mailbox and drafts a reply. Report privately by email.\n",
        "docs/roles.ru.md": "- Черновики никому не отправляй: их отправляет владелец, если решит.\n",
        "src/letter.py": "TEXT = \"\"\"\n" + LETTER + "\"\"\"\n",
    })
    assert letter_hits(tmp_path) == []


def test_a_letter_is_public_only_with_an_entry_that_says_why(tmp_path):
    import subprocess

    _write_tree(tmp_path, {rel: LETTER for rel in (
        "docs/malware-feed-accuracy.md", "docs/malware-feed-accuracy.ru.md")})
    assert letter_hits(tmp_path) == []
    assert all(reason.strip() for reason in LETTERS_PUBLIC.values())
    _write_tree(tmp_path, {"docs/other.md": LETTER})
    refused = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "aicom_publish_config.py"), "check-private-correspondence", str(tmp_path)],
        capture_output=True, text=True, timeout=60,
    )
    assert refused.returncode == 6
    assert "docs/other.md:3" in refused.stderr
    assert "LETTERS_PUBLIC" in refused.stderr


def test_every_mirror_runs_the_correspondence_check_before_its_first_commit():
    text = (ROOT / "scripts" / "mirror_satellites.sh").read_text(encoding="utf-8")
    body = text[text.index("\n_commit_and_push() ("):]
    assert body.index('check-private-correspondence "$clone"') < body.index("\n  git add -A\n")
    site = (ROOT / "scripts" / "publish_github_io.sh").read_text(encoding="utf-8")
    assert site.index("check-private-correspondence") < site.index("git add -A")


def test_a_note_about_a_private_mail_is_found_in_data_and_code_too(tmp_path):
    """Not only documents: a registry, a source comment."""
    at, by = "E-mail to our " + "contact address", "mail " + "of 2026-11-07"
    _write_tree(tmp_path, {
        "scripts/registry.json": '{"answered": "' + at + ', 15 November: wait for approval"}\n',
        "deploy/witnesses.json": '{"source": "the operator, ' + by + '"}\n',
        "src/gate.py": "# what he " + "wrote by mail, his refusal\n",
        "src/letter.py": "TEXT = \"\"\"\n" + LETTER + "\"\"\"\n",
        "data/plain.json": '{"kind": "mail", "text": "an email of the customer, 2026-11-07"}\n',
    })
    assert {rel.rsplit(":", 1)[0] for rel, _why in letter_hits(tmp_path)} == {
        "scripts/registry.json", "deploy/witnesses.json", "src/gate.py"}


def test_the_public_seller_registry_says_nothing_about_private_mail():
    registry = json.loads((ROOT / "scripts/seller_review_registry.json").read_text(encoding="utf-8"))
    for seller in registry["sellers"].values():
        assert "answered" not in seller and seller["asked"].startswith("alexar76/")
