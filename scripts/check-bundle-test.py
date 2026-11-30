#!/usr/bin/env python3
"""Synthetic archives for scripts/check-bundle.py, covering the worker-reader rules it encodes.

Run from the repository root, with no network and nothing written beside this file:

    python3 -I scripts/check-bundle-test.py
"""
import io
import os
import subprocess
import sys
import tarfile
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
CHECKER = os.path.join(HERE, "check-bundle.py")

# Import after the module stopped calling main() on load.
sys.path.insert(0, HERE)
import importlib

check_bundle = importlib.import_module("check-bundle")


def run_archive(build, compressed=1024):
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w") as archive:
        build(archive)
    proc = subprocess.run(
        [sys.executable, "-I", CHECKER, str(compressed)],
        input=buf.getvalue(),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    stdout = proc.stdout.decode()
    stderr = proc.stderr.decode()
    return proc.returncode, stdout, stderr


def add_regular(archive, name, data=b"ok\n"):
    info = tarfile.TarInfo(name)
    info.size = len(data)
    info.type = tarfile.REGTYPE
    archive.addfile(info, io.BytesIO(data))


def add_dir(archive, name):
    info = tarfile.TarInfo(name)
    info.type = tarfile.DIRTYPE
    archive.addfile(info)


def add_symlink(archive, name, target):
    info = tarfile.TarInfo(name)
    info.type = tarfile.SYMTYPE
    info.linkname = target
    archive.addfile(info)


def add_hardlink(archive, name, target):
    info = tarfile.TarInfo(name)
    info.type = tarfile.LNKTYPE
    info.linkname = target
    archive.addfile(info)


class MemberPath(unittest.TestCase):
    def test_rejects_the_archive_root_and_escapes(self):
        self.assertIsNone(check_bundle.member_path("./"))
        self.assertIsNone(check_bundle.member_path("."))
        self.assertIsNone(check_bundle.member_path("/abs"))
        self.assertIsNone(check_bundle.member_path("foo/../bar"))
        self.assertIsNone(check_bundle.member_path("foo//bar"))
        self.assertIsNone(check_bundle.member_path("foo\\bar"))
        self.assertIsNone(check_bundle.member_path("foo\0bar"))
        self.assertEqual(check_bundle.member_path("./lib/Mathlib.olean"), "lib/Mathlib.olean")
        self.assertEqual(check_bundle.member_path("lib/Mathlib.olean/"), "lib/Mathlib.olean")


class ArchiveRules(unittest.TestCase):
    def test_a_plain_tree_is_taken(self):
        def build(archive):
            add_dir(archive, "lib")
            add_regular(archive, "lib/A.olean")
        code, out, err = run_archive(build)
        self.assertEqual(code, 0, err or out)
        self.assertIn("the worker's reader takes it", out)
        self.assertEqual(err, "")

    def test_archive_root_member_is_refused(self):
        def build(archive):
            add_regular(archive, "./")
        code, out, err = run_archive(build)
        self.assertEqual(code, 1)
        self.assertIn("outside its own root", out)

    def test_own_records_are_refused(self):
        def build(archive):
            add_regular(archive, ".imd-bytes")
        code, out, _ = run_archive(build)
        self.assertEqual(code, 1)
        self.assertIn("where the worker keeps its own record", out)

    def test_absolute_symlink_is_refused(self):
        def build(archive):
            add_regular(archive, "file")
            add_symlink(archive, "link", "/etc/passwd")
        code, out, _ = run_archive(build)
        self.assertEqual(code, 1)
        self.assertIn("links outside the archive", out)

    def test_relative_symlink_escape_is_refused(self):
        def build(archive):
            add_dir(archive, "lib")
            add_symlink(archive, "lib/out", "../../etc/passwd")
        code, out, _ = run_archive(build)
        self.assertEqual(code, 1)
        self.assertIn("links outside the archive", out)

    def test_symlink_to_a_missing_member_is_refused(self):
        def build(archive):
            add_symlink(archive, "link", "nowhere")
        code, out, _ = run_archive(build)
        self.assertEqual(code, 1)
        self.assertIn("leads nowhere", out)

    def test_symlink_to_a_held_file_is_taken(self):
        def build(archive):
            add_regular(archive, "file")
            add_symlink(archive, "link", "file")
        code, out, err = run_archive(build)
        self.assertEqual(code, 0, err or out)
        self.assertIn("1 links", out)

    def test_hardlink_must_name_a_file_already_written(self):
        def build(archive):
            add_hardlink(archive, "b", "a")
            add_regular(archive, "a")
        code, out, _ = run_archive(build)
        self.assertEqual(code, 1)
        self.assertIn("which is not a file the archive holds", out)

    def test_hardlink_to_an_earlier_file_is_taken(self):
        def build(archive):
            add_regular(archive, "a", b"hello\n")
            add_hardlink(archive, "b", "a")
        code, out, err = run_archive(build)
        self.assertEqual(code, 0, err or out)

    def test_writing_through_a_symlink_is_refused(self):
        def build(archive):
            add_dir(archive, "lib")
            add_symlink(archive, "lib/dir", "other")
            add_regular(archive, "lib/dir/file")
        code, out, _ = run_archive(build)
        self.assertEqual(code, 1)
        self.assertIn("would be written through a link", out)

    def test_a_device_is_refused(self):
        def build(archive):
            info = tarfile.TarInfo("dev")
            info.type = tarfile.CHRTYPE
            archive.addfile(info)
        code, out, _ = run_archive(build)
        self.assertEqual(code, 1)
        self.assertIn("no prebuilt file holds", out)

    def test_unpack_limit_uses_the_compressed_size(self):
        data = b"x" * 2000

        def build(archive):
            add_regular(archive, "fat", data)

        code, out, _ = run_archive(build, compressed=1)
        # limit = min(48GiB, max(1GiB, 16 * compressed), 24GiB) is always >= 1GiB, so 2000 bytes pass.
        self.assertEqual(code, 0, out)


if __name__ == "__main__":
    unittest.main(verbosity=2)
