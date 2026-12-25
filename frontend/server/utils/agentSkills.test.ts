import { createHash } from "node:crypto";
import { readdirSync, readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, it, expect } from "vitest";
import { AGENT_SKILLS, buildAgentSkillsIndex } from "./agentSkills";

const SKILLS_DIR = resolve(process.cwd(), "server/assets/agent-skills");

function readSkill(name: string, digest: string) {
  return readFileSync(resolve(SKILLS_DIR, digest, name, "SKILL.md"), "utf8");
}

describe("buildAgentSkillsIndex", () => {
  it("keeps every published version at the digest of its bytes", () => {
    const names = new Set<string>();
    for (const digest of readdirSync(SKILLS_DIR)) {
      for (const name of readdirSync(resolve(SKILLS_DIR, digest))) {
        names.add(name);
        const hash = createHash("sha256")
          .update(readSkill(name, digest))
          .digest("hex");
        expect(hash).toBe(digest);
      }
    }
    expect(AGENT_SKILLS.map(({ name }) => name).sort()).toEqual(
      [...names].sort(),
    );
  });

  it("describes each skill as its own file does", () => {
    const { skills } = buildAgentSkillsIndex(
      AGENT_SKILLS.map(({ name, digest }) => ({
        name,
        content: readSkill(name, digest),
      })),
    );

    for (const skill of skills) {
      const content = readSkill(
        skill.name,
        skill.digest.slice("sha256:".length),
      );
      expect(skill.name).toMatch(/^[a-z0-9]+(-[a-z0-9]+)*$/);
      expect(content).toContain(`\nname: ${skill.name}\n`);
      expect(content).toContain(`\ndescription: ${skill.description}\n`);
      expect(skill.description.length).toBeLessThanOrEqual(1024);
    }
  });

  it("digests the served content", () => {
    const content = "---\nname: demo\ndescription: Demo\n---\n";
    const digest = createHash("sha256").update(content).digest("hex");
    const { skills } = buildAgentSkillsIndex([{ name: "demo", content }]);

    expect(skills[0]).toEqual({
      name: "demo",
      type: "skill-md",
      description: "Demo",
      url: `/.well-known/agent-skills/versions/${digest}/demo/SKILL.md`,
      digest: `sha256:${digest}`,
    });
  });

  it("refuses to publish a skill without a description", () => {
    expect(() =>
      buildAgentSkillsIndex([{ name: "demo", content: "# Demo\n" }]),
    ).toThrow("demo");
  });
});
