"""Core implementation of MIME header folding.

This module implements two folding strategies:

1. Simple folding: break lines at whitespace to keep them under a maximum
   length (default 78 characters). This is suitable for headers that contain
   only ASCII characters.

2. Encoded-word folding: when the header value contains non-ASCII characters,
   each word is encoded as an RFC 2047 encoded-word (using base64 for UTF-8),
   and then the encoded words are folded across lines. This ensures that the
   header can be transmitted over 7-bit clean channels.

The implementation follows the rules in RFC 5322 section 2.2.3 and RFC 2047.
We limit the maximum line length to 78 characters (excluding CRLF) as
recommended, but allow a caller to specify a different limit.

A key decision: we treat the input as a single header value (not including the
header name and colon). The caller is responsible for adding the header name
and the separating colon and space before calling these functions, or for
folding the entire header line. Our functions return the folded value without
the header name.
"""

import base64
import re
from typing import List, Optional

__all__ = ["fold_header", "fold_header_with_encoding"]

# RFC 5322 recommends lines be no more than 78 characters, excluding CRLF.
DEFAULT_MAX_LINE_LENGTH = 78

# RFC 2047 encoded-words have a maximum length of 75 characters including the
# delimiters and encoding. We use a conservative limit to account for the
# "=?utf-8?b?" prefix and "?=" suffix plus the base64 payload.
# The actual encoded word length is: len(prefix) + len(base64) + len(suffix).
# We want the total to be <= 75. So the base64 payload can be at most
# 75 - len("=?utf-8?b?") - len("?=") = 75 - 10 - 2 = 63 characters.
# Base64 encodes 3 bytes into 4 characters, so 63 characters can encode
# at most floor(63/4)*3 = 15*3 = 45 bytes. But to avoid splitting a multi-byte
# UTF-8 character, we split the input into words and encode each word separately.
MAX_ENCODED_WORD_LENGTH = 75

# We split on whitespace to get "words" for encoding. This is a simplification:
# in reality, email headers may have quoted strings or other constructs, but
# for the purpose of folding we treat the value as a sequence of tokens
# separated by whitespace. We preserve the original whitespace between tokens
# when folding simple headers, but for encoded-word folding we replace each
# token with its encoded form and join with a single space.
_WHITESPACE_RE = re.compile(r'(\s+)')


def _is_ascii(s: str) -> bool:
    """Return True if all characters in s are ASCII (code points < 128)."""
    return all(ord(c) < 128 for c in s)


def _encode_word(word: str) -> str:
    """Encode a single word as an RFC 2047 encoded-word using base64 and UTF-8.

    The encoding is "=?utf-8?b?<base64>?=". We assume the word does not contain
    spaces; if it does, the caller should have split it.
    """
    encoded_bytes = base64.b64encode(word.encode('utf-8'))
    encoded_str = encoded_bytes.decode('ascii')
    return f"=?utf-8?b?{encoded_str}?="


def _fold_line(line: str, max_length: int) -> List[str]:
    """Fold a single line at whitespace to keep each line <= max_length.

    Returns a list of lines (without trailing newline). The first line is the
    original line up to the first fold point, subsequent lines are continuation
    lines that start with a space (the folding whitespace).

    If the line cannot be folded because a single token exceeds max_length,
    that token is left on its own line (which may exceed max_length).
    """
    if len(line) <= max_length:
        return [line]

    # Split into tokens and whitespace, preserving the whitespace.
    # We will build lines by adding tokens and whitespace until adding the next
    # token would exceed max_length.
    parts = _WHITESPACE_RE.split(line)
    # parts alternates: token, whitespace, token, whitespace, ...
    # Filter out empty strings that can occur at start/end.
    tokens = []
    for part in parts:
        if part:
            tokens.append(part)

    lines: List[str] = []
    current = ""
    # The first line does not have a leading space. Continuation lines start
    # with a single space, which counts towards the length.
    for token in tokens:
        if not current:
            # Start a new line with this token.
            current = token
        else:
            # Try to add token to current line.
            candidate = current + token
            if len(candidate) <= max_length:
                current = candidate
            else:
                # Need to fold. If current ends with whitespace, we can fold
                # right after it; otherwise, we need to fold before the token.
                # We'll trim trailing whitespace from current and start a new
                # line with a leading space and the token.
                stripped = current.rstrip()
                if stripped:
                    lines.append(stripped)
                else:
                    # Current was all whitespace; just drop it.
                    pass
                # Start new line with a space (folding whitespace) and token.
                current = " " + token
    if current:
        lines.append(current.rstrip())
    return lines


def fold_header(value: str, max_line_length: int = DEFAULT_MAX_LINE_LENGTH) -> str:
    """Fold a header value into multiple lines using simple whitespace folding.

    This function is suitable for header values that contain only ASCII
    characters. It breaks the value at whitespace so that each line (except
    possibly a line containing a single long token) does not exceed
    max_line_length characters. Continuation lines are prefixed with a single
    space, as required by RFC 5322.

    If the value contains non-ASCII characters, this function will still fold
    it, but the result may not be valid for transmission over 7-bit channels.
    Use fold_header_with_encoding for such values.

    Returns the folded value as a string with lines separated by "\n".
    The caller is responsible for converting to CRLF if needed.
    """
    if not value:
        return value
    lines = _fold_line(value, max_line_length)
    return "\n".join(lines)


def fold_header_with_encoding(value: str, max_line_length: int = DEFAULT_MAX_LINE_LENGTH) -> str:
    """Fold a header value using RFC 2047 encoded-words when necessary.

    If the value is entirely ASCII, this function behaves exactly like
    fold_header. If the value contains non-ASCII characters, each whitespace-
    separated word is encoded as an RFC 2047 encoded-word (base64, UTF-8).
    The encoded words are then folded across lines so that no line exceeds
    max_line_length, and continuation lines start with a space.

    Returns the folded value as a string with lines separated by "\n".
    """
    if not value:
        return value

    if _is_ascii(value):
        return fold_header(value, max_line_length)

    # Split into words on whitespace. We preserve the original whitespace
    # structure? For encoded-word folding, we replace each word with an
    # encoded-word and join with a single space. This is a simplification:
    # we lose the original spacing, but RFC 2047 allows folding at any
    # whitespace between encoded-words, and using a single space is common.
    words = value.split()
    if not words:
        return value

    encoded_words = [_encode_word(word) for word in words]

    # Now fold the sequence of encoded words. We join with a single space and
    # fold. However, encoded words must not be split across lines, and the
    # folding whitespace must be between encoded words. We can use the same
    # folding logic as simple folding, but we must ensure that each encoded
    # word itself does not exceed max_line_length (otherwise it cannot be
    # folded). We'll check and raise an error if an encoded word is too long.
    for ew in encoded_words:
        if len(ew) > max_line_length:
            # This should not happen for reasonable max_line_length, but we
            # handle it by raising an error because we cannot fold an encoded
            # word.
            raise ValueError(
                f"Encoded word exceeds maximum line length of {max_line_length}: {ew}"
            )

    # Join encoded words with a space and fold using the simple folding logic.
    # The simple folding logic will break at spaces, which is exactly what we
    # want: it will keep encoded words intact because they contain no spaces.
    joined = " ".join(encoded_words)
    return fold_header(joined, max_line_length)
