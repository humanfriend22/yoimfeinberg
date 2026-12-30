import unittest
from find_meme import classify

CASES = {
    "yo, im feinberg.": "exact",
    "Feinberg if he was a boss:Yo, I'm Feinberg": "exact",
    "YOOO I’M FEINBERG!!": "exact",
    "yo i am feinberg": "exact",
    "yo what's up im feinberg": "no_yo",
    "yo\nim\nfeinberg": "exact",
    "town in Germany: yo I’m friedberg": "berg",
    "yo im fineberg": "berg",
    "yo im fein berg": "berg",
    "hi I'm Feinberg": "no_yo",
    "yo im hungry": "other",
    "Feinberg if he was Santa. Yo I'm Santa": "parody",
    "Yo, I'm Iceberg.": "berg",
    "yo im the future fineberg": "berg",
    "feinberg but hes schizo: yo im totally fine...berg": "berg",
    "yo yo yo im feinberg": "exact",
    "yo feinberg nice run": None,
    "I think im better than feinberg": None,
    "mayo im feinberg": "no_yo",
    "feinberg if he parked illegally: yo, i gotta pay a fineberg": "setup",
    "Feinberg if he was mute:": "setup",
    "Feinburg if he was a mime:": "setup",
    "fein berg if he was a clock: tick tock": "setup",
    "@someone feinberg if he was a ghost: boo": "setup",
    "Feinberg when he sucks: vacuum cleanburg": "setup",
    "If Feinberg was a chest: Closed im Openberg": "setup",
    "Feinburg if he was Ludwig: yo I'm fein wig": "parody",
    "Smallant if he was a store: hi im Mallant": "swap",
    "50:37 feinberg if he was ftumbking": "setup",
    "Fine berg if he was late: sorry": "setup",
    "Feinberg sucks if he was the 6th letter: f": "setup",
    "Lud if he was good": None,
    "i made the \"feinberg if he was a cat\" comment": None,
    "what if he was faster": None,
    "even if he had better luck": None,
    "I think if feinberg was in infumes spot it would be different": None,
    "nobody beats feinberg if he gets god seed": None,
    "": None,
}


class TestClassify(unittest.TestCase):
    def test_cases(self):
        for text, want in CASES.items():
            with self.subTest(text=text):
                self.assertEqual(classify(text), want)


if __name__ == "__main__":
    unittest.main()
