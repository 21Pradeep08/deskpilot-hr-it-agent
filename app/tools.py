"""MCP server. The demo has exactly one authenticated principal, fixed server-side."""

import os
from typing import Literal
from uuid import UUID

import psycopg
import uvicorn
from mcp.server.fastmcp import FastMCP
from mcp.server.transport_security import TransportSecuritySettings

from app.boundary import ServiceAuth

EMPLOYEE = "E102"
mcp = FastMCP(
    "People services",
    host=os.getenv("MCP_BIND", "127.0.0.1"),
    port=8010,
    stateless_http=True,
    json_response=True,
    transport_security=TransportSecuritySettings(
        enable_dns_rebinding_protection=True,
        allowed_hosts=["tools:8010", "127.0.0.1:8010", "localhost:8010"],
    ),
)


def connection():
    return psycopg.connect(os.environ["DESK_DSN"], connect_timeout=4)


@mcp.tool()
def get_leave_balance() -> int:
    """Read remaining annual days for this employee."""
    with connection() as db:
        return db.execute(
            "SELECT balance FROM employees WHERE id=%s", (EMPLOYEE,)
        ).fetchone()[0]


@mcp.tool()
def get_leave_requests() -> str:
    """Read this employee's latest leave request status."""
    with connection() as db:
        return db.execute(
            "SELECT request FROM employees WHERE id=%s", (EMPLOYEE,)
        ).fetchone()[0]


@mcp.tool()
def get_assigned_assets() -> str:
    """Read this employee's assigned laptop."""
    with connection() as db:
        return db.execute(
            "SELECT asset FROM employees WHERE id=%s", (EMPLOYEE,)
        ).fetchone()[0]


@mcp.tool()
def get_ticket_status(number: int) -> str:
    """Check the status of an owned ticket."""
    with connection() as db:
        row = db.execute(
            "SELECT status FROM tickets WHERE employee=%s AND id=%s", (EMPLOYEE, number)
        ).fetchone()
        return row[0] if row else "No matching ticket"


@mcp.tool()
def create_ticket(
    request_id: UUID,
    issue: Literal["Damaged laptop", "VPN issue", "Account access", "IT support"],
) -> int:
    """Record a confirmed request once, even on retry."""
    with connection() as db:
        db.execute(
            "INSERT INTO tickets(employee,request_id,issue) VALUES(%s,%s,%s) ON CONFLICT(request_id) DO NOTHING",
            (EMPLOYEE, request_id, issue),
        )
        return db.execute(
            "SELECT id FROM tickets WHERE request_id=%s AND employee=%s",
            (request_id, EMPLOYEE),
        ).fetchone()[0]


if __name__ == "__main__":
    uvicorn.run(
        ServiceAuth(mcp.streamable_http_app()),
        host=os.getenv("MCP_BIND", "127.0.0.1"),
        port=8010,
    )
