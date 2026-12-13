"""Common adapter interface definitions for the multi-distribution server agent."""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class AdapterResult:
    ok: bool
    operation: str
    message: str
    data: dict[str, Any]


class PackageAdapter(ABC):
    @abstractmethod
    def is_installed(self, package_name: str) -> AdapterResult:
        raise NotImplementedError

    @abstractmethod
    def install_approved(self, package_name: str) -> AdapterResult:
        raise NotImplementedError

    @abstractmethod
    def get_version(self, package_name: str) -> AdapterResult:
        raise NotImplementedError


class ServiceAdapter(ABC):
    @abstractmethod
    def status(self, service_name: str) -> AdapterResult:
        raise NotImplementedError

    @abstractmethod
    def control(self, service_name: str, action: str) -> AdapterResult:
        raise NotImplementedError


class WebServerAdapter(ABC):
    @abstractmethod
    def validate_config(self) -> AdapterResult:
        raise NotImplementedError

    @abstractmethod
    def reload(self) -> AdapterResult:
        raise NotImplementedError


class DatabaseEngineAdapter(ABC):
    @abstractmethod
    def ping(self) -> AdapterResult:
        raise NotImplementedError


class FirewallAdapter(ABC):
    @abstractmethod
    def status(self) -> AdapterResult:
        raise NotImplementedError


class SSLAdapter(ABC):
    @abstractmethod
    def check_certbot(self) -> AdapterResult:
        raise NotImplementedError
