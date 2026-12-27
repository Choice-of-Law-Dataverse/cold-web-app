import {
  AGENT_SKILL_NAMES,
  buildAgentSkillsIndex,
} from "../../../utils/agentSkills";
import { loadAgentSkill } from "../../../utils/agentSkillStorage";

export default defineEventHandler(async (event) => {
  assertMethod(event, "GET", true);
  const skills = await Promise.all(
    AGENT_SKILL_NAMES.map(async (name) => ({
      name,
      content: await loadAgentSkill(name),
    })),
  );

  setResponseHeaders(event, {
    "content-type": "application/json",
    "access-control-allow-origin": "*",
    "cache-control": "public, max-age=3600",
  });

  return buildAgentSkillsIndex(skills);
});
