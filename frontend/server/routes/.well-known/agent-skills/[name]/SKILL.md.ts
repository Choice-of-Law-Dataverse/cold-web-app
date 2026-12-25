import { AGENT_SKILL_NAMES } from "../../../../utils/agentSkills";
import { loadAgentSkill } from "../../../../utils/agentSkillStorage";

export default defineEventHandler(async (event) => {
  assertMethod(event, "GET", true);
  const name = getRouterParam(event, "name") ?? "";

  if (!AGENT_SKILL_NAMES.includes(name)) {
    throw createError({ statusCode: 404, statusMessage: "Unknown skill" });
  }

  const content = await loadAgentSkill(name);

  setResponseHeaders(event, {
    "content-type": "text/markdown; charset=utf-8",
    "access-control-allow-origin": "*",
    "cache-control": "public, max-age=3600",
  });

  return content;
});
