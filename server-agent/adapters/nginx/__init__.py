"""Nginx web server adapter placeholder — Phase 2/3."""
from adapters.base import AdapterResult, WebServerAdapter


class NginxAdapter(WebServerAdapter):
    def validate_config(self) -> AdapterResult:
        return AdapterResult(False, "nginx.validate", "Phase 2/3 execution not yet enabled", {})

    def reload(self) -> AdapterResult:
        return AdapterResult(False, "nginx.reload", "Phase 2/3 execution not yet enabled", {})
