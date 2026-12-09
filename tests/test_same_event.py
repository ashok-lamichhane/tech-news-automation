"""Checks for duplicate-story detection. Run: python -m unittest discover tests"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import select_news as S  # noqa: E402

# a few unrelated headlines so word rarity is computed against a realistic day
BACKGROUND = ["Nepal budget passes", "Ncell profit up", "Google earnings rise", "Apple stock falls",
              "New phone review", "AI chip demand", "Startup raises seed round", "Bank launches mobile app",
              "Telecom regulator issues notice", "Electric car sales grow", "Satellite internet approved",
              "Data center opens", "Robot vacuum tested", "Laptop prices drop", "Streaming service adds games",
              "विद्युतीय सवारी बिक्री बढ्यो", "बैंकको नाफा घट्यो", "मोबाइल एप सार्वजनिक", "इन्टरनेट सेवा अवरुद्ध",
              "शिक्षा मन्त्रालयको निर्देशन"]


def same(a, b):
    stories = [{"title": t, "summary": ""} for t in [a, b] + BACKGROUND]
    fps = S.fingerprints(stories)
    return S.same_event(fps[0], fps[1])


class SameEvent(unittest.TestCase):
    def test_same_event_different_wording(self):
        self.assertTrue(same("Anthropic bans using Claude to break widely used cryptography",
                             "Anthropic restricts Claude AI models from being used to break cryptography"))
        self.assertTrue(same("Spotify to cut 5% of its workforce",
                             "Spotify is cutting 5 percent of its global workforce"))

    def test_english_and_nepali(self):
        self.assertTrue(same("Ncell raises data prices by 10%", "एनसेलले डाटाको मूल्य १० प्रतिशत बढायो"))

    def test_nepali_word_endings(self):
        # real headlines from two outlets about the same speech
        self.assertTrue(same("हामी नयाँ प्रविधिका उपभोक्तामा मात्र सीमित रहनुहुँदैनः सञ्चारमन्त्री डा. तिमिल्सिना",
                             "प्रविधिको उपभोक्ता मात्र होइन, उत्पादक र निर्यातकर्ता बन्ने आकांक्षा राख्नुपर्छ : सञ्चारमन्त्री तिमिल्सिना"))

    def test_different_countries(self):
        self.assertFalse(same("TikTok first company to be fined under Australia's social media ban",
                              "UK to implement under-16 social media ban in May 2027"))

    def test_shared_year_or_single_word_is_not_enough(self):
        self.assertFalse(same("Vevo is shutting down in 2027", "UK to implement under-16 social media ban in May 2027"))
        self.assertFalse(same("Tech Life", "Citizen Life Completes AML/CFT Training Across Five Regions"))

    def test_company_and_its_product_count_once(self):
        self.assertFalse(same("Google launches Gemini 3 model", "YouTube adds new comment filters"))
        self.assertFalse(same("Apple unveils iPhone 18 in September event", "Samsung unveils Galaxy S27 in September event"))

    def test_clusters_are_transitive(self):
        titles = ["Anthropic bans Claude from breaking encryption",
                  "Anthropic restricts Claude models from cracking encryption",
                  "Anthropic restricts Claude models over hostile math"]
        ev = S.event_clusters(S.fingerprints([{"title": t, "summary": ""} for t in titles + BACKGROUND]))
        self.assertEqual(len(set(ev[:3])), 1)


if __name__ == "__main__":
    unittest.main()
