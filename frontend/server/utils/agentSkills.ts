import { createHash } from "node:crypto";

const AGENT_SKILLS_PATH = "/.well-known/agent-skills";

const SCHEMA_URL = "https://schemas.agentskills.io/discovery/0.2.0/schema.json";

/** Skills published from `server/assets/agent-skills/{name}/SKILL.md`. */
export const AGENT_SKILL_NAMES = ["choice-of-law-research"];

export function agentSkillAssetKey(name: string): string {
  return `agent-skills:${name}:SKILL.md`;
}

function readDescription(name: string, content: string): string {
  const frontmatter = content.match(/^---\n([\s\S]*?)\n---\n/)?.[1] ?? "";
  const description = frontmatter.match(/^description: (.+)$/m)?.[1];

  if (!description) {
    throw new Error(`Agent skill ${name} has no single-line description`);
  }

  return description;
}

/**
 * Agent Skills discovery index.
 *
 * The digest and description come from the file that is served, because clients
 * must reject a skill whose bytes do not match the published digest.
 *
 * @see https://github.com/cloudflare/agent-skills-discovery-rfc
 */
export function buildAgentSkillsIndex(
  skills: { name: string; content: string }[],
) {
  return {
    $schema: SCHEMA_URL,
    skills: skills.map(({ name, content }) => ({
      name,
      type: "skill-md",
      description: readDescription(name, content),
      url: `${AGENT_SKILLS_PATH}/${name}/SKILL.md`,
      digest: `sha256:${createHash("sha256").update(content).digest("hex")}`,
    })),
  };
}
