"""MCP server (streamable HTTP) that lets Claude search the local PDF library.
Endpoint: http://<server-ip>:8765/mcp
"""
import os

try:                                                    # MCP Python SDK v2.x
    from mcp.server.mcpserver import MCPServer as _Server
    SDK_V2 = True
except ImportError:                                     # MCP Python SDK v1.x
    from mcp.server.fastmcp import FastMCP as _Server
    SDK_V2 = False

import common as C

HOST = os.environ.get("MCP_HOST", "0.0.0.0")
PORT = int(os.environ.get("MCP_PORT", "8765"))
MAX_PAGES = 10

INSTRUCTIONS = (
    "Private library of long PDF documents (manuals, standards, tenders, product and "
    "licensing guides). Use search_docs first. Always cite document name and page numbers. "
    "If a hit looks relevant but incomplete, call get_pages to read the surrounding pages. "
    "Use must_contain for exact terms such as product codes, SKUs, clause numbers, acronyms."
)
_kw = {} if SDK_V2 else {"host": HOST, "port": PORT}
mcp = _Server("docs-rag", instructions=INSTRUCTIONS, **_kw)


@mcp.tool()
def list_docs() -> str:
    """List all indexed documents with page count, chunk count and ingestion date."""
    reg = C.load_registry()
    if not reg:
        return "No documents indexed yet."
    rows = sorted(reg.values(), key=lambda e: e["doc_name"].lower())
    return "\n".join(
        f"- {e['doc_name']} | {e['pages']} pages | {e.get('parents', '?')} sections | "
        f"{'OCR | ' if e.get('ocr') else ''}{e['ingested_at'][:10]}"
        for e in rows
    )


@mcp.tool()
def search_docs(query: str, doc_name: str = "", must_contain: str = "", top_k: int = 6) -> str:
    """Hybrid search (meaning + keywords) over the PDF library. Returns the best sections,
    each with document name, page range, section path, the exact matching sentence(s) and
    the surrounding section text.

    Args:
        query: Question or topic in natural language (English or Arabic).
        doc_name: Optional. Limit search to documents whose name contains this text.
        must_contain: Optional. Exact word(s) that must appear in the passage
            (product codes, clause numbers, acronyms). All words must be present.
        top_k: Number of sections to return (1-15). Default 6.
    """
    points, err = C.search(query, doc_name, must_contain, top_k)
    return err or C.format_hits(points)


@mcp.tool()
def get_pages(doc_name: str, start_page: int, end_page: int = 0) -> str:
    """Return the full text of a page range from one document (max 10 pages per call).

    Args:
        doc_name: Document name (or a unique part of it) as shown by list_docs / search_docs.
        start_page: First page (1-based).
        end_page: Last page. Default = start_page.
    """
    matches = C.resolve_docs(doc_name)
    if not matches:
        return f"No indexed document matches '{doc_name}'. Use list_docs."
    if len(matches) > 1:
        return "More than one document matches. Be more specific:\n" + "\n".join(
            f"- {m['doc_name']}" for m in matches)
    entry = matches[0]
    end_page = end_page or start_page
    end_page = min(end_page, start_page + MAX_PAGES - 1, entry["pages"])
    pages = C.read_pages(entry, start_page, end_page)
    if not pages:
        return f"No pages in range. '{entry['doc_name']}' has {entry['pages']} pages."
    return "\n\n".join(
        f"===== {entry['doc_name']} | page {p['page']}"
        + (f" | {p['section']}" if p["section"] else "") + f" =====\n{p['text']}"
        for p in pages
    )


if __name__ == "__main__":
    if SDK_V2:
        mcp.run("streamable-http", host=HOST, port=PORT)
    else:
        mcp.run(transport="streamable-http")
