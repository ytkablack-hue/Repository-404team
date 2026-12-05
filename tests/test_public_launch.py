"""Публичный запуск не должен использовать рабочую базу или занятый порт локального MVP."""
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import serve_public


class PublicLaunchChecks(unittest.TestCase):
    def test_separate_database_and_loopback(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            dist = root / "frontend" / "dist"
            dist.mkdir(parents=True)
            (dist / "index.html").write_text("<html></html>", encoding="utf-8")
            with patch.object(serve_public, "ROOT", root), patch.object(sys, "argv", ["serve_public.py", "--no-build", "--port", "8080"]), patch.dict(os.environ, {"ECODISPATCH_DB": str(root / "work.sqlite3")}), patch.object(serve_public.subprocess, "run") as run:
                serve_public.main()
            run.assert_called_once()
            args, kwargs = run.call_args
            self.assertIn("127.0.0.1", args[0])
            self.assertIn("8080", args[0])
            self.assertEqual(kwargs["env"]["ECODISPATCH_DB"], str(root / "greenpulse-public.sqlite3"))
            self.assertNotEqual(kwargs["env"]["ECODISPATCH_DB"], str(root / "work.sqlite3"))

    def test_no_build_requires_built_index(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(serve_public, "ROOT", Path(folder)), patch.object(sys, "argv", ["serve_public.py", "--no-build"]), patch.object(serve_public.subprocess, "run") as run:
            with self.assertRaises(SystemExit):
                serve_public.main()
            run.assert_not_called()
