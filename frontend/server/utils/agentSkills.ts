import { createHash } from "node:crypto";

const AGENT_SKILLS_PATH = "/.well-known/agent-skills";

const SCHEMA_URL = "https://schemas.agentskills.io/discovery/0.2.0/schema.json";

/** Current releases. Older versions stay available for cached indexes. */
export const AGENT_SKILLS = [
  {
    name: "choice-of-law-research",
    digest: "66d34ed078ffd99b29d84bfe6d1d8d3f1215ca2db9e50bb8cc5c8e718fac0301",
  },
];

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
    skills: skills.map(({ name, content }) => {
      const digest = createHash("sha256").update(content).digest("hex");
      return {
        name,
        type: "skill-md",
        description: readDescription(name, content),
        url: `${AGENT_SKILLS_PATH}/versions/${digest}/${name}/SKILL.md`,
        digest: `sha256:${digest}`,
      };
    }),
  };
}
