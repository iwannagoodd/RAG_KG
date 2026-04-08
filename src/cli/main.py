from __future__ import annotations

import json

import click

from src.agent.unified_core import UnifiedAgent
from src.config import get_settings
from src.logging_config import configure_logging
from src.mcp_server.tools import SQLExecutorTools


@click.group(help="KGB-RAG CLI")
def cli():
    pass


@cli.command("chat", help="启动交互式统一对话")
@click.option("--db", default="", help="切换数据库名称")
@click.option("-v", "--verbose", is_flag=True, help="开启 DEBUG 日志")
def chat_command(db: str, verbose: bool):
    settings = get_settings()
    configure_logging("DEBUG" if verbose else settings.log_level, settings.log_file, settings.log_rich_output)
    agent = UnifiedAgent()
    if db:
        agent.sql_tools.switch_database(db)
    click.echo("进入交互模式，输入 exit 退出。")
    while True:
        q = click.prompt("You")
        if q.strip().lower() in {"exit", "quit"}:
            break
        res = agent.chat(q)
        click.echo(json.dumps(res, ensure_ascii=False, indent=2))


@cli.command("list-db", help="列出数据库")
def list_db():
    tools = SQLExecutorTools()
    click.echo(json.dumps(tools.list_databases(), ensure_ascii=False, indent=2))


@cli.command("schema", help="查看数据库结构")
@click.option("--db", default="", help="数据库名称")
def schema(db: str):
    tools = SQLExecutorTools()
    if db:
        tools.switch_database(db)
    click.echo(json.dumps(tools.get_schema(), ensure_ascii=False, indent=2))


@cli.command("exec", help="直接执行 SQL")
@click.argument("sql")
@click.option("--db", default="", help="数据库名称")
def exec_sql(sql: str, db: str):
    tools = SQLExecutorTools()
    if db:
        tools.switch_database(db)
    click.echo(json.dumps(tools.execute_sql(sql), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    cli()

