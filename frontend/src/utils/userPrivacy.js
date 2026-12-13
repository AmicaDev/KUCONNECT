export const HIDDEN_INTERNAL_ROLES = new Set([
  "SUPERADMIN",
  "ADMIN",
  "KNOWLEDGE_ADMIN",
  "MODERATOR",
  "DEVELOPER",
  "STAFF",
]);

export function isHiddenInternalUser(user) {
  if (!user) return false;
  if (user.is_staff || user.is_superuser) return true;
  const role = String(user.role || "").toUpperCase();
  return HIDDEN_INTERNAL_ROLES.has(role);
}

export function filterVisiblePeers(list, currentUser) {
  const items = Array.isArray(list) ? list : [];
  if (isHiddenInternalUser(currentUser)) {
    return items;
  }
  return items.filter((item) => !isHiddenInternalUser(item));
}
