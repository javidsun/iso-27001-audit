class AccessControlError(Exception):
    pass


class AccessControl:
    def __init__(self, client_id: str, required_group_prefix: str = "/org-") -> None:
        self._client_id = client_id
        self._required_group_prefix = required_group_prefix

    def extract_roles(self, claims: dict) -> list[str]:
        resource_access = claims.get("resource_access", {})
        if not isinstance(resource_access, dict):
            return []

        client_block = resource_access.get(self._client_id, {})
        if not isinstance(client_block, dict):
            return []

        roles = client_block.get("roles", [])
        if not isinstance(roles, list):
            return []

        return [role for role in roles if isinstance(role, str)]

    def extract_tenant_group(self, claims: dict) -> str:
        groups = claims.get("groups", [])
        if not isinstance(groups, list):
            raise AccessControlError("JWT groups claim is missing or invalid")

        tenant_group = next(
            (
                group for group in groups
                if isinstance(group, str) and group.startswith(self._required_group_prefix)
            ),
            None,
        )
        if tenant_group is None:
            raise AccessControlError("Tenant group not found in JWT")
        return tenant_group
