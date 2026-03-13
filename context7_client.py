import os
import json
import hashlib
from typing import List, Dict, Any, Optional
from pathlib import Path

class Context7Client:
    """Wrapper for Context7 MCP queries with file-based caching."""

    def __init__(self, cache_dir: str = "best_practices_cache"):
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(exist_ok=True)

    def _get_cache_key(self, query: str) -> str:
        """Generate cache filename from query."""
        hash_key = hashlib.md5(query.lower().encode()).hexdigest()[:12]
        return f"{hash_key}.json"

    def _load_from_cache(self, cache_key: str) -> Optional[Dict[str, Any]]:
        """Load cached result if exists."""
        cache_file = self.cache_dir / cache_key
        if cache_file.exists():
            with open(cache_file, 'r') as f:
                return json.load(f)
        return None

    def _save_to_cache(self, cache_key: str, result: Dict[str, Any]) -> None:
        """Save result to cache."""
        cache_file = self.cache_dir / cache_key
        with open(cache_file, 'w') as f:
            json.dump(result, f, indent=2)

    def query(self, query: str) -> str:
        """
        Query Context7 MCP for best practices.
        Returns formatted results string (from cache if available).
        """
        cache_key = self._get_cache_key(query)

        cached = self._load_from_cache(cache_key)
        if cached:
            return f"[FROM CACHE] {json.dumps(cached, indent=2)}"

        # Execute MCP query — this is a placeholder for the actual MCP integration
        # In practice, the auto_research.py loop calls Claude Code MCP tools directly
        result = self._execute_mcp_query(query)

        self._save_to_cache(cache_key, result)
        return f"[NEW QUERY] {json.dumps(result, indent=2)}"

    def _execute_mcp_query(self, query: str) -> Dict[str, Any]:
        """
        Execute MCP query placeholder.
        Real execution happens via Claude Code's MCP tool calls.
        Returns structured result dict.
        """
        return {
            "query": query,
            "results": [],
            "note": "MCP query to be executed via Claude Code MCP tools"
        }

    def batch_query(self, queries: List[str]) -> List[str]:
        """Execute multiple queries and return formatted results."""
        return [self.query(q) for q in queries]
