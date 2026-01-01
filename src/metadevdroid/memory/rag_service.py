"""RAG (Retrieval-Augmented Generation) service using LangChain and ChromaDB."""

from typing import List, Dict, Any, Optional
from langchain.schema import Document
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain_ollama import OllamaEmbeddings
from langchain_community.vectorstores import Chroma

from metadevdroid.core.logging import get_logger
from metadevdroid.core.config import get_config as get_settings
from metadevdroid.memory.vector_store import VectorStore

logger = get_logger(__name__)


class RAGService:
    """Service for Retrieval-Augmented Generation using LangChain and ChromaDB."""

    def __init__(self, collection_name: str = "metadevdroid_rag") -> None:
        """Initialize RAG service.
        
        Args:
            collection_name: Name of the collection to use
        """
        self.settings = get_settings()
        self.collection_name = collection_name
        
        # Initialize components
        self.vector_store = VectorStore(collection_name)
        self.embeddings = OllamaEmbeddings(
            model=self.settings.ollama_model,
            base_url=self.settings.ollama_base_url
        )
        
        # Text splitter for chunking documents
        self.text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=1000,
            chunk_overlap=200,
            length_function=len,
        )
        
        # ChromaDB wrapper for LangChain compatibility
        self.chroma = Chroma(
            collection_name=collection_name,
            embedding_function=self.embeddings,
            persist_directory=self.settings.chroma_persist_dir
        )
        
        logger.info(f"RAGService initialized with collection: {collection_name}")

    def add_documents(
        self,
        documents: List[str],
        metadatas: Optional[List[Dict[str, Any]]] = None,
        ids: Optional[List[str]] = None
    ) -> List[str]:
        """Add documents to the RAG system with chunking.
        
        Args:
            documents: List of document texts
            metadatas: Optional list of metadata dictionaries
            ids: Optional list of document IDs
            
        Returns:
            List of document IDs
        """
        # Split documents into chunks
        split_docs = []
        split_metadatas = []
        split_ids = []
        
        for i, doc in enumerate(documents):
            chunks = self.text_splitter.split_text(doc)
            for j, chunk in enumerate(chunks):
                split_docs.append(chunk)
                split_metadatas.append(metadatas[i] if metadatas else {})
                chunk_id = f"{ids[i] if ids else f'doc_{i}'}_chunk_{j}" if ids or i < 10 else f"doc_{i}_chunk_{j}"
                split_ids.append(chunk_id)
        
        # Add to vector store
        return self.vector_store.add_documents(
            documents=split_docs,
            metadatas=split_metadatas,
            ids=split_ids
        )

    def search(
        self,
        query: str,
        n_results: int = 5,
        filter: Optional[Dict[str, Any]] = None
    ) -> List[Document]:
        """Search for relevant documents.
        
        Args:
            query: Query text
            n_results: Number of results to return
            filter: Optional filter conditions
            
        Returns:
            List of LangChain Document objects
        """
        try:
            docs = self.chroma.similarity_search(
                query=query,
                k=n_results,
                filter=filter
            )
            
            logger.debug(f"RAG search for '{query}' returned {len(docs)} documents")
            return docs
        except Exception as e:
            logger.error(f"Error in RAG search: {e}")
            return []

    def get_relevant_context(
        self,
        query: str,
        n_results: int = 5,
        filter: Optional[Dict[str, Any]] = None
    ) -> str:
        """Get relevant context as a single string.
        
        Args:
            query: Query text
            n_results: Number of results to return
            filter: Optional filter conditions
            
        Returns:
            Concatenated relevant context
        """
        docs = self.search(query, n_results, filter)
        if not docs:
            return ""
            
        context_parts = []
        for doc in docs:
            context_parts.append(doc.page_content)
            
        return "\n\n".join(context_parts)

    def add_text_as_document(
        text: str,
        metadata: Optional[Dict[str, Any]] = None,
        doc_id: Optional[str] = None
    ) -> str:
        """Add a single text as a document.
        
        Args:
            text: Text content
            metadata: Optional metadata
            doc_id: Optional document ID
            
        Returns:
            Document ID
        """
        if doc_id is None:
            doc_id = f"doc_{hash(text)}"
            
        return RAGService().add_documents(
            documents=[text],
            metadatas=[metadata or {}],
            ids=[doc_id]
        )[0]

    def get_collection_stats(self) -> Dict[str, Any]:
        """Get statistics about the RAG collection.
        
        Returns:
            Collection statistics
        """
        try:
            count = self.chroma._collection.count()
            return {
                'collection_name': self.collection_name,
                'document_count': count,
                'chunk_size': 1000,
                'chunk_overlap': 200,
                'embeddings_model': self.settings.ollama_model,
                'persist_directory': self.settings.chroma_persist_dir
            }
        except Exception as e:
            logger.error(f"Error getting RAG collection stats: {e}")
            return {
                'collection_name': self.collection_name,
                'document_count': 0,
                'error': str(e)
            }

    def clear_collection(self) -> bool:
        """Clear all documents from the collection.
        
        Returns:
            True if successful, False otherwise
        """
        try:
            # Get all document IDs
            result = self.chroma._collection.get()
            if result['ids']:
                self.chroma._collection.delete(ids=result['ids'])
                logger.info(f"Cleared {len(result['ids'])} documents from collection")
            return True
        except Exception as e:
            logger.error(f"Error clearing RAG collection: {e}")
            return False