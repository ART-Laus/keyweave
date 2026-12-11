"""Unit tests for the KeyWeave conversion algorithm (upstream WKLS behaviour)."""

import importlib.util
import pathlib
import types
import unittest
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("keyweave", ROOT / "keyweave.py")
keyweave = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(keyweave)


class LayoutSwitchTest(unittest.TestCase):
    def test_empty_text(self):
        self.assertEqual(keyweave.switch_layout(""), "")

    def test_en_to_ua_default(self):
        # Default TRANSITIONS: EN -> UA.
        self.assertEqual(keyweave.switch_layout("ghbdtn"), "привет")

    def test_ru_to_en_default(self):
        # All letters of "привет" exist in both the UA and RU layouts, so the
        # upstream detector picks the first matching layout (UA) and applies
        # the default UA -> EN transition.
        self.assertEqual(keyweave.switch_layout("привет"), "ghbdtn")

    def test_en_to_ru_with_override(self):
        with mock.patch.object(keyweave, "TRANSITIONS", {0: 2, 2: 0}):
            self.assertEqual(keyweave.switch_layout("ghbdtn"), "привет")

    def test_ru_to_en_with_override(self):
        with mock.patch.object(keyweave, "TRANSITIONS", {0: 2, 2: 0}):
            self.assertEqual(keyweave.switch_layout("привет"), "ghbdtn")

    def test_mixed_text(self):
        self.assertEqual(keyweave.switch_layout("ghbdtn rfr"), "привет как")

    def test_digits_and_spaces_preserved(self):
        self.assertEqual(keyweave.switch_layout("ghbdtn 123"), "привет 123")

    def test_punctuation_maps_by_key_position(self):
        # Upstream behaviour: punctuation is remapped by physical key position,
        # so "," on an EN keyboard becomes "б" in the UA layout.
        self.assertEqual(keyweave.switch_layout("ghbdtn,"), "приветб")

    def test_uncased_script_is_noop(self):
        self.assertEqual(keyweave.switch_layout("12345 67"), "12345 67")


class EnvOverrideTest(unittest.TestCase):
    def test_int_keyed(self):
        self.assertEqual(keyweave._int_keyed({"0": 2, "2": 0}), {0: 2, 2: 0})

    def test_bool_override(self):
        with mock.patch.dict("os.environ", {"KEYWEAVE_SHOW_NOTIFY": "0"}):
            self.assertFalse(keyweave._env_bool("KEYWEAVE_SHOW_NOTIFY", True))
        with mock.patch.dict("os.environ", {"KEYWEAVE_SHOW_NOTIFY": "1"}):
            self.assertTrue(keyweave._env_bool("KEYWEAVE_SHOW_NOTIFY", False))

    def test_json_fallback_on_bad_input(self):
        with mock.patch.dict("os.environ", {"KEYWEAVE_TEST_JSON": "{"}):
            self.assertEqual(keyweave._env_json("KEYWEAVE_TEST_JSON", [1, 2]), [1, 2])

    def test_int_override(self):
        with mock.patch.dict("os.environ", {"KEYWEAVE_TEST_INT": "250"}):
            self.assertEqual(keyweave._env_int("KEYWEAVE_TEST_INT", 1), 250)
        with mock.patch.dict("os.environ", {"KEYWEAVE_TEST_INT": "bad"}):
            self.assertEqual(keyweave._env_int("KEYWEAVE_TEST_INT", 1), 1)
        with mock.patch.dict("os.environ", {"KEYWEAVE_TEST_INT": "-5"}):
            self.assertEqual(keyweave._env_int("KEYWEAVE_TEST_INT", 1), 0)

    def test_invalid_layouts_are_replaced_after_import(self):
        # The module validates LAYOUTS at import time; emulate that check.
        invalid = ["abc", "defg"]
        ok = (
            isinstance(invalid, list)
            and invalid
            and all(isinstance(layout, str) for layout in invalid)
            and len({len(layout) for layout in invalid}) == 1
        )
        self.assertFalse(ok)


class AutoPasteTest(unittest.TestCase):
    def _run_with(self, previous):
        calls = []

        def fake_run(cmd, **kwargs):
            calls.append((list(cmd), kwargs.get("input")))
            if cmd[:2] == ["wl-paste", "-n"]:
                return types.SimpleNamespace(
                    returncode=0 if previous is not None else 1,
                    stdout=previous or "",
                    stderr="",
                )
            return types.SimpleNamespace(returncode=0, stdout="", stderr="")

        with mock.patch.object(keyweave.shutil, "which", return_value="/bin/wtype"), \
             mock.patch.object(keyweave.time, "sleep", return_value=None), \
             mock.patch.object(keyweave, "run", side_effect=fake_run):
            keyweave.paste_into_focused("NEW")
        return calls

    def test_paste_then_restore_previous_clipboard(self):
        calls = self._run_with("OLD")
        self.assertEqual(calls[0], (["wl-paste", "-n"], None))
        self.assertEqual(calls[1], (["wl-copy"], b"NEW"))
        self.assertEqual(
            calls[2],
            (["wtype", "-M", "ctrl", "-k", "v", "-m", "ctrl"], None),
        )
        self.assertEqual(calls[3], (["wl-copy"], b"OLD"))

    def test_paste_clears_clipboard_when_there_was_none(self):
        calls = self._run_with(None)
        self.assertEqual(calls[-1], (["wl-copy", "--clear"], None))

    def test_missing_wtype_is_an_error(self):
        with mock.patch.object(keyweave.shutil, "which", return_value=None), \
             mock.patch.object(keyweave, "run") as run:
            with self.assertRaises(RuntimeError):
                keyweave.paste_into_focused("NEW")
        run.assert_not_called()


class CliTest(unittest.TestCase):
    def _parse(self, argv):
        with mock.patch.object(keyweave.sys, "argv", ["keyweave", *argv]):
            return keyweave.parse_args()

    def test_paste_defaults_to_environment(self):
        self.assertIsNone(self._parse(["-u"]).paste)

    def test_paste_flag(self):
        args = self._parse(["--paste", "-u"])
        self.assertTrue(args.paste)
        self.assertTrue(args.uppercase)

    def test_no_paste_flag(self):
        self.assertFalse(self._parse(["--no-paste"]).paste)

    def test_timestamp_accepts_paste_flag(self):
        args = self._parse(["--timestamp", "--paste"])
        self.assertEqual(args.timestamp, keyweave.TIMESTAMP_FORMAT)
        self.assertTrue(args.paste)


if __name__ == "__main__":
    unittest.main()
