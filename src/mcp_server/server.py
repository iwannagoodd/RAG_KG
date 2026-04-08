from __future__ import annotations

"""
Lightweight MCP server bootstrap.
If `mcp` SDK is installed, tools are exposed as MCP tools.
"""

from src.mcp_server.tools import CalculatorTools, DocumentTools, RAGTools, SQLExecutorTools


def main() -> None:
    try:
        from mcp.server.fastmcp import FastMCP
    except Exception as exc:  # pragma: no cover
        raise RuntimeError(
            "未安装 MCP SDK。请先安装 `mcp` 后再运行：python -m src.mcp_server.server"
        ) from exc

    sql = SQLExecutorTools()
    rag = RAGTools()
    calc = CalculatorTools()
    doc = DocumentTools()

    mcp = FastMCP("kgb-rag-mcp")

    @mcp.tool()
    def list_databases():
        return sql.list_databases()

    @mcp.tool()
    def switch_database(db_name: str):
        return sql.switch_database(db_name)

    @mcp.tool()
    def get_schema():
        return sql.get_schema()

    @mcp.tool()
    def get_schema_text():
        return sql.get_schema_text()

    @mcp.tool()
    def execute_sql(sql_text: str):
        return sql.execute_sql(sql_text)

    @mcp.tool()
    def rag_query(question: str):
        return rag.rag_query(question)

    @mcp.tool()
    def calculate(expression: str):
        return calc.calculate(expression)

    @mcp.tool()
    def read_file(path: str):
        return doc.read_file(path)

    @mcp.tool()
    def write_file(path: str, content: str, append: bool = False):
        return doc.write_file(path, content, append)

    @mcp.tool()
    def edit_file(path: str, old_text: str, new_text: str):
        return doc.edit_file(path, old_text, new_text)

    mcp.run()


if __name__ == "__main__":
    main()

