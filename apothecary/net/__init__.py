"""
Networking-related runtime applications.
"""

# third-party
from runtimepy.net.arbiter import AppInfo
from runtimepy.net.http.header import RequestHeader
from runtimepy.net.tcp.http import HttpConnection


async def trigger_html_app_compose(app: AppInfo) -> int:
    """Waits for the stop signal to be set."""

    if "runtimepy_http_server" in app.ports:
        conn = await HttpConnection.create_connection(
            host="localhost", port=app.ports["runtimepy_http_server"]
        )
        async with conn.process_then_disable(stop_sig=app.stop):
            prefixes = "/".join(app.config_param("http_app_prefixes", []))
            app_path = app.config_param("http_app_paths", ["/app.html"])[0]
            result = await conn.request(
                RequestHeader(target=f"/{prefixes}{app_path}")
            )
            app.logger.info("app preload response headers: %s", result[0])

    return 0
