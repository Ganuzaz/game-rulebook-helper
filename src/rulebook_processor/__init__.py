"""
Rulebook Processor - PDF processor for board game rulebooks.

Main exports:
- RulebookProcessor: Main processor class
- ProcessedDocument: Output data model
- ProcessingConfig: Configuration class
"""

from .processor import RulebookProcessor
from .models import ProcessedDocument
from .config import ProcessingConfig

__version__ = "0.1.0"
__all__ = ["RulebookProcessor", "ProcessedDocument", "ProcessingConfig"]
