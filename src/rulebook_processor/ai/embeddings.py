"""Embedding generation for vector search."""

import os
from abc import ABC, abstractmethod

import openai


class EmbeddingProvider(ABC):
    """Abstract base class for embedding providers."""

    @property
    @abstractmethod
    def dimension(self) -> int:
        """Return the embedding dimension."""
        pass

    @abstractmethod
    async def embed_text(self, text: str) -> list[float]:
        """Generate embedding for a single text.

        Args:
            text: Text to embed

        Returns:
            Embedding vector as list of floats
        """
        pass

    @abstractmethod
    async def embed_texts(self, texts: list[str]) -> list[list[float]]:
        """Generate embeddings for multiple texts.

        Args:
            texts: List of texts to embed

        Returns:
            List of embedding vectors
        """
        pass

    @abstractmethod
    async def is_available(self) -> bool:
        """Check if the embedding provider is available."""
        pass


class OpenAIEmbeddings(EmbeddingProvider):
    """OpenAI embeddings provider.

    Uses OpenAI's text-embedding models for generating embeddings.
    This is recommended for production use due to high quality and speed.
    """

    # Embedding dimensions for different models
    MODEL_DIMENSIONS = {
        "text-embedding-3-small": 1536,
        "text-embedding-3-large": 3072,
        "text-embedding-ada-002": 1536,
    }

    def __init__(
        self,
        api_key: str | None = None,
        model: str = "text-embedding-3-small",
    ):
        """Initialize the OpenAI embeddings provider.

        Args:
            api_key: OpenAI API key (default: from OPENAI_API_KEY env var)
            model: Embedding model to use
        """
        self.api_key = api_key or os.getenv("OPENAI_API_KEY")
        self.model = model
        self._dimension = self.MODEL_DIMENSIONS.get(model, 1536)

        if self.api_key:
            self.client = openai.OpenAI(api_key=self.api_key)
        else:
            self.client = None

    @property
    def dimension(self) -> int:
        """Return the embedding dimension."""
        return self._dimension

    async def is_available(self) -> bool:
        """Check if OpenAI API is available."""
        return self.client is not None

    async def embed_text(self, text: str) -> list[float]:
        """Generate embedding for a single text."""
        if not self.client:
            raise ValueError("OpenAI API key not configured")

        # Truncate if too long (max ~8000 tokens for embedding models)
        text = text[:30000]  # Rough character limit

        response = self.client.embeddings.create(
            model=self.model,
            input=text,
        )

        return response.data[0].embedding

    async def embed_texts(self, texts: list[str]) -> list[list[float]]:
        """Generate embeddings for multiple texts."""
        if not self.client:
            raise ValueError("OpenAI API key not configured")

        # Truncate each text
        texts = [t[:30000] for t in texts]

        # OpenAI supports batching up to ~2048 texts
        batch_size = 100
        all_embeddings = []

        for i in range(0, len(texts), batch_size):
            batch = texts[i : i + batch_size]
            response = self.client.embeddings.create(
                model=self.model,
                input=batch,
            )
            batch_embeddings = [item.embedding for item in response.data]
            all_embeddings.extend(batch_embeddings)

        return all_embeddings


class FastEmbedProvider(EmbeddingProvider):
    """Fast local embeddings using FastEmbed (ONNX-based).

    This is a FREE, fast option that runs entirely locally without API keys.
    Uses BAAI/bge-small-en-v1.5 by default (384 dimensions, same as MiniLM).
    No heavy PyTorch dependencies, works offline after first download.
    """

    # Model dimensions
    MODEL_DIMENSIONS = {
        "BAAI/bge-small-en-v1.5": 384,
        "BAAI/bge-base-en-v1.5": 768,
        "sentence-transformers/all-MiniLM-L6-v2": 384,
    }

    def __init__(self, model: str = "BAAI/bge-small-en-v1.5"):
        """Initialize FastEmbed.

        Args:
            model: FastEmbed model name
        """
        self.model_name = model
        self._dimension = self.MODEL_DIMENSIONS.get(model, 384)
        self._model = None

    def _load_model(self):
        """Lazy load the model."""
        if self._model is None:
            from fastembed import TextEmbedding
            self._model = TextEmbedding(model_name=self.model_name)
        return self._model

    @property
    def dimension(self) -> int:
        """Return the embedding dimension."""
        return self._dimension

    async def is_available(self) -> bool:
        """Check if fastembed is available."""
        try:
            from fastembed import TextEmbedding
            return True
        except ImportError:
            return False

    async def embed_text(self, text: str) -> list[float]:
        """Generate embedding for a single text."""
        model = self._load_model()
        # Truncate if too long
        text = text[:10000]
        # FastEmbed returns a generator, convert to list
        embeddings = list(model.embed([text]))
        return embeddings[0].tolist()

    async def embed_texts(self, texts: list[str]) -> list[list[float]]:
        """Generate embeddings for multiple texts."""
        model = self._load_model()
        # Truncate each text
        texts = [t[:10000] for t in texts]
        embeddings = list(model.embed(texts))
        return [e.tolist() for e in embeddings]


class LocalEmbeddings(EmbeddingProvider):
    """Local embeddings using sentence-transformers (legacy).

    Consider using FastEmbedProvider instead - it's faster and lighter.
    """

    # Model dimensions
    MODEL_DIMENSIONS = {
        "all-MiniLM-L6-v2": 384,
        "all-mpnet-base-v2": 768,
        "multi-qa-MiniLM-L6-cos-v1": 384,
    }

    def __init__(self, model: str = "all-MiniLM-L6-v2"):
        """Initialize local embeddings.

        Args:
            model: Sentence-transformers model name
        """
        self.model_name = model
        self._dimension = self.MODEL_DIMENSIONS.get(model, 384)
        self._model = None

    def _load_model(self):
        """Lazy load the model."""
        if self._model is None:
            # Suppress Hugging Face Hub warnings and progress bars
            os.environ.setdefault("HF_HUB_DISABLE_PROGRESS_BARS", "1")
            os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
            os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")

            # Suppress the unauthenticated warning
            import logging
            logging.getLogger("huggingface_hub").setLevel(logging.ERROR)

            from sentence_transformers import SentenceTransformer
            self._model = SentenceTransformer(self.model_name)
        return self._model

    @property
    def dimension(self) -> int:
        """Return the embedding dimension."""
        return self._dimension

    async def is_available(self) -> bool:
        """Check if sentence-transformers is available."""
        try:
            from sentence_transformers import SentenceTransformer
            return True
        except ImportError:
            return False

    async def embed_text(self, text: str) -> list[float]:
        """Generate embedding for a single text."""
        model = self._load_model()
        # Truncate if too long
        text = text[:10000]
        embedding = model.encode(text, convert_to_numpy=True)
        return embedding.tolist()

    async def embed_texts(self, texts: list[str]) -> list[list[float]]:
        """Generate embeddings for multiple texts."""
        model = self._load_model()
        # Truncate each text
        texts = [t[:10000] for t in texts]
        embeddings = model.encode(texts, convert_to_numpy=True)
        return [e.tolist() for e in embeddings]


class AnthropicEmbeddings(EmbeddingProvider):
    """Anthropic embeddings provider using Voyage AI.

    Anthropic recommends Voyage AI for embeddings. This class provides
    a placeholder for when Anthropic offers native embeddings or
    for integrating with Voyage AI.
    """

    def __init__(self, api_key: str | None = None):
        """Initialize the Anthropic/Voyage embeddings provider."""
        # Placeholder - Anthropic doesn't have native embeddings yet
        # Would need to integrate with Voyage AI
        self.api_key = api_key
        self._dimension = 1536

    @property
    def dimension(self) -> int:
        """Return the embedding dimension."""
        return self._dimension

    async def is_available(self) -> bool:
        """Check if the provider is available."""
        # Not implemented yet
        return False

    async def embed_text(self, text: str) -> list[float]:
        """Generate embedding for a single text."""
        raise NotImplementedError(
            "Anthropic embeddings not yet implemented. Use LocalEmbeddings or OpenAIEmbeddings instead."
        )

    async def embed_texts(self, texts: list[str]) -> list[list[float]]:
        """Generate embeddings for multiple texts."""
        raise NotImplementedError(
            "Anthropic embeddings not yet implemented. Use LocalEmbeddings or OpenAIEmbeddings instead."
        )


def get_embedding_provider(
    provider: str = "fastembed",
    api_key: str | None = None,
    model: str | None = None,
) -> EmbeddingProvider:
    """Factory function to create an embedding provider.

    Args:
        provider: Provider name ("fastembed", "local", "openai", or "anthropic")
        api_key: Optional API key (not needed for local/fastembed)
        model: Optional model name

    Returns:
        Configured EmbeddingProvider instance
    """
    if provider == "fastembed":
        return FastEmbedProvider(
            model=model or "BAAI/bge-small-en-v1.5",
        )
    elif provider == "local":
        return LocalEmbeddings(
            model=model or "all-MiniLM-L6-v2",
        )
    elif provider == "openai":
        return OpenAIEmbeddings(
            api_key=api_key,
            model=model or "text-embedding-3-small",
        )
    elif provider == "anthropic":
        return AnthropicEmbeddings(api_key=api_key)
    else:
        raise ValueError(f"Unknown embedding provider: {provider}")
