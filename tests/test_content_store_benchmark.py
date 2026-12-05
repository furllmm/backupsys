import os
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

from tools.content_corpus import generate_corpus
from tools.content_store_benchmark import run_content_store_benchmark
from tools.content_store_matrix import run_content_store_matrix


class ContentStoreBenchmarkTests(unittest.TestCase):
    def test_real_backup_restore_benchmark_verifies_generated_corpus(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "corpus"
            generate_corpus(source)
            report = run_content_store_benchmark(
                source,
                compression=False,
                chunk_size=64 * 1024,
                whole_file_threshold=32 * 1024,
                sample_size=4096,
            )

        self.assertTrue(report["integrity"]["verified"])
        self.assertEqual(report["benchmark"], "real-backupsys-content-corpus")
        self.assertEqual(report["summary"]["file_count"], 9)
        self.assertGreater(report["summary"]["logical_bytes"], 0)
        self.assertGreater(report["summary"]["repository_bytes"], 0)
        self.assertGreater(report["summary"]["stored_objects"], 0)
        self.assertGreater(report["summary"]["backup_seconds"], 0)
        self.assertGreater(report["summary"]["restore_seconds"], 0)
        self.assertIn("text", report["profile_distribution"]["kinds"])


    def test_rejects_symbolic_links_in_source(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "source"
            source.mkdir()
            target = root / "target.txt"
            target.write_text("link target", encoding="utf-8")
            link = source / "linked.txt"
            try:
                os.symlink(target, link)
            except (OSError, NotImplementedError):
                self.skipTest("symbolic links are unavailable on this platform")

            with self.assertRaisesRegex(ValueError, "symbolic links"):
                run_content_store_benchmark(source)

    def test_matrix_runs_comparable_verified_configurations(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "corpus"
            generate_corpus(source)
            report = run_content_store_matrix(
                str(source),
                chunk_size=64 * 1024,
                whole_file_threshold=32 * 1024,
                sample_size=4096,
            )

        self.assertEqual(report["benchmark"], "real-backupsys-content-matrix")
        self.assertEqual(len(report["results"]), 3)
        self.assertEqual(report["dataset"]["file_count"], 9)
        self.assertEqual(
            [item["configuration"]["engine"] for item in report["results"]],
            ["packed", "packed", "classic"],
        )
        self.assertTrue(all(item["integrity"]["verified"] for item in report["results"]))
        self.assertTrue(all(
            item["summary"]["logical_bytes"] == report["dataset"]["logical_bytes"]
            for item in report["results"]
        ))
        self.assertFalse(report["results"][1]["compression_enabled"])
        self.assertFalse(report["results"][2]["compression_enabled"])

    def test_matrix_rejects_source_changes_between_runs(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "source"
            source.mkdir()
            data = source / "data.txt"
            data.write_text("before", encoding="utf-8")
            original_stat = data.stat()

            def mutate_source(*args, **kwargs):
                data.write_text("changed after benchmark started", encoding="utf-8")
                # Simulate a tool that preserves the visible modification time.
                os.utime(
                    data,
                    ns=(original_stat.st_atime_ns, original_stat.st_mtime_ns),
                )
                return {}

            with patch(
                "tools.content_store_matrix.run_content_store_benchmark",
                side_effect=mutate_source,
            ):
                with self.assertRaisesRegex(RuntimeError, "source dataset changed"):
                    run_content_store_matrix(str(source))

    def test_classic_engine_backup_restore_benchmark(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "corpus"
            generate_corpus(source)
            report = run_content_store_benchmark(
                source,
                engine="classic",
                compression=False,
                chunk_size=64 * 1024,
                whole_file_threshold=32 * 1024,
                sample_size=4096,
            )

        self.assertEqual(report["engine"], "classic")
        self.assertTrue(report["integrity"]["verified"])
        self.assertGreater(report["summary"]["repository_bytes"], 0)
        self.assertGreater(report["summary"]["stored_objects"], 0)



if __name__ == "__main__":
    unittest.main()
