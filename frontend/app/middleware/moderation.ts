import { isModerator } from "@/config/auth";

export default defineNuxtRouteMiddleware(async (to) => {
  const session = useUser();

  if (!session.value) {
    return navigateTo(
      `/auth/login?returnTo=${encodeURIComponent(to.fullPath)}`,
      { external: true },
    );
  }

  if (!isModerator(session.value)) {
    throw createError({
      statusCode: 403,
      statusMessage: "Access Denied",
      message: "You do not have permission to access this page.",
    });
  }
});
