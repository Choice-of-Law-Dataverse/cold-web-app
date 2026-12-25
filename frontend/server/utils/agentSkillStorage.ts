import type { H3Event } from "h3";
import { AGENT_SKILLS } from "./agentSkills";

/**
 * Loads a published skill from the bundled server assets.
 */
export async function loadAgentSkill(
  name: string,
  digest: string,
): Promise<string> {
  const raw = await useStorage("assets:server").getItemRaw(
    `agent-skills:${digest}:${name}:SKILL.md`,
  );

  if (!raw) {
    throw createError({
      statusCode: 404,
      statusMessage: "Unknown skill version",
    });
  }

  return typeof raw === "string" ? raw : new TextDecoder().decode(raw);
}

export async function serveAgentSkill(event: H3Event) {
  assertMethod(event, "GET", true);
  const name = getRouterParam(event, "name");
  const version = getRouterParam(event, "digest");
  const skill = AGENT_SKILLS.find((entry) => entry.name === name);
  if (!skill || (version !== undefined && !/^[0-9a-f]{64}$/.test(version))) {
    throw createError({ statusCode: 404, statusMessage: "Unknown skill" });
  }

  const content = await loadAgentSkill(skill.name, version ?? skill.digest);
  setResponseHeaders(event, {
    "content-type": "text/markdown; charset=utf-8",
    "access-control-allow-origin": "*",
    "cache-control": version
      ? "public, max-age=31536000, immutable"
      : "public, max-age=0, must-revalidate",
  });
  return content;
}
