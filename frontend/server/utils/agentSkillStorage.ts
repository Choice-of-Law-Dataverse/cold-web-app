import { agentSkillAssetKey } from "./agentSkills";

/**
 * Loads a published skill from the bundled server assets.
 */
export async function loadAgentSkill(name: string): Promise<string> {
  const raw = await useStorage("assets:server").getItemRaw(
    agentSkillAssetKey(name),
  );

  if (!raw) {
    throw new Error(`Agent skill ${name} is missing from the server assets`);
  }

  return typeof raw === "string" ? raw : new TextDecoder().decode(raw);
}
