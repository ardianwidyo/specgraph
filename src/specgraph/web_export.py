"""Export a Relate graph to a JSON bundle for the zero-install browser explorer.

Implements FR-012.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from specgraph import queries
from specgraph.store import DEFAULT_DB, Store


def export_graph(store: Store) -> dict[str, Any]:
    """Extract nodes, edges, status, and gaps for the browser explorer. Implements FR-012."""
    node_rows = store.run(
        "MATCH (n) WHERE NOT n:Commit "
        "RETURN labels(n)[0] AS label, "
        "coalesce(n.id, n.path, n.name, n.sha) AS id, "
        "coalesce(n.key, n.name, n.path, n.id) AS short_label, "
        "coalesce(n.text, n.title, n.qualname, n.path, n.name, '') AS detail, "
        "n.done AS done, n.is_test AS is_test, n.exists AS exists, "
        "n.priority AS priority, n.feature AS feature "
        "ORDER BY label, id"
    )
    edge_rows = store.run(
        "MATCH (a)-[r]->(b) WHERE NOT a:Commit AND NOT b:Commit "
        "RETURN coalesce(a.id, a.path, a.name, a.sha) AS source, "
        "type(r) AS rel, "
        "coalesce(b.id, b.path, b.name, b.sha) AS target "
        "ORDER BY source, rel, target"
    )
    return {
        "nodes": node_rows,
        "edges": edge_rows,
        "status": queries.status(store),
        "gaps": queries.gaps(store),
    }


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint to write a JSON bundle for ``web/index.html``. Implements FR-012."""
    p = argparse.ArgumentParser(description="Export a SpecGraph Relate DB to JSON for web/")
    p.add_argument("--db", default=DEFAULT_DB)
    p.add_argument("--out", default="web/demo-graph.json")
    a = p.parse_args(argv)
    with Store(a.db, read_only=True) as store:
        bundle = export_graph(store)
    out_path = Path(a.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(bundle, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"✓ exported {len(bundle['nodes'])} nodes, {len(bundle['edges'])} edges -> {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
