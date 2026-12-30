"""What a posting says about German: required, a plus, not mentioned in an English ad, or unclear."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import language_signal  # noqa: E402

EN = "We are looking for a junior analyst to join our team and you will work with the finance department. "
DE = "Wir suchen für unser Team eine Person, die mit uns die Berichte erstellt und unsere Zahlen analysiert. "


class Classify(unittest.TestCase):
    def check(self, text, expected):
        self.assertEqual(language_signal.classify(text)[0], expected, text)

    def test_german_as_a_plus_or_not_needed(self):
        for line in ("Fluent English required; German is a plus.", "Good German skills are a plus, not a must.",
                     "German language skills would be an advantage.", "Knowledge of German is nice to have.",
                     "German is not required.", "Fluency in English; any German is beneficial.",
                     "Deutschkenntnisse sind von Vorteil."):
            with self.subTest(line=line):
                self.check(EN + line, "german-plus")

    def test_german_required(self):
        for line in ("Fluent in German and English.", "Excellent command of German and English, written and spoken.",
                     "German (C1) is required.", "Business fluent German is a must.", "Fluency in both English and German.",
                     "Sehr gute Deutsch- und Englischkenntnisse.", "Du sprichst fließend Deutsch und Englisch.",
                     "Verhandlungssichere Deutschkenntnisse."):
            with self.subTest(line=line):
                self.check(EN + line, "german-required")

    def test_wordings_found_in_real_postings_on_2026_12_11(self):
        for line in ("Sehr gute Deutsch- und Englischkenntnisse (weitere Sprachen sind ein Plus)",
                     "Fluency in both German and English is required (additional language skills are also advantageous)",
                     "Applications without sufficient German language skills may not be considered.",
                     "Language requirements: German (Wiesbaden)", "Starke Kommunikationsfähigkeiten in Deutsch und Englisch.",
                     "Du sprichst Deutsch und Englisch.", "Fundierte Deutschkenntnisse, gute Englischkenntnisse von Vorteil",
                     "Kommunikationsstark (Deutsch/Englisch)", "hervorragenden Deutsch- und Englischkenntnissen"):
            with self.subTest(line=line):
                self.check(EN + line, "german-required")
        self.check(EN + "Business fluent in either English or German.", "english")

    def test_another_language_being_a_plus_does_not_soften_a_german_requirement(self):
        self.check(EN + "Fluent German and English required. French is a plus.", "german-required")

    def test_english_ad_without_a_word_about_german(self):
        self.check(EN + "Excellent English skills.", "english")
        self.check(EN + "We are a German company with an office in Berlin.", "english")

    def test_german_ad_without_a_stated_level_stays_unclear(self):
        self.check(DE + "Du arbeitest gern im Team und bist neugierig.", "unclear")

    def test_the_quote_is_the_sentence_that_decided_it(self):
        cls, quote = language_signal.classify(EN + "German is a plus. We offer coffee.")
        self.assertEqual(quote, "German is a plus.")


if __name__ == "__main__":
    unittest.main()
