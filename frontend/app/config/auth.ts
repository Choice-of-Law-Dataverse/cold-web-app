const AUTH0_ROLES_CLAIM = "https://cold.global/roles";

const MODERATOR_ROLES = ["editor", "admin"];

/** Whether a signed-in user may moderate, going by the roles in their session. */
export function isModerator(
  user: Record<string, unknown> | null | undefined,
): boolean {
  const roles = user?.[AUTH0_ROLES_CLAIM];
  return (
    Array.isArray(roles) &&
    roles.some(
      (role) =>
        typeof role === "string" &&
        MODERATOR_ROLES.includes(role.toLowerCase()),
    )
  );
}
