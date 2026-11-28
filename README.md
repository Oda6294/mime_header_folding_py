# mime_header_folding_py

Folds long email header lines according to RFC 5322, using both simple and RFC 2047 encoded-word folding.

## Usage

```python
from mime_header_folding_py import fold_header, fold_header_with_encoding

# Simple folding: breaks at whitespace to keep lines <= 78 characters.
value = "This is a long header value that should be folded across multiple lines to comply with RFC 5322."
print(fold_header(value))

# Encoded-word folding: encodes non-ASCII words as RFC 2047 encoded-words.
value = "Héllo wörld with some non-ASCII characters that need encoding."
print(fold_header_with_encoding(value))
```

## Why this library exists

Email headers are limited to 78 characters per line (excluding CRLF) by RFC 5322. When a header value is longer, it must be folded at whitespace, with continuation lines starting with a space. If the value contains non-ASCII characters, those characters cannot appear directly in the header; they must be encoded using RFC 2047 encoded-words. This library provides two functions to handle these cases without pulling in a full email parsing library.

The trade-off: we treat the header value as a sequence of whitespace-separated words. This is a simplification that works for most unstructured header fields (like Subject or Comments) but does not attempt to parse structured fields (like address lists) where commas or quotes have special meaning. If you need to fold structured headers, you should use a dedicated library.

## Awkward edge

If a single word (after encoding, if applicable) is longer than the maximum line length, it cannot be folded. In that case, `fold_header` leaves the long token on its own line (which exceeds the limit), while `fold_header_with_encoding` raises a `ValueError` because an encoded-word cannot be split and must fit within the line length.
