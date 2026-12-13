"""Database and DNS management services with strict tenant ownership and validation."""

from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session as OrmSession

from app.core.config import get_settings
from app.core.exceptions import AppException, AuthorizationError, ConflictError, NotFoundError
from app.models.hosting import Database, DatabaseUser, DnsRecord, DnsZone, HostingAccount, HostingPackage
from app.repositories.phase1 import AuditRepository


class DatabaseDnsService:
    def __init__(self, db: OrmSession) -> None:
        self.db = db
        self.settings = get_settings()
        self.audit = AuditRepository(db)

    # --- Databases ---
    def list_databases(self, *, organization_id: UUID, is_platform: bool) -> list[Database]:
        stmt = select(Database).where(Database.deleted_at.is_(None))
        if not is_platform:
            stmt = stmt.where(Database.organization_id == organization_id)
        return list(self.db.scalars(stmt.order_by(Database.created_at.desc())).all())

    def _get_scoped_db(self, db_id: UUID, *, organization_id: UUID, is_platform: bool) -> Database:
        row = self.db.scalar(select(Database).where(Database.id == db_id, Database.deleted_at.is_(None)))
        if row is None:
            raise NotFoundError("Database not found")
        if not is_platform and row.organization_id != organization_id:
            raise AuthorizationError("Cross-organization database access is prohibited")
        return row

    def create_database(
        self,
        *,
        organization_id: UUID,
        actor_user_id: UUID,
        hosting_account_id: UUID,
        name: str,
        engine: str,
        ip_client: str | None,
    ) -> Database:
        account = self.db.scalar(
            select(HostingAccount).where(HostingAccount.id == hosting_account_id, HostingAccount.deleted_at.is_(None))
        )
        if account is None or account.organization_id != organization_id:
            raise NotFoundError("Hosting account not found in organization")

        pkg = self.db.scalar(select(HostingPackage).where(HostingPackage.id == account.package_id))
        if pkg is not None:
            count = int(
                self.db.scalar(
                    select(func.count(Database.id)).where(
                        Database.hosting_account_id == account.id,
                        Database.deleted_at.is_(None),
                    )
                )
                or 0
            )
            if count >= pkg.max_databases:
                raise AppException("Hosting account database quota reached", status_code=403, code="quota_exceeded")

        dup = self.db.scalar(
            select(Database).where(
                Database.organization_id == organization_id,
                Database.name == name,
                Database.deleted_at.is_(None),
            )
        )
        if dup is not None:
            raise ConflictError("Database name already exists in organization")

        row = Database(
            organization_id=organization_id,
            hosting_account_id=account.id,
            name=name,
            engine=engine,
        )
        self.db.add(row)
        self.db.flush()
        self.audit.log(
            organization_id=organization_id,
            actor_user_id=actor_user_id,
            action="database.created",
            resource_type="database",
            resource_id=str(row.id),
            ip_address=ip_client,
            metadata={"name": name, "engine": engine},
        )
        self.db.commit()
        self.db.refresh(row)
        return row

    def delete_database(
        self,
        *,
        db_id: UUID,
        organization_id: UUID,
        is_platform: bool,
        actor_user_id: UUID,
        ip_client: str | None,
    ) -> None:
        row = self._get_scoped_db(db_id, organization_id=organization_id, is_platform=is_platform)
        row.deleted_at = datetime.now(timezone.utc)
        self.audit.log(
            organization_id=row.organization_id,
            actor_user_id=actor_user_id,
            action="database.deleted",
            resource_type="database",
            resource_id=str(row.id),
            ip_address=ip_client,
        )
        self.db.commit()

    def list_database_users(self, *, organization_id: UUID, is_platform: bool) -> list[DatabaseUser]:
        stmt = select(DatabaseUser).where(DatabaseUser.deleted_at.is_(None))
        if not is_platform:
            stmt = stmt.where(DatabaseUser.organization_id == organization_id)
        return list(self.db.scalars(stmt.order_by(DatabaseUser.created_at.desc())).all())

    def create_database_user(
        self,
        *,
        organization_id: UUID,
        is_platform: bool,
        actor_user_id: UUID,
        database_id: UUID,
        username: str,
        privileges: str,
        ip_client: str | None,
    ) -> DatabaseUser:
        db_row = self._get_scoped_db(database_id, organization_id=organization_id, is_platform=is_platform)
        dup = self.db.scalar(
            select(DatabaseUser).where(
                DatabaseUser.organization_id == db_row.organization_id,
                DatabaseUser.username == username,
                DatabaseUser.deleted_at.is_(None),
            )
        )
        if dup is not None:
            raise ConflictError("Database username already exists in organization")

        user_row = DatabaseUser(
            organization_id=db_row.organization_id,
            database_id=db_row.id,
            username=username,
            privileges=privileges,
        )
        self.db.add(user_row)
        self.db.flush()
        self.audit.log(
            organization_id=db_row.organization_id,
            actor_user_id=actor_user_id,
            action="database.user_created",
            resource_type="database_user",
            resource_id=str(user_row.id),
            ip_address=ip_client,
            metadata={"username": username, "privileges": privileges},
        )
        self.db.commit()
        self.db.refresh(user_row)
        return user_row

    # --- DNS ---
    def list_zones(self, *, organization_id: UUID, is_platform: bool) -> list[DnsZone]:
        stmt = select(DnsZone).where(DnsZone.deleted_at.is_(None))
        if not is_platform:
            stmt = stmt.where(DnsZone.organization_id == organization_id)
        return list(self.db.scalars(stmt.order_by(DnsZone.created_at.desc())).all())

    def get_scoped_zone(self, zone_id: UUID, *, organization_id: UUID, is_platform: bool) -> DnsZone:
        zone = self.db.scalar(select(DnsZone).where(DnsZone.id == zone_id, DnsZone.deleted_at.is_(None)))
        if zone is None:
            raise NotFoundError("DNS zone not found")
        if not is_platform and zone.organization_id != organization_id:
            raise AuthorizationError("Cross-organization DNS zone access is prohibited")
        return zone

    def create_zone(
        self,
        *,
        organization_id: UUID,
        actor_user_id: UUID,
        zone_name: str,
        ip_client: str | None,
    ) -> DnsZone:
        clean = zone_name.strip().lower()
        if self.db.scalar(select(DnsZone).where(DnsZone.zone_name == clean, DnsZone.deleted_at.is_(None))) is not None:
            raise ConflictError("DNS zone already exists")

        serial = int(datetime.now(timezone.utc).strftime("%Y%m%d01"))
        zone = DnsZone(organization_id=organization_id, zone_name=clean, serial=serial)
        self.db.add(zone)
        self.db.flush()
        self.audit.log(
            organization_id=organization_id,
            actor_user_id=actor_user_id,
            action="dns.zone_created",
            resource_type="dns_zone",
            resource_id=str(zone.id),
            ip_address=ip_client,
            metadata={"zone_name": clean},
        )
        self.db.commit()
        self.db.refresh(zone)
        return zone

    def list_records(self, *, zone_id: UUID, organization_id: UUID, is_platform: bool) -> list[DnsRecord]:
        zone = self.get_scoped_zone(zone_id, organization_id=organization_id, is_platform=is_platform)
        return list(
            self.db.scalars(
                select(DnsRecord).where(DnsRecord.zone_id == zone.id).order_by(DnsRecord.record_type, DnsRecord.name)
            ).all()
        )

    def create_record(
        self,
        *,
        zone_id: UUID,
        organization_id: UUID,
        is_platform: bool,
        actor_user_id: UUID,
        record_type: str,
        name: str,
        content: str,
        ttl: int,
        priority: int | None,
        ip_client: str | None,
    ) -> DnsRecord:
        zone = self.get_scoped_zone(zone_id, organization_id=organization_id, is_platform=is_platform)
        rec = DnsRecord(
            zone_id=zone.id,
            record_type=record_type,
            name=name.strip(),
            content=content.strip(),
            ttl=ttl,
            priority=priority,
        )
        zone.serial += 1
        self.db.add(rec)
        self.db.flush()
        self.audit.log(
            organization_id=zone.organization_id,
            actor_user_id=actor_user_id,
            action="dns.record_created",
            resource_type="dns_record",
            resource_id=str(rec.id),
            ip_address=ip_client,
            metadata={"zone": zone.zone_name, "type": record_type, "name": name},
        )
        self.db.commit()
        self.db.refresh(rec)
        return rec

    def delete_record(
        self,
        *,
        zone_id: UUID,
        record_id: UUID,
        organization_id: UUID,
        is_platform: bool,
        actor_user_id: UUID,
        ip_client: str | None,
    ) -> None:
        zone = self.get_scoped_zone(zone_id, organization_id=organization_id, is_platform=is_platform)
        rec = self.db.scalar(select(DnsRecord).where(DnsRecord.id == record_id, DnsRecord.zone_id == zone.id))
        if rec is None:
            raise NotFoundError("DNS record not found")
        zone.serial += 1
        self.db.delete(rec)
        self.audit.log(
            organization_id=zone.organization_id,
            actor_user_id=actor_user_id,
            action="dns.record_deleted",
            resource_type="dns_record",
            resource_id=str(record_id),
            ip_address=ip_client,
        )
        self.db.commit()

    def export_bind_zone(self, *, zone_id: UUID, organization_id: UUID, is_platform: bool) -> str:
        zone = self.get_scoped_zone(zone_id, organization_id=organization_id, is_platform=is_platform)
        records = self.list_records(zone_id=zone.id, organization_id=organization_id, is_platform=is_platform)
        lines = [
            f"$ORIGIN {zone.zone_name}.",
            "$TTL 3600",
            f"@ IN SOA ns1.{zone.zone_name}. hostmaster.{zone.zone_name}. ({zone.serial} 3600 900 1209600 300)",
        ]
        for rec in records:
            prio = f"{rec.priority} " if rec.priority is not None else ""
            lines.append(f"{rec.name} {rec.ttl} IN {rec.record_type} {prio}{rec.content}")
        return "\n".join(lines) + "\n"
