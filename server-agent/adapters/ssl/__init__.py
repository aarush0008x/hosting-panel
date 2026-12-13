"""SSL / ACME adapter placeholder — Phase 5."""
from adapters.base import AdapterResult, SSLAdapter


class ACMEAdapter(SSLAdapter):
    def check_certbot(self) -> AdapterResult:
        return AdapterResult(False, "ssl.check_certbot", "Phase 5 execution not yet enabled", {})
