from __future__ import annotations

import os
from dataclasses import dataclass

import structlog
from ldap3 import ALL_ATTRIBUTES, Connection, Server, SAFE_SYNC, Tls
from ldap3.core.exceptions import LDAPException

logger = structlog.get_logger()


@dataclass
class ADUser:
    username: str
    dn: str
    display_name: str
    email: str
    groups: list[str]


class ADClient:
    def __init__(
        self,
        server: str | None = None,
        base_dn: str | None = None,
        bind_user: str | None = None,
        bind_password: str | None = None,
    ) -> None:
        self._server_url = server or os.environ["AD_SERVER"]
        self._base_dn = base_dn or os.environ["AD_BASE_DN"]
        self._bind_user = bind_user or os.environ["AD_BIND_USER"]
        self._bind_password = bind_password or os.environ["AD_BIND_PASSWORD"]
        self._user_search_base = os.environ.get("AD_USER_SEARCH_BASE", self._base_dn)
        self._group_search_base = os.environ.get("AD_GROUP_SEARCH_BASE", self._base_dn)

    def test_connection(self) -> bool:
        try:
            server = Server(self._server_url, get_info=None)
            with Connection(server, self._bind_user, self._bind_password, auto_bind=True):
                return True
        except LDAPException:
            return False

    def authenticate(self, username: str, password: str) -> ADUser | None:
        try:
            server = Server(self._server_url, get_info=None)
            # First bind with service account to look up the user DN
            with Connection(server, self._bind_user, self._bind_password, auto_bind=True) as conn:
                conn.search(
                    self._user_search_base,
                    f"(sAMAccountName={username})",
                    attributes=["distinguishedName", "displayName", "mail", "memberOf"],
                )
                if not conn.entries:
                    logger.warning("ad.user_not_found", username=username)
                    return None
                entry = conn.entries[0]
                user_dn = str(entry.distinguishedName)
                display_name = str(entry.displayName) if entry.displayName else username
                email = str(entry.mail) if entry.mail else ""
                raw_groups = entry.memberOf.values if entry.memberOf else []
                groups = [g.split(",")[0].replace("CN=", "") for g in raw_groups]

            # Bind as the user to verify password
            with Connection(server, user_dn, password, auto_bind=True):
                pass

            logger.info("ad.authenticated", username=username)
            return ADUser(
                username=username,
                dn=user_dn,
                display_name=display_name,
                email=email,
                groups=groups,
            )
        except LDAPException as exc:
            logger.warning("ad.auth_failed", username=username, error=str(exc))
            return None
