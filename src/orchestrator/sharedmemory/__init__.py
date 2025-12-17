"""
SharedMemory persistence layer with SQLite and PostgreSQL support
"""
from abc import ABC, abstractmethod
from typing import Dict, Any, Optional, List
from dataclasses import dataclass
from datetime import datetime
import json
import uuid


@dataclass
class MemoryEntry:
    """Entry in shared memory"""
    id: str
    key: str
    value: Any
    namespace: str
    created_at: datetime
    updated_at: datetime
    ttl: Optional[int] = None  # Time to live in seconds
    metadata: Optional[Dict[str, Any]] = None


class SharedMemoryInterface(ABC):
    """Abstract interface for SharedMemory implementations"""

    @abstractmethod
    async def store(self, key: str, value: Any, namespace: str = "default", 
                   ttl: Optional[int] = None, metadata: Optional[Dict[str, Any]] = None) -> str:
        """Store a value in memory"""
        pass

    @abstractmethod
    async def retrieve(self, key: str, namespace: str = "default") -> Optional[Any]:
        """Retrieve a value from memory"""
        pass

    @abstractmethod
    async def delete(self, key: str, namespace: str = "default") -> bool:
        """Delete a value from memory"""
        pass

    @abstractmethod
    async def list_keys(self, namespace: str = "default", pattern: Optional[str] = None) -> List[str]:
        """List keys in namespace"""
        pass

    @abstractmethod
    async def clear_namespace(self, namespace: str = "default") -> int:
        """Clear all keys in namespace"""
        pass

    @abstractmethod
    async def get_stats(self) -> Dict[str, Any]:
        """Get memory statistics"""
        pass

    @abstractmethod
    async def cleanup_expired(self) -> int:
        """Cleanup expired entries"""
        pass


class SQLiteMemoryStore(SharedMemoryInterface):
    """SQLite implementation of SharedMemory"""

    def __init__(self, db_path: str = "shared_memory.db"):
        self.db_path = db_path
        self._initialized = False

    async def initialize(self) -> None:
        """Initialize SQLite database"""
        import aiosqlite
        
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute("""
                CREATE TABLE IF NOT EXISTS memory_entries (
                    id TEXT PRIMARY KEY,
                    key TEXT NOT NULL,
                    value TEXT NOT NULL,
                    namespace TEXT NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    ttl INTEGER,
                    metadata TEXT
                )
            """)
            
            await db.execute("""
                CREATE INDEX IF NOT EXISTS idx_namespace_key 
                ON memory_entries (namespace, key)
            """)
            
            await db.execute("""
                CREATE INDEX IF NOT EXISTS idx_namespace 
                ON memory_entries (namespace)
            """)
            
            await db.commit()
        self._initialized = True

    async def store(self, key: str, value: Any, namespace: str = "default", 
                   ttl: Optional[int] = None, metadata: Optional[Dict[str, Any]] = None) -> str:
        import aiosqlite
        
        if not self._initialized:
            await self.initialize()

        entry_id = str(uuid.uuid4())
        value_json = json.dumps(value)
        metadata_json = json.dumps(metadata) if metadata else None

        async with aiosqlite.connect(self.db_path) as db:
            await db.execute("""
                INSERT INTO memory_entries (id, key, value, namespace, ttl, metadata)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (entry_id, key, value_json, namespace, ttl, metadata_json))
            await db.commit()

        return entry_id

    async def retrieve(self, key: str, namespace: str = "default") -> Optional[Any]:
        import aiosqlite
        
        if not self._initialized:
            await self.initialize()

        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            cursor = await db.execute("""
                SELECT value FROM memory_entries 
                WHERE key = ? AND namespace = ?
                AND (ttl IS NULL OR datetime(updated_at, '+' || ttl || ' seconds') > datetime('now'))
            """, (key, namespace))
            
            row = await cursor.fetchone()
            if row:
                return json.loads(row['value'])
            return None

    async def delete(self, key: str, namespace: str = "default") -> bool:
        import aiosqlite
        
        if not self._initialized:
            await self.initialize()

        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute("""
                DELETE FROM memory_entries WHERE key = ? AND namespace = ?
            """, (key, namespace))
            await db.commit()
            return cursor.rowcount > 0

    async def list_keys(self, namespace: str = "default", pattern: Optional[str] = None) -> List[str]:
        import aiosqlite
        
        if not self._initialized:
            await self.initialize()

        query = "SELECT key FROM memory_entries WHERE namespace = ?"
        params = [namespace]

        if pattern:
            query += " AND key LIKE ?"
            params.append(pattern)

        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            cursor = await db.execute(query, params)
            rows = await cursor.fetchall()
            return [row['key'] for row in rows]

    async def clear_namespace(self, namespace: str = "default") -> int:
        import aiosqlite
        
        if not self._initialized:
            await self.initialize()

        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute("""
                DELETE FROM memory_entries WHERE namespace = ?
            """, (namespace,))
            await db.commit()
            return cursor.rowcount

    async def get_stats(self) -> Dict[str, Any]:
        import aiosqlite
        
        if not self._initialized:
            await self.initialize()

        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            
            # Total entries
            cursor = await db.execute("SELECT COUNT(*) as count FROM memory_entries")
            total_count = (await cursor.fetchone())['count']
            
            # Namespace counts
            cursor = await db.execute("""
                SELECT namespace, COUNT(*) as count 
                FROM memory_entries 
                GROUP BY namespace
            """)
            namespace_counts = {row['namespace']: row['count'] for row in await cursor.fetchall()}
            
            # Total memory usage (approximate)
            cursor = await db.execute("""
                SELECT SUM(LENGTH(value) + LENGTH(key)) as size 
                FROM memory_entries
            """)
            size_result = await cursor.fetchone()
            total_size = size_result['size'] if size_result['size'] else 0

        return {
            "total_entries": total_count,
            "namespace_counts": namespace_counts,
            "total_size_bytes": total_size,
            "database_path": self.db_path
        }

    async def cleanup_expired(self) -> int:
        import aiosqlite
        
        if not self._initialized:
            await self.initialize()

        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute("""
                DELETE FROM memory_entries 
                WHERE ttl IS NOT NULL 
                AND datetime(updated_at, '+' || ttl || ' seconds') <= datetime('now')
            """)
            await db.commit()
            return cursor.rowcount


class PostgreSQLMemoryStore(SharedMemoryInterface):
    """PostgreSQL implementation of SharedMemory"""

    def __init__(self, connection_string: str):
        self.connection_string = connection_string
        self._initialized = False

    async def initialize(self) -> None:
        """Initialize PostgreSQL database"""
        import asyncpg
        
        conn = await asyncpg.connect(self.connection_string)
        try:
            await conn.execute("""
                CREATE TABLE IF NOT EXISTS memory_entries (
                    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
                    key TEXT NOT NULL,
                    value JSONB NOT NULL,
                    namespace TEXT NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    ttl INTEGER,
                    metadata JSONB
                )
            """)
            
            await conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_namespace_key 
                ON memory_entries (namespace, key)
            """)
            
            await conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_namespace 
                ON memory_entries (namespace)
            """)
            
            await conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_ttl 
                ON memory_entries (updated_at, ttl) 
                WHERE ttl IS NOT NULL
            """)
        finally:
            await conn.close()
        self._initialized = True

    async def _get_connection(self):
        """Get asyncpg connection"""
        import asyncpg
        return await asyncpg.connect(self.connection_string)

    async def store(self, key: str, value: Any, namespace: str = "default", 
                   ttl: Optional[int] = None, metadata: Optional[Dict[str, Any]] = None) -> str:
        if not self._initialized:
            await self.initialize()

        conn = await self._get_connection()
        try:
            entry_id = await conn.fetchval("""
                INSERT INTO memory_entries (key, value, namespace, ttl, metadata)
                VALUES ($1, $2, $3, $4, $5)
                RETURNING id
            """, key, json.dumps(value), namespace, ttl, json.dumps(metadata) if metadata else None)
            return str(entry_id)
        finally:
            await conn.close()

    async def retrieve(self, key: str, namespace: str = "default") -> Optional[Any]:
        if not self._initialized:
            await self.initialize()

        conn = await self._get_connection()
        try:
            row = await conn.fetchrow("""
                SELECT value FROM memory_entries 
                WHERE key = $1 AND namespace = $2
                AND (ttl IS NULL OR updated_at + (ttl || ' seconds')::INTERVAL > CURRENT_TIMESTAMP)
            """, key, namespace)
            
            if row:
                return json.loads(row['value'])
            return None
        finally:
            await conn.close()

    async def delete(self, key: str, namespace: str = "default") -> bool:
        if not self._initialized:
            await self.initialize()

        conn = await self._get_connection()
        try:
            result = await conn.execute("""
                DELETE FROM memory_entries WHERE key = $1 AND namespace = $2
            """, key, namespace)
            return "DELETE 1" in result
        finally:
            await conn.close()

    async def list_keys(self, namespace: str = "default", pattern: Optional[str] = None) -> List[str]:
        if not self._initialized:
            await self.initialize()

        conn = await self._get_connection()
        try:
            if pattern:
                rows = await conn.fetch("""
                    SELECT key FROM memory_entries 
                    WHERE namespace = $1 AND key LIKE $2
                """, namespace, pattern)
            else:
                rows = await conn.fetch("""
                    SELECT key FROM memory_entries WHERE namespace = $1
                """, namespace)
            
            return [row['key'] for row in rows]
        finally:
            await conn.close()

    async def clear_namespace(self, namespace: str = "default") -> int:
        if not self._initialized:
            await self.initialize()

        conn = await self._get_connection()
        try:
            result = await conn.execute("""
                DELETE FROM memory_entries WHERE namespace = $1
            """, namespace)
            # Parse result to get count
            if "DELETE " in result:
                return int(result.split()[1])
            return 0
        finally:
            await conn.close()

    async def get_stats(self) -> Dict[str, Any]:
        if not self._initialized:
            await self.initialize()

        conn = await self._get_connection()
        try:
            # Total entries
            total_count = await conn.fetchval("SELECT COUNT(*) FROM memory_entries")
            
            # Namespace counts
            namespace_rows = await conn.fetch("""
                SELECT namespace, COUNT(*) as count 
                FROM memory_entries 
                GROUP BY namespace
            """)
            namespace_counts = {row['namespace']: row['count'] for row in namespace_rows}
            
            # Total memory usage (approximate)
            total_size = await conn.fetchval("""
                SELECT SUM(OCTET_LENGTH(value::text) + OCTET_LENGTH(key)) as size 
                FROM memory_entries
            """)

            return {
                "total_entries": total_count,
                "namespace_counts": namespace_counts,
                "total_size_bytes": total_size or 0,
                "connection_string": self.connection_string
            }
        finally:
            await conn.close()

    async def cleanup_expired(self) -> int:
        if not self._initialized:
            await self.initialize()

        conn = await self._get_connection()
        try:
            result = await conn.execute("""
                DELETE FROM memory_entries 
                WHERE ttl IS NOT NULL 
                AND updated_at + (ttl || ' seconds')::INTERVAL <= CURRENT_TIMESTAMP
            """)
            if "DELETE " in result:
                return int(result.split()[1])
            return 0
        finally:
            await conn.close()


class SharedMemoryManager:
    """Manager for SharedMemory instances"""

    def __init__(self):
        self._stores: Dict[str, SharedMemoryInterface] = {}

    def register_store(self, name: str, store: SharedMemoryInterface) -> None:
        """Register a memory store"""
        self._stores[name] = store

    def get_store(self, name: str = "default") -> SharedMemoryInterface:
        """Get memory store by name"""
        return self._stores.get(name)

    async def initialize_stores(self) -> None:
        """Initialize all registered stores"""
        for store in self._stores.values():
            if hasattr(store, 'initialize'):
                await store.initialize()

    def list_stores(self) -> List[str]:
        """List all registered store names"""
        return list(self._stores.keys())