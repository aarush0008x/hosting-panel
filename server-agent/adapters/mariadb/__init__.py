"""MariaDB engine adapter placeholder — Phase 4."""
from adapters.base import AdapterResult, DatabaseEngineAdapter


class MariaDBAdapter(DatabaseEngineAdapter):
    def ping(self) -> AdapterResult:
        return AdapterResult(False, "mariadb.ping", "Phase 4 execution not yet enabled", {})
