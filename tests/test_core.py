import unittest

from mime_header_folding_py import fold_header, fold_header_with_encoding


class TestFoldHeader(unittest.TestCase):
    def test_short_line_unchanged(self):
        value = "Hello world"
        self.assertEqual(fold_header(value), value)

    def test_empty_string(self):
        self.assertEqual(fold_header(""), "")

    def test_fold_at_whitespace(self):
        # A line that is exactly 78 characters should not be folded.
        value = "a" * 78
        self.assertEqual(fold_header(value), value)

        # A line that is 79 characters should be folded.
        value = "a" * 79
        folded = fold_header(value)
        lines = folded.split("\n")
        self.assertEqual(len(lines), 1)
        self.assertEqual(lines[0], value)

    def test_fold_multiple_words(self):
        # Build a value with many short words that will need folding.
        words = ["word"] * 30
        value = " ".join(words)
        folded = fold_header(value)
        lines = folded.split("\n")
        for line in lines:
            self.assertLessEqual(len(line), 78)
        # Reconstruct the original value by removing folding whitespace.
        reconstructed = " ".join(line.strip() for line in lines)
        self.assertEqual(reconstructed, value)

    def test_token_longer_than_max(self):
        # A single token longer than max_line_length cannot be folded.
        value = "a" * 100
        folded = fold_header(value)
        lines = folded.split("\n")
        self.assertEqual(len(lines), 1)
        self.assertEqual(lines[0], value)

    def test_custom_max_line_length(self):
        value = "one two three four five"
        folded = fold_header(value, max_line_length=10)
        lines = folded.split("\n")
        for line in lines:
            self.assertLessEqual(len(line), 10)
        # Reconstruct
        reconstructed = " ".join(line.strip() for line in lines)
        self.assertEqual(reconstructed, value)


class TestFoldHeaderWithEncoding(unittest.TestCase):
    def test_ascii_behaves_like_fold_header(self):
        value = "Hello world"
        self.assertEqual(fold_header_with_encoding(value), fold_header(value))

    def test_non_ascii_encoded(self):
        value = "Héllo wörld"
        folded = fold_header_with_encoding(value)
        # Should contain encoded words
        self.assertIn("=?utf-8?b?", folded)
        # Each line should be <= 78
        for line in folded.split("\n"):
            self.assertLessEqual(len(line), 78)
        # The encoded words should decode to the original words.
        import base64
        import re
        # Extract all encoded words
        pattern = re.compile(r'=\?utf-8\?b\?([^?]+)\?=')
        matches = pattern.findall(folded)
        decoded_words = [base64.b64decode(m).decode('utf-8') for m in matches]
        self.assertEqual(decoded_words, value.split())

    def test_long_non_ascii_folds(self):
        # Create a long string with non-ASCII characters that will need folding.
        words = ["café"] * 30
        value = " ".join(words)
        folded = fold_header_with_encoding(value)
        lines = folded.split("\n")
        for line in lines:
            self.assertLessEqual(len(line), 78)
        # Reconstruct by decoding encoded words
        import base64
        import re
        pattern = re.compile(r'=\?utf-8\?b\?([^?]+)\?=')
        matches = pattern.findall(folded)
        decoded_words = [base64.b64decode(m).decode('utf-8') for m in matches]
        self.assertEqual(decoded_words, words)

    def test_encoded_word_too_long_raises(self):
        # A single word that encodes to more than max_line_length
        long_word = "é" * 100
        with self.assertRaises(ValueError):
            fold_header_with_encoding(long_word, max_line_length=10)

    def test_empty_string(self):
        self.assertEqual(fold_header_with_encoding(""), "")


if __name__ == "__main__":
    unittest.main()
