"""The findings the README states, asserted against the engine."""

from __future__ import annotations

import posixpath
import shutil
import tempfile

import explore as E
import pytest


def test_absolute_second_argument_discards_the_base() -> None:
    assert posixpath.join("/srv/uploads", "/etc/passwd") == "/etc/passwd"
    assert E.where("os.path.join (posix)", posixpath.join(E.BASE, "/etc/passwd")) == "escapes"


def test_prefix_check_passes_a_sibling_folder() -> None:
    g = E.GUARDS["startswith(base) on normpath"]
    assert g("/srv/uploads", "../uploads-old/secret.txt")
    assert not E.GUARDS["commonpath on normpath"]("/srv/uploads", "../uploads-old/secret.txt")


def test_backslash_is_a_filename_on_posix_and_a_separator_on_windows() -> None:
    m = E.joiner_matrix()["backslash traversal"]
    assert m["os.path.join (posix)"]["where"] == "inside"
    assert m["ntpath.join (Windows)"]["where"] == "escapes"


def test_only_resolve_catches_the_symlink() -> None:
    root = tempfile.mkdtemp()
    try:
        base = E.make_tree(root)
        assert not E.truth(base, "shared/secret.txt")
        for g in ("commonpath on normpath", "werkzeug safe_join"):
            if g in E.GUARDS:
                assert E.GUARDS[g](base, "shared/secret.txt"), g
        assert not E.GUARDS["resolve().is_relative_to"](base, "shared/secret.txt")
    finally:
        shutil.rmtree(root)


def test_stream_numbers() -> None:
    g = E.study()["guards"]
    esc = {k: E.slipped(v, g["truth"]) for k, v in g["guards"].items()}
    assert esc["startswith(base) on join"] == (312, 0)
    assert esc["startswith(base) on normpath"] == (124, 0)
    assert esc["reject '..' and leading /"] == (69, 123)
    assert esc["resolve().is_relative_to"] == (0, 0)


def test_urljoin_drops_last_segment_without_trailing_slash() -> None:
    m = E.url_matrix()
    assert m["base without slash"]["urllib urljoin"]["result"] == "https://cdn.example.com/logo.png"
    assert m["protocol-relative"]["urllib urljoin"]["where"] == "other host"


@pytest.mark.skipif(not E.node_available(), reason="node needed")
def test_node_path_join_keeps_absolute_second_argument_inside() -> None:
    out = E.run_node([["/srv/uploads", "/etc/passwd"]], [])["paths"][0]
    assert out["node path.join"] == "/srv/uploads/etc/passwd"
    assert out["node path.resolve"] == "/etc/passwd"
