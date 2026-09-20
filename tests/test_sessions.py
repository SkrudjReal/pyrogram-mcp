import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from core.runtime import Runtime, SessionRuntime
from core.service.sessions import SessionProfile, existing_profiles, save_profile


class SessionTests(unittest.TestCase):
    def test_profiles_and_runtime_selection(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "core" / "sessions").mkdir(parents=True)
            profile = SessionProfile("second", "+100")
            save_profile(root, profile)
            (root / "core" / "sessions" / "second.session").touch()

            self.assertEqual(existing_profiles(root), [profile])
            first = SessionRuntime("first", object(), object(), SimpleNamespace(id=1))
            second = SessionRuntime("second", object(), object(), SimpleNamespace(id=2))
            runtime = Runtime({"first": first, "second": second}, default_session="first")
            self.assertIs(runtime.resolve("second"), second)
            self.assertIs(runtime.resolve().client, first.client)


if __name__ == "__main__":
    unittest.main()
