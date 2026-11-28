"""MIME header folding encoder.

This package provides functions to fold long email header lines according to
RFC 5322, using both simple whitespace folding and RFC 2047 encoded-word
folding when non-ASCII characters are present.
"""

from .core import fold_header, fold_header_with_encoding

__all__ = ["fold_header", "fold_header_with_encoding"]
