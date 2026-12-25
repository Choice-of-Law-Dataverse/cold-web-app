import { readdirSync, readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, it, expect } from "vitest";
import { AGENT_SKILL_NAMES, buildAgentSkillsIndex } from "./agentSkills";

const SKILLS_DIR = resolve(process.cwd(), "server/assets/agent-skills");

function readSkill(name: string) {
  return readFileSync(resolve(SKILLS_DIR, name, "SKILL.md"), "utf8");
}

describe("buildAgentSkillsIndex", () => {
  it("publishes every skill in the assets folder", () => {
    expect([...AGENT_SKILL_NAMES].sort()).toEqual(
      readdirSync(SKILLS_DIR).sort(),
    );
  });

  it("describes each skill as its own file does", () => {
    const { skills } = buildAgentSkillsIndex(
      AGENT_SKILL_NAMES.map((name) => ({ name, content: readSkill(name) })),
    );

    for (const skill of skills) {
      const content = readSkill(skill.name);
      expect(skill.name).toMatch(/^[a-z0-9]+(-[a-z0-9]+)*$/);
      expect(content).toContain(`\nname: ${skill.name}\n`);
      expect(content).toContain(`\ndescription: ${skill.description}\n`);
      expect(skill.description.length).toBeLessThanOrEqual(1024);
    }
  });

  it("digests the served content", () => {
    const { skills } = buildAgentSkillsIndex([
      { name: "demo", content: "---\nname: demo\ndescription: Demo\n---\n" },
    ]);

    expect(skills[0]).toEqual({
      name: "demo",
      type: "skill-md",
      description: "Demo",
      url: "/.well-known/agent-skills/demo/SKILL.md",
      digest: expect.stringMatching(/^sha256:[0-9a-f]{64}$/),
    });
  });

  it("refuses to publish a skill without a description", () => {
    expect(() =>
      buildAgentSkillsIndex([{ name: "demo", content: "# Demo\n" }]),
    ).toThrow("demo");
  });
});
