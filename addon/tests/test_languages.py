"""Tests of the addons that install per language, with a fixture addon."""

from __future__ import annotations

import unittest

from test_addon import Case, put

ADDON = "polyglot"
COMMON = f"scripts/{ADDON}/common.sh"
ALPHA = f"scripts/{ADDON}/alpha.txt"
BETA = f"scripts/{ADDON}/beta.txt"


class LanguagesTest(Case):
    def setUp(self) -> None:
        super().setUp()
        self.make(ADDON, {COMMON: "common\n"})
        folder = self.skill / "addons" / ADDON / "languages"
        put(folder / "alpha" / ALPHA, "alpha\n")
        put(folder / "beta" / BETA, "beta\n")

    def check_installed(self, *languages: str) -> None:
        paths = {"alpha": ALPHA, "beta": BETA}
        expected = {COMMON, *(paths[language] for language in languages)}
        entry = self.manifest()["victormarcias"]["addons"][ADDON]
        self.assertEqual(entry["languages"], list(languages))
        self.assertEqual(set(entry["files"]), expected)
        for path in (COMMON, ALPHA, BETA):
            self.assertEqual((self.repo / path).is_file(), path in expected, path)

    def test_installs_only_the_chosen_language(self) -> None:
        for language in ("alpha", "beta"):
            with self.subTest(language=language):
                self.addon("install", ADDON, "--language", language)
                self.check_installed(language)
                self.addon("remove", ADDON)

    def test_asks_which_languages_when_none_is_chosen(self) -> None:
        before = self.state()
        output = self.addon("install", ADDON, code=3)
        self.assertIn("language alpha\nlanguage beta\n", output)
        self.assertEqual(self.state(), before)

    def test_a_later_install_only_adds(self) -> None:
        self.addon("install", ADDON, "--language", "beta")
        folder = self.skill / "addons" / ADDON / "languages"
        put(folder / "beta" / BETA, "newer\n")
        self.addon("install", ADDON, "--language", "alpha")
        self.check_installed("alpha", "beta")
        self.assertEqual((self.repo / BETA).read_text(), "newer\n")
        once = self.state()
        self.addon("install", ADDON)
        self.assertEqual(self.state(), once)

    def test_remove_takes_everything_out(self) -> None:
        before = self.state()
        self.addon("install", ADDON, "--language", "alpha", "--language", "beta")
        self.addon("remove", ADDON)
        self.assertEqual(self.state(), before)

    def test_refuses_a_language_it_cannot_install(self) -> None:
        before = self.state()
        output = self.addon("install", ADDON, "--language", "gamma", code=1)
        self.assertIn("does not support gamma", output)
        output = self.addon("install", "demo", "--language", "alpha", code=1)
        self.assertIn("has no languages", output)
        self.assertEqual(self.state(), before)

    def test_an_addon_without_languages_records_none(self) -> None:
        self.addon("install", "demo")
        entry = self.manifest()["victormarcias"]["addons"]["demo"]
        self.assertEqual(sorted(entry), ["files", "version"])

    def test_refuses_the_same_path_in_two_folders(self) -> None:
        folder = self.skill / "addons" / ADDON / "languages"
        put(folder / "alpha" / COMMON, "again\n")
        output = self.addon("install", ADDON, "--language", "alpha", code=1)
        self.assertIn("ships the same path twice", output)


if __name__ == "__main__":
    unittest.main()
