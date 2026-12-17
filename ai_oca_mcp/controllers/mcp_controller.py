import json
import re

from odoo import fields, http
from odoo.http import request


class McpController(http.Controller):
    def _mcp_error(self, payload_id, code, message, status=200):
        headers = None
        if status == 401:
            headers = [("WWW-Authenticate", "Bearer")]
        return request.make_json_response(
            {
                "jsonrpc": "2.0",
                "id": payload_id,
                "error": {"code": code, "message": message},
            },
            headers=headers,
            status=status,
        )

    @http.route(
        "/mcp/<string:key>",
        type="http",
        auth="none",
        methods=["POST"],
        csrf=False,
        readonly=False,
    )
    def mcp_endpoint(self, key, **kwargs):
        try:
            payload = json.loads(request.httprequest.get_data(as_text=True))
        except ValueError:
            payload = None
        if not isinstance(payload, dict):
            return self._mcp_error(None, -32700, "Parse error", status=400)
        match = re.match(
            r"Bearer (.+)", request.httprequest.headers.get("Authorization", "")
        )
        if not match:
            return self._mcp_error(
                payload.get("id"), -32000, "Connection failed", status=401
            )
        security_key = match.group(1).strip()
        server_id, expiration_date = (
            request.env["mcp.server.key"]
            .sudo()
            ._get_mcp_server_by_key(key, security_key)
        )
        if expiration_date and expiration_date < fields.Datetime.now():
            request.env["mcp.server.key"].sudo().browse(server_id).expire_key()
            server_id = False
        if not server_id:
            return self._mcp_error(
                payload.get("id"), -32000, "Connection failed", status=401
            )
        mcp_server_key = request.env["mcp.server.key"].sudo().browse(server_id)
        mcp_server_key = mcp_server_key.with_user(mcp_server_key.user_id.id)
        method = payload.get("method")
        if method == "initialize":
            result = {
                "protocolVersion": "2025-03-26",
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "odoo-mcp", "version": "0.1.0"},
                "instructions": mcp_server_key.server_id._get_instructions(),
            }
            return request.make_json_response(
                {
                    "jsonrpc": "2.0",
                    "id": payload.get("id"),
                    "result": result,
                }
            )

        if method == "tools/list":
            return request.make_json_response(mcp_server_key._tools_list(payload))

        if method == "tools/call":
            return request.make_json_response(mcp_server_key._tools_call(payload))

        return self._mcp_error(payload.get("id"), -32601, "Method not found")
