import {
  AGENT_SKILLS,
  buildAgentSkillsIndex,
} from "../../../utils/agentSkills";
import { loadAgentSkill } from "../../../utils/agentSkillStorage";

export default defineEventHandler(async (event) => {
  assertMethod(event, "GET", true);
  const skills = await Promise.all(
    AGENT_SKILLS.map(async ({ name, digest }) => ({
      name,
      content: await loadAgentSkill(name, digest),
    })),
  );

  setResponseHeaders(event, {
    "content-type": "application/json",
    "access-control-allow-origin": "*",
    "cache-control": "public, max-age=3600",
  });

  return buildAgentSkillsIndex(skills);
});
