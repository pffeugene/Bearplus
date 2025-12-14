"""
Memory system for MetaDevDroid with SQLite blueprints and Chroma embeddings.
"""

import sqlite3
import json
import logging
from typing import List, Optional, Dict, Any
from datetime import datetime
from pathlib import Path
import hashlib
try:
    import chromadb
    from chromadb.config import Settings
    CHROMADB_AVAILABLE = True
except ImportError:
    CHROMADB_AVAILABLE = False
    chromadb = None

from ..models import CodeBlueprint, ArchitectOutput, LanguageType


class SharedMemory:
    """Shared memory system with SQLite blueprints and Chroma embeddings."""
    
    def __init__(self, db_path: str = "data/metadevdroid.db", chroma_path: str = "data/chroma"):
        self.db_path = Path(db_path)
        self.chroma_path = Path(chroma_path)
        self.logger = logging.getLogger(__name__)
        
        # Ensure data directory exists
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.chroma_path.parent.mkdir(parents=True, exist_ok=True)
        
        # Initialize SQLite
        self._init_sqlite()
        
        # Initialize ChromaDB
        self._init_chroma()
    
    def _init_sqlite(self):
        """Initialize SQLite database with required tables."""
        conn = sqlite3.connect(str(self.db_path))
        cursor = conn.cursor()
        
        # Code blueprints table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS code_blueprints (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                description TEXT,
                language TEXT NOT NULL,
                build_tool TEXT NOT NULL,
                source_code TEXT NOT NULL,
                dependencies TEXT,
                metadata TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                architect_output_id TEXT
            )
        """)
        
        # Task queue table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS task_queue (
                task_id TEXT PRIMARY KEY,
                status TEXT NOT NULL,
                request_data TEXT NOT NULL,
                response_data TEXT,
                priority INTEGER DEFAULT 5,
                retry_count INTEGER DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                scheduled_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                completed_at TIMESTAMP
            )
        """)
        
        conn.commit()
        conn.close()
        self.logger.info("SQLite database initialized")
    
    def _init_chroma(self):
        """Initialize ChromaDB collection for code embeddings."""
        if not CHROMADB_AVAILABLE:
            self.logger.warning("ChromaDB not available, skipping embedding initialization")
            return
            
        self.client = chromadb.PersistentClient(path=str(self.chroma_path))
        
        # Create collections for different language types
        self.kotlin_collection = self.client.get_or_create_collection(
            name="kotlin_code_chunks",
            metadata={"language": "kotlin"}
        )
        
        self.java_collection = self.client.get_or_create_collection(
            name="java_code_chunks", 
            metadata={"language": "java"}
        )
        
        self.logger.info("ChromaDB collections initialized")
    
    def store_blueprint(self, blueprint: CodeBlueprint) -> bool:
        """Store code blueprint in SQLite."""
        try:
            conn = sqlite3.connect(str(self.db_path))
            cursor = conn.cursor()
            
            cursor.execute("""
                INSERT OR REPLACE INTO code_blueprints 
                (id, name, description, language, build_tool, source_code, 
                 dependencies, metadata, architect_output_id)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                blueprint.id, blueprint.name, blueprint.description,
                blueprint.language.value, blueprint.build_tool.value,
                blueprint.source_code, json.dumps(blueprint.dependencies),
                json.dumps(blueprint.metadata), blueprint.architect_output_id
            ))
            
            conn.commit()
            conn.close()
            
            # Store embeddings in ChromaDB
            self._store_embeddings(blueprint)
            
            self.logger.info(f"Stored blueprint: {blueprint.id}")
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to store blueprint: {e}")
            return False
    
    def get_blueprint(self, blueprint_id: str) -> Optional[CodeBlueprint]:
        """Retrieve code blueprint from SQLite."""
        try:
            conn = sqlite3.connect(str(self.db_path))
            cursor = conn.cursor()
            
            cursor.execute("SELECT * FROM code_blueprints WHERE id = ?", (blueprint_id,))
            row = cursor.fetchone()
            conn.close()
            
            if row:
                return CodeBlueprint(
                    id=row[0],
                    name=row[1],
                    description=row[2],
                    language=LanguageType(row[3]),
                    build_tool=type(row[4]).value if hasattr(type(row[4]), 'value') else row[4],
                    source_code=row[5],
                    dependencies=json.loads(row[6]) if row[6] else [],
                    metadata=json.loads(row[7]) if row[7] else {},
                    architect_output_id=row[10]
                )
            
            return None
            
        except Exception as e:
            self.logger.error(f"Failed to retrieve blueprint: {e}")
            return None
    
    def _store_embeddings(self, blueprint: CodeBlueprint):
        """Store code chunks as embeddings in ChromaDB."""
        if not CHROMADB_AVAILABLE:
            self.logger.warning("ChromaDB not available, skipping embeddings")
            return
            
        try:
            # Split source code into chunks (simple approach)
            chunks = self._chunk_code(blueprint.source_code)
            
            collection = (self.kotlin_collection if blueprint.language == LanguageType.KOTLIN 
                         else self.java_collection)
            
            if not chunks:
                return
            
            # Prepare data for ChromaDB
            documents = []
            metadatas = []
            ids = []
            
            for i, chunk in enumerate(chunks):
                chunk_id = f"{blueprint.id}_chunk_{i}"
                documents.append(chunk)
                metadatas.append({
                    "blueprint_id": blueprint.id,
                    "chunk_index": i,
                    "language": blueprint.language.value,
                    "file_path": f"generated/{blueprint.name}.{blueprint.language.value}"
                })
                ids.append(chunk_id)
            
            collection.add(
                documents=documents,
                metadatas=metadatas,
                ids=ids
            )
            
        except Exception as e:
            self.logger.error(f"Failed to store embeddings: {e}")
    
    def _chunk_code(self, source_code: str) -> List[str]:
        """Split source code into meaningful chunks."""
        # Simple chunking by lines - can be improved with AST parsing
        lines = source_code.split('\n')
        chunks = []
        current_chunk = []
        
        for line in lines:
            current_chunk.append(line)
            
            # Split on class/function definitions or every 20 lines
            if (line.strip().startswith(('class ', 'fun ', 'fun ', 'interface ', 'enum ')) 
                or len(current_chunk) >= 20):
                
                if current_chunk:
                    chunks.append('\n'.join(current_chunk))
                    current_chunk = []
        
        if current_chunk:
            chunks.append('\n'.join(current_chunk))
        
        return chunks
    
    def search_code_chunks(self, query: str, language: LanguageType, limit: int = 5) -> List[Dict]:
        """Search code chunks using semantic similarity."""
        if not CHROMADB_AVAILABLE:
            self.logger.warning("ChromaDB not available, returning empty search results")
            return []
            
        try:
            collection = (self.kotlin_collection if language == LanguageType.KOTLIN 
                         else self.java_collection)
            
            results = collection.query(
                query_texts=[query],
                n_results=limit
            )
            
            return [
                {
                    "document": doc,
                    "metadata": meta,
                    "distance": dist
                }
                for doc, meta, dist in zip(
                    results['documents'][0],
                    results['metadatas'][0], 
                    results['distances'][0]
                )
            ]
            
        except Exception as e:
            self.logger.error(f"Failed to search code chunks: {e}")
            return []
    
    def get_recent_blueprints(self, limit: int = 10) -> List[CodeBlueprint]:
        """Get recently created blueprints."""
        try:
            conn = sqlite3.connect(str(self.db_path))
            cursor = conn.cursor()
            
            cursor.execute("""
                SELECT * FROM code_blueprints 
                ORDER BY created_at DESC 
                LIMIT ?
            """, (limit,))
            
            rows = cursor.fetchall()
            conn.close()
            
            blueprints = []
            for row in rows:
                blueprints.append(CodeBlueprint(
                    id=row[0],
                    name=row[1],
                    description=row[2],
                    language=LanguageType(row[3]),
                    build_tool=type(row[4]).value if hasattr(type(row[4]), 'value') else row[4],
                    source_code=row[5],
                    dependencies=json.loads(row[6]) if row[6] else [],
                    metadata=json.loads(row[7]) if row[7] else {},
                    architect_output_id=row[10]
                ))
            
            return blueprints
            
        except Exception as e:
            self.logger.error(f"Failed to get recent blueprints: {e}")
            return []