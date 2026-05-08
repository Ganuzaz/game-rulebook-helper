"""Clean up OCR text by removing noise and fixing common errors."""

import re
from typing import List


def clean_ocr_text(text: str) -> str:
    """Clean OCR text by removing noise and fixing common errors.

    Args:
        text: Raw OCR text

    Returns:
        Cleaned text
    """
    if not text:
        return text

    # Split into lines for processing
    lines = text.split('\n')
    cleaned_lines = []

    for line in lines:
        cleaned = clean_line(line)
        if cleaned:
            cleaned_lines.append(cleaned)

    # Join lines and clean up spacing
    result = '\n'.join(cleaned_lines)

    # Remove excessive blank lines
    result = re.sub(r'\n{3,}', '\n\n', result)

    # Fix common OCR errors
    result = fix_common_errors(result)

    return result.strip()


def clean_line(line: str) -> str:
    """Clean a single line of OCR text.

    Args:
        line: Single line of text

    Returns:
        Cleaned line or empty string if garbage
    """
    line = line.strip()

    if not line:
        return ""

    # Skip lines that are mostly non-alphabetic (likely diagram noise)
    alpha_count = sum(1 for c in line if c.isalpha())
    if len(line) > 3 and alpha_count / len(line) < 0.4:
        return ""

    # Skip very short lines with no real words
    words = line.split()
    if len(words) <= 2:
        # Check if any word is a real word (3+ chars, mostly letters)
        real_words = [w for w in words if len(w) >= 3 and sum(c.isalpha() for c in w) / len(w) > 0.6]
        if not real_words:
            return ""

    # Remove isolated single characters (OCR noise)
    # But keep things like "1." or "A)"
    cleaned_words = []
    for word in words:
        # Keep numbered list items
        if re.match(r'^\d+[\.\)]$', word):
            cleaned_words.append(word)
        # Keep lettered list items
        elif re.match(r'^[A-Za-z][\.\)]$', word):
            cleaned_words.append(word)
        # Skip single non-alphanumeric characters
        elif len(word) == 1 and not word.isalnum():
            continue
        # Skip garbage tokens (random symbols)
        elif is_garbage_token(word):
            continue
        else:
            cleaned_words.append(word)

    if not cleaned_words:
        return ""

    return ' '.join(cleaned_words)


def is_garbage_token(word: str) -> bool:
    """Check if a word is likely OCR garbage.

    Args:
        word: Single word to check

    Returns:
        True if likely garbage
    """
    # Clean word for analysis
    clean = re.sub(r'[^\w]', '', word)

    if not clean:
        return True

    # Very short non-words
    if len(clean) <= 2:
        # Allow common short words
        if clean.lower() in ['a', 'i', 'an', 'as', 'at', 'be', 'by', 'do', 'go',
                              'he', 'if', 'in', 'is', 'it', 'me', 'my', 'no', 'of',
                              'on', 'or', 'so', 'to', 'up', 'us', 'we', 'vs', 'ok']:
            return False
        # Allow numbers
        if clean.isdigit():
            return False
        return True

    # Words that look like random characters
    # Check for pronounceable structure (has vowels in reasonable places)
    vowels = sum(1 for c in clean.lower() if c in 'aeiou')
    consonants = sum(1 for c in clean.lower() if c.isalpha() and c not in 'aeiou')

    # No vowels in a 4+ letter word = garbage
    if len(clean) >= 4 and vowels == 0:
        return True

    # Too many consonants in a row (3+ consecutive)
    if re.search(r'[bcdfghjklmnpqrstvwxyz]{4,}', clean.lower()):
        return True

    # Random caps pattern (not a header, not an acronym)
    if re.match(r'^[A-Z][a-z]?[A-Z]', clean):  # Like "SsA", "TaNS"
        return True

    # Known garbage patterns
    garbage_words = {
        'shag', 'nac', 'bac', 'sss', 'ssa', 'fae', 'iia', 'fie', 'fin',
        'dcp', 'bss', 'ona', 'ooo', 'cee', 'ree', 'ose', 'ito', 'paj',
        'tanssa', 'mustren', 'seemrins', 'caters', 'gree', 'ete', 'cai',
        'ssas', 'sses', 'az', 'sw', 'ze', 'sai', 'ny', 'ly', 'qe', 'pa'
    }
    if clean.lower() in garbage_words:
        return True

    return False


def fix_common_errors(text: str) -> str:
    """Fix common OCR errors.

    Args:
        text: Text to fix

    Returns:
        Fixed text
    """
    # Common OCR substitutions
    replacements = [
        (r'\bl\b', 'I'),  # lowercase L to I (in isolation)
        (r'\bO\b', '0'),  # O to 0 (when standalone number expected)
        (r'(\d)O', r'\g<1>0'),  # O after digit
        (r'O(\d)', r'0\1'),  # O before digit
        (r'\brn\b', 'm'),  # rn to m
        (r'—', '-'),  # em dash to hyphen
        (r'_', ' '),  # underscore to space (column separator artifact)
        (r'\s+', ' '),  # multiple spaces to single
    ]

    for pattern, replacement in replacements:
        text = re.sub(pattern, replacement, text)

    return text


def extract_meaningful_text(text: str, min_word_length: int = 3) -> List[str]:
    """Extract only meaningful words from OCR text.

    Args:
        text: OCR text
        min_word_length: Minimum word length to keep

    Returns:
        List of meaningful words
    """
    words = text.split()
    meaningful = []

    for word in words:
        # Clean punctuation
        clean_word = re.sub(r'[^\w\s]', '', word)

        if len(clean_word) >= min_word_length:
            if not is_garbage_token(clean_word):
                meaningful.append(word)  # Keep original with punctuation

    return meaningful
