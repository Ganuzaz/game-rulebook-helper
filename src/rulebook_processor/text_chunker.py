"""Text chunking functionality with multiple strategies."""

from typing import List, Optional, Dict, Any, Tuple
import re
import hashlib

from .models import TextChunk, ChunkType, Position
from .config import ChunkingConfig


class TextChunker:
    """Handles text chunking with various strategies."""

    def __init__(self, config: ChunkingConfig):
        """Initialize text chunker.

        Args:
            config: ChunkingConfig object with chunking settings
        """
        self.config = config
        self.chunk_counter = 0

    def chunk_document(self, page_blocks: List[Dict[str, Any]]) -> List[TextChunk]:
        """Main entry point for chunking based on configured strategy.

        Args:
            page_blocks: List of dicts containing 'page_num' and 'blocks' keys

        Returns:
            List of TextChunk objects
        """
        strategy = self.config.strategy

        if strategy == "page_based":
            return self._chunk_page_based(page_blocks)
        elif strategy == "fixed_size":
            return self._chunk_fixed_size(page_blocks)
        elif strategy == "semantic":
            return self._chunk_semantic(page_blocks)
        elif strategy == "hybrid":
            return self._chunk_hybrid(page_blocks)
        elif strategy == "rulebook":
            return self._chunk_rulebook(page_blocks)
        else:
            raise ValueError(f"Unknown chunking strategy: {strategy}")

    def _chunk_page_based(self, page_blocks: List[Dict[str, Any]]) -> List[TextChunk]:
        """Simple page-based chunking - one chunk per page.

        Args:
            page_blocks: List of page block dictionaries

        Returns:
            List of TextChunk objects (one per page)
        """
        chunks = []

        for page_data in page_blocks:
            page_num = page_data['page_num']
            blocks = page_data['blocks']

            # Combine all text blocks on page
            page_text_parts = []
            min_x0, min_y0 = float('inf'), float('inf')
            max_x1, max_y1 = 0.0, 0.0

            for block in blocks:
                if block.get('type') == 0:  # Text block
                    text = self._extract_block_text(block)
                    if text:
                        page_text_parts.append(text)

                        # Track bounding box
                        bbox = block.get('bbox', [0, 0, 0, 0])
                        min_x0 = min(min_x0, bbox[0])
                        min_y0 = min(min_y0, bbox[1])
                        max_x1 = max(max_x1, bbox[2])
                        max_y1 = max(max_y1, bbox[3])

            if page_text_parts:
                text = ' '.join(page_text_parts)
                chunk = self._create_chunk(
                    text=text,
                    page_number=page_num,
                    position=Position(x0=min_x0, y0=min_y0, x1=max_x1, y1=max_y1),
                    chunk_type=ChunkType.PARAGRAPH
                )
                chunks.append(chunk)

        return chunks

    def _chunk_fixed_size(self, page_blocks: List[Dict[str, Any]]) -> List[TextChunk]:
        """Fixed-size chunking with overlap.

        Args:
            page_blocks: List of page block dictionaries

        Returns:
            List of TextChunk objects with fixed size
        """
        chunks = []
        chunk_size = self.config.chunk_size
        overlap = self.config.chunk_overlap

        # First, extract all text with positions
        all_text_segments = []
        for page_data in page_blocks:
            page_num = page_data['page_num']
            blocks = page_data['blocks']

            for block in blocks:
                if block.get('type') == 0:  # Text block
                    bbox = block.get('bbox', [0, 0, 0, 0])
                    text = self._extract_block_text(block)
                    if text:
                        all_text_segments.append({
                            'text': text,
                            'page_num': page_num,
                            'position': Position(x0=bbox[0], y0=bbox[1], x1=bbox[2], y1=bbox[3])
                        })

        if not all_text_segments:
            return chunks

        # Combine into full text
        full_text = ' '.join(seg['text'] for seg in all_text_segments)

        # Create fixed-size chunks
        start = 0
        while start < len(full_text):
            end = start + chunk_size
            chunk_text = full_text[start:end]

            # Find which page this chunk primarily belongs to
            page_num = all_text_segments[0]['page_num']
            position = all_text_segments[0]['position']

            chunk = self._create_chunk(
                text=chunk_text,
                page_number=page_num,
                position=position,
                chunk_type=ChunkType.PARAGRAPH
            )
            chunks.append(chunk)

            start = end - overlap

        return chunks

    def _chunk_semantic(self, page_blocks: List[Dict[str, Any]]) -> List[TextChunk]:
        """Semantic chunking - respect document structure.

        For board game rulebooks: section headers, paragraphs, lists.

        Args:
            page_blocks: List of page block dictionaries

        Returns:
            List of TextChunk objects respecting semantic boundaries
        """
        chunks = []
        current_section = None

        for page_data in page_blocks:
            page_num = page_data['page_num']
            blocks = page_data['blocks']

            for block in blocks:
                if block.get('type') != 0:  # Skip non-text blocks
                    continue

                bbox = block.get('bbox', [0, 0, 0, 0])
                position = Position(x0=bbox[0], y0=bbox[1], x1=bbox[2], y1=bbox[3])

                # Analyze block to determine type
                text = self._extract_block_text(block)
                if not text:
                    continue

                chunk_type, font_info = self._classify_text_block(block)

                # Update current section if this is a header
                if chunk_type in (ChunkType.TITLE, ChunkType.SECTION_HEADER):
                    current_section = text

                # Create chunk
                chunk = self._create_chunk(
                    text=text,
                    page_number=page_num,
                    position=position,
                    chunk_type=chunk_type,
                    font_info=font_info,
                    section_title=current_section
                )

                # Check size constraints
                if self.config.min_chunk_size <= len(text) <= self.config.max_chunk_size:
                    chunks.append(chunk)
                elif len(text) > self.config.max_chunk_size:
                    # Split large chunks
                    sub_chunks = self._split_large_chunk(chunk)
                    chunks.extend(sub_chunks)
                # Skip chunks smaller than min_chunk_size

        return chunks

    def _chunk_hybrid(self, page_blocks: List[Dict[str, Any]]) -> List[TextChunk]:
        """Hybrid approach - best for board game rulebooks.

        Respects semantic boundaries (headers, paragraphs) but enforces
        size limits with intelligent splitting.

        Args:
            page_blocks: List of page block dictionaries

        Returns:
            List of TextChunk objects using hybrid strategy
        """
        # Start with semantic chunking
        semantic_chunks = self._chunk_semantic(page_blocks)

        # Then apply size constraints with smart splitting
        final_chunks = []
        for chunk in semantic_chunks:
            if len(chunk.text) <= self.config.max_chunk_size:
                final_chunks.append(chunk)
            else:
                # Split while respecting sentence boundaries
                sub_chunks = self._split_at_sentences(chunk)
                final_chunks.extend(sub_chunks)

        return final_chunks

    def _chunk_rulebook(self, page_blocks: List[Dict[str, Any]]) -> List[TextChunk]:
        """Rulebook-aware chunking optimized for board game rules.

        Features:
        - Groups consecutive list items together
        - Attaches section headers to their following content
        - Detects numbered rules and keeps them as units
        - Preserves examples with their parent rules
        - Respects maximum chunk size while keeping semantic units

        Args:
            page_blocks: List of page block dictionaries

        Returns:
            List of TextChunk objects optimized for rulebook Q&A
        """
        # First pass: Extract all blocks with classifications
        classified_blocks = []
        for page_data in page_blocks:
            page_num = page_data['page_num']
            blocks = page_data['blocks']

            for block in blocks:
                if block.get('type') != 0:  # Skip non-text blocks
                    continue

                bbox = block.get('bbox', [0, 0, 0, 0])
                position = Position(x0=bbox[0], y0=bbox[1], x1=bbox[2], y1=bbox[3])
                text = self._extract_block_text(block)

                if not text or len(text.strip()) < 3:
                    continue

                # Classify the block
                block_type = self._classify_rulebook_block(block, text)
                font_info = self._get_font_info(block)

                classified_blocks.append({
                    'text': text,
                    'page_num': page_num,
                    'position': position,
                    'block_type': block_type,
                    'font_info': font_info,
                })

        if not classified_blocks:
            return []

        # Second pass: Group and merge blocks intelligently
        merged_blocks = self._merge_rulebook_blocks(classified_blocks)

        # Third pass: Create chunks with size constraints
        chunks = []
        current_section = None

        for block in merged_blocks:
            # Update section tracking
            if block['block_type'] in (ChunkType.TITLE, ChunkType.SECTION_HEADER):
                current_section = block['text']

            # Create chunk
            chunk = self._create_chunk(
                text=block['text'],
                page_number=block['page_num'],
                position=block['position'],
                chunk_type=block['block_type'],
                font_info=block.get('font_info'),
                section_title=current_section
            )

            # Check size and split if needed
            if len(chunk.text) <= self.config.max_chunk_size:
                if len(chunk.text) >= self.config.min_chunk_size:
                    chunks.append(chunk)
            else:
                sub_chunks = self._split_large_chunk(chunk)
                chunks.extend(sub_chunks)

        return chunks

    def _classify_rulebook_block(self, block: Dict[str, Any], text: str) -> ChunkType:
        """Classify a text block for rulebook-specific types.

        Args:
            block: Block dictionary from PyMuPDF
            text: Extracted text from the block

        Returns:
            ChunkType classification
        """
        text_stripped = text.strip()
        text_lower = text_stripped.lower()

        # Check for numbered rules (e.g., "1.", "1.1", "1.1.1", "Step 1:", "Rule 1:")
        if self.config.detect_rules:
            rule_patterns = [
                r'^\d+\.\s',  # "1. ", "2. "
                r'^\d+\.\d+\.?\s',  # "1.1 ", "1.1. "
                r'^\d+\.\d+\.\d+\.?\s',  # "1.1.1 "
                r'^step\s*\d+[:\.]?\s',  # "Step 1:", "Step 1."
                r'^rule\s*\d*[:\.]?\s',  # "Rule:", "Rule 1:"
                r'^phase\s*\d+[:\.]?\s',  # "Phase 1:"
                r'^action\s*\d*[:\.]?\s',  # "Action:", "Action 1:"
                r'^\([a-z]\)\s',  # "(a) ", "(b) "
                r'^\([0-9]+\)\s',  # "(1) ", "(2) "
                r'^[ivxIVX]+\.\s',  # "i. ", "ii. ", "IV. "
            ]
            for pattern in rule_patterns:
                if re.match(pattern, text_stripped, re.IGNORECASE):
                    return ChunkType.RULE

        # Check for examples
        if self.config.detect_examples:
            example_patterns = [
                r'^example[s]?[:\.]?\s',
                r'^for example[,:]?\s',
                r'^e\.g\.[,:]?\s',
                r'^note[s]?[:\.]?\s',
                r'^tip[s]?[:\.]?\s',
                r'^important[:\.]?\s',
                r'^reminder[:\.]?\s',
            ]
            for pattern in example_patterns:
                if re.match(pattern, text_lower):
                    return ChunkType.EXAMPLE

        # Check for list items
        list_patterns = [
            r'^[•◦▪▸►◆●○]\s',  # Bullet points
            r'^[-–—]\s',  # Dashes
            r'^\*\s',  # Asterisks
        ]
        for pattern in list_patterns:
            if re.match(pattern, text_stripped):
                return ChunkType.LIST_ITEM

        # Check for headers using font analysis
        chunk_type, _ = self._classify_text_block(block)
        if chunk_type in (ChunkType.TITLE, ChunkType.SECTION_HEADER):
            return chunk_type

        return ChunkType.PARAGRAPH

    def _get_font_info(self, block: Dict[str, Any]) -> Dict[str, Any]:
        """Extract font information from a block.

        Args:
            block: Block dictionary from PyMuPDF

        Returns:
            Dictionary with font metadata
        """
        font_sizes = []
        font_names = []

        for line in block.get('lines', []):
            for span in line.get('spans', []):
                font_sizes.append(span.get('size', 12))
                font_names.append(span.get('font', ''))

        if not font_sizes:
            return {}

        return {
            'avg_size': sum(font_sizes) / len(font_sizes),
            'max_size': max(font_sizes),
            'fonts': list(set(font_names))
        }

    def _merge_rulebook_blocks(self, blocks: List[Dict]) -> List[Dict]:
        """Merge blocks according to rulebook chunking rules.

        - Group consecutive list items
        - Attach headers to following content
        - Keep rules with their examples

        Args:
            blocks: List of classified block dictionaries

        Returns:
            List of merged block dictionaries
        """
        if not blocks:
            return []

        merged = []
        i = 0

        while i < len(blocks):
            current = blocks[i]
            current_type = current['block_type']

            # Group consecutive list items
            if current_type == ChunkType.LIST_ITEM and self.config.group_lists:
                group_text = [current['text']]
                group_positions = [current['position']]
                j = i + 1
                items_count = 1

                while (j < len(blocks) and
                       blocks[j]['block_type'] == ChunkType.LIST_ITEM and
                       blocks[j]['page_num'] == current['page_num'] and
                       items_count < self.config.max_list_items):

                    # Check if total size would exceed max
                    potential_text = '\n'.join(group_text + [blocks[j]['text']])
                    if len(potential_text) > self.config.max_chunk_size:
                        break

                    group_text.append(blocks[j]['text'])
                    group_positions.append(blocks[j]['position'])
                    j += 1
                    items_count += 1

                # Create merged list group
                merged_block = {
                    'text': '\n'.join(group_text),
                    'page_num': current['page_num'],
                    'position': self._merge_positions(group_positions),
                    'block_type': ChunkType.LIST_GROUP if len(group_text) > 1 else ChunkType.LIST_ITEM,
                    'font_info': current.get('font_info'),
                }
                merged.append(merged_block)
                i = j
                continue

            # Attach headers to following content
            if current_type == ChunkType.SECTION_HEADER and self.config.attach_headers:
                # Look ahead for content to attach
                if i + 1 < len(blocks):
                    next_block = blocks[i + 1]

                    # Only attach if on same page and next is content (not another header)
                    if (next_block['page_num'] == current['page_num'] and
                        next_block['block_type'] not in (ChunkType.TITLE, ChunkType.SECTION_HEADER)):

                        combined_text = current['text'] + '\n\n' + next_block['text']

                        # Check size constraint
                        if len(combined_text) <= self.config.max_chunk_size:
                            merged_block = {
                                'text': combined_text,
                                'page_num': current['page_num'],
                                'position': self._merge_positions([current['position'], next_block['position']]),
                                'block_type': ChunkType.RULE_WITH_CONTEXT,
                                'font_info': current.get('font_info'),
                            }
                            merged.append(merged_block)
                            i += 2
                            continue

            # Attach examples to preceding rules
            if current_type == ChunkType.EXAMPLE and merged and self.config.detect_examples:
                prev_block = merged[-1]

                # Attach if previous is a rule and on same page
                if (prev_block['block_type'] in (ChunkType.RULE, ChunkType.PARAGRAPH, ChunkType.RULE_WITH_CONTEXT) and
                    prev_block['page_num'] == current['page_num']):

                    combined_text = prev_block['text'] + '\n\n' + current['text']

                    # Check size constraint
                    if len(combined_text) <= self.config.max_chunk_size:
                        # Update the previous block in place
                        merged[-1] = {
                            'text': combined_text,
                            'page_num': prev_block['page_num'],
                            'position': self._merge_positions([prev_block['position'], current['position']]),
                            'block_type': ChunkType.RULE_WITH_CONTEXT,
                            'font_info': prev_block.get('font_info'),
                        }
                        i += 1
                        continue

            # No special merging, add as-is
            merged.append(current)
            i += 1

        return merged

    def _merge_positions(self, positions: List[Position]) -> Position:
        """Merge multiple positions into a bounding box.

        Args:
            positions: List of Position objects

        Returns:
            Position covering all input positions
        """
        if not positions:
            return Position(x0=0, y0=0, x1=0, y1=0)

        return Position(
            x0=min(p.x0 for p in positions),
            y0=min(p.y0 for p in positions),
            x1=max(p.x1 for p in positions),
            y1=max(p.y1 for p in positions),
        )

    def _create_chunk(
        self,
        text: str,
        page_number: int,
        position: Position,
        chunk_type: ChunkType = ChunkType.PARAGRAPH,
        font_info: Optional[Dict] = None,
        section_title: Optional[str] = None
    ) -> TextChunk:
        """Create a TextChunk with generated ID.

        Args:
            text: Chunk text content
            page_number: Page number (0-indexed)
            position: Position on page
            chunk_type: Type of chunk
            font_info: Optional font metadata
            section_title: Optional section title for context

        Returns:
            TextChunk object
        """
        chunk_id = self._generate_chunk_id(text, page_number, self.chunk_counter)
        self.chunk_counter += 1

        return TextChunk(
            chunk_id=chunk_id,
            text=text,
            page_number=page_number,
            position=position,
            chunk_type=chunk_type,
            chunk_index=self.chunk_counter - 1,
            word_count=len(text.split()),
            char_count=len(text),
            font_info=font_info,
            section_title=section_title
        )

    def _classify_text_block(self, block: Dict[str, Any]) -> Tuple[ChunkType, Dict[str, Any]]:
        """Classify a text block based on font size, position, etc.

        Args:
            block: Block dictionary from PyMuPDF

        Returns:
            Tuple of (ChunkType, font_info dict)
        """
        # Extract font information
        font_sizes = []
        font_names = []

        for line in block.get('lines', []):
            for span in line.get('spans', []):
                font_sizes.append(span.get('size', 12))
                font_names.append(span.get('font', ''))

        if not font_sizes:
            return ChunkType.UNKNOWN, {}

        avg_font_size = sum(font_sizes) / len(font_sizes)
        max_font_size = max(font_sizes)

        font_info = {
            'avg_size': avg_font_size,
            'max_size': max_font_size,
            'fonts': list(set(font_names))
        }

        # Classification logic
        text = self._extract_block_text(block)

        # Header detection (larger font or bold)
        if self.config.detect_headers:
            threshold = self.config.header_font_threshold
            if max_font_size > avg_font_size * threshold or 'Bold' in str(font_names):
                if len(text.split()) <= 10:  # Short text = header
                    return ChunkType.SECTION_HEADER, font_info

        # List item detection
        if text.strip().startswith(('•', '-', '*', '1.', '2.', '3.', '4.', '5.')):
            return ChunkType.LIST_ITEM, font_info

        # Default to paragraph
        return ChunkType.PARAGRAPH, font_info

    def _extract_block_text(self, block: Dict[str, Any]) -> str:
        """Extract text from a block.

        Args:
            block: Block dictionary from PyMuPDF

        Returns:
            Extracted text string
        """
        text_parts = []
        for line in block.get('lines', []):
            for span in line.get('spans', []):
                text_parts.append(span.get('text', ''))
        return ' '.join(text_parts).strip()

    def _split_large_chunk(self, chunk: TextChunk) -> List[TextChunk]:
        """Split a chunk that's too large.

        Args:
            chunk: TextChunk to split

        Returns:
            List of smaller TextChunk objects
        """
        # Split by sentences
        sentences = re.split(r'(?<=[.!?])\s+', chunk.text)

        sub_chunks = []
        current_text = []
        current_length = 0

        for sentence in sentences:
            if current_length + len(sentence) > self.config.max_chunk_size and current_text:
                # Create sub-chunk
                text = ' '.join(current_text)
                sub_chunk = self._create_chunk(
                    text=text,
                    page_number=chunk.page_number,
                    position=chunk.position,
                    chunk_type=chunk.chunk_type,
                    section_title=chunk.section_title
                )
                sub_chunks.append(sub_chunk)
                current_text = [sentence]
                current_length = len(sentence)
            else:
                current_text.append(sentence)
                current_length += len(sentence)

        # Add remaining text
        if current_text:
            text = ' '.join(current_text)
            if len(text) >= self.config.min_chunk_size:
                sub_chunk = self._create_chunk(
                    text=text,
                    page_number=chunk.page_number,
                    position=chunk.position,
                    chunk_type=chunk.chunk_type,
                    section_title=chunk.section_title
                )
                sub_chunks.append(sub_chunk)

        return sub_chunks if sub_chunks else [chunk]

    def _split_at_sentences(self, chunk: TextChunk) -> List[TextChunk]:
        """Split chunk at sentence boundaries while respecting size limits.

        Args:
            chunk: TextChunk to split

        Returns:
            List of TextChunk objects split at sentence boundaries
        """
        return self._split_large_chunk(chunk)

    @staticmethod
    def _generate_chunk_id(text: str, page_num: int, counter: int) -> str:
        """Generate unique chunk ID.

        Args:
            text: Chunk text
            page_num: Page number
            counter: Chunk counter

        Returns:
            Unique chunk identifier string
        """
        # Hash-based ID for uniqueness
        text_hash = hashlib.md5(text.encode()).hexdigest()[:8]
        return f"chunk_p{page_num}_{counter}_{text_hash}"
