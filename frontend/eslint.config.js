import { createConfigForNuxt } from "@nuxt/eslint-config/flat";
import perfectionist from "eslint-plugin-perfectionist";

const TEST_FILES = ["**/*.test.ts", "test/**", "**/tests/**"];

export default createConfigForNuxt({
  plugins: {
    perfectionist,
  },

  rules: {
    "perfectionist/sort-imports": [
      "error",
      {
        type: "alphabetical",
        order: "asc",
        ignoreCase: true,
        newlinesBetween: "always",
        maxLineLength: undefined,
        groups: [
          "type",
          ["builtin", "external"],
          "internal-type",
          "internal",
          ["parent-type", "sibling-type", "index-type"],
          ["parent", "sibling", "index"],
          "object",
          "unknown",
        ],
      },
    ],
    "perfectionist/sort-named-imports": [
      "error",
      {
        type: "alphabetical",
        order: "asc",
        ignoreCase: true,
      },
    ],
    "perfectionist/sort-objects": [
      "error",
      {
        type: "alphabetical",
        order: "asc",
        ignoreCase: true,
        partitionByComment: false,
      },
    ],
  },
})
  .override("nuxt/vue/rules", {
    rules: {
      "vue/html-self-closing": "off",
      "vue/require-default-prop": "off",
    },
  })
  .append(
    {
      name: "cold/correctness",
      rules: {
        "array-callback-return": "error",
        eqeqeq: ["error", "always", { null: "ignore" }],
        "no-console": ["error", { allow: ["info", "warn", "error"] }],
        "no-eval": "error",
        "no-new-func": "error",
        "no-promise-executor-return": "error",
        "no-self-compare": "error",
        "no-template-curly-in-string": "error",
        "no-unreachable-loop": "error",
      },
    },
    {
      name: "cold/vue",
      files: ["**/*.vue"],
      rules: {
        "vue/block-lang": ["error", { script: { lang: "ts" } }],
        "vue/component-api-style": ["error", ["script-setup"]],
        "vue/no-unused-refs": "error",
      },
    },
    {
      name: "cold/type-aware",
      files: ["**/*.ts", "**/*.vue"],
      languageOptions: {
        parserOptions: {
          extraFileExtensions: [".vue"],
          project: [
            "./.nuxt/tsconfig.app.json",
            "./.nuxt/tsconfig.server.json",
            "./.nuxt/tsconfig.shared.json",
            "./.nuxt/tsconfig.node.json",
          ],
          tsconfigRootDir: import.meta.dirname,
        },
      },
      rules: {
        "@typescript-eslint/await-thenable": "error",
        "@typescript-eslint/no-array-delete": "error",
        "@typescript-eslint/no-floating-promises": "error",
        "@typescript-eslint/no-for-in-array": "error",
        "@typescript-eslint/no-implied-eval": "error",
        "@typescript-eslint/no-misused-promises": "error",
        "@typescript-eslint/no-unnecessary-type-assertion": "error",
        "@typescript-eslint/no-unsafe-enum-comparison": "error",
        "@typescript-eslint/only-throw-error": "error",
        "@typescript-eslint/prefer-promise-reject-errors": "error",
        "@typescript-eslint/require-array-sort-compare": "error",
        "@typescript-eslint/restrict-plus-operands": "error",
        "@typescript-eslint/return-await": [
          "error",
          "error-handling-correctness-only",
        ],
        "@typescript-eslint/switch-exhaustiveness-check": [
          "error",
          { considerDefaultExhaustiveForUnions: true },
        ],
        "@typescript-eslint/unbound-method": "error",
      },
    },
    {
      name: "cold/no-non-null-assertion",
      files: ["**/*.ts", "**/*.vue"],
      ignores: TEST_FILES,
      rules: {
        "@typescript-eslint/no-non-null-assertion": "error",
      },
    },
    {
      name: "cold/no-unsafe-any",
      files: ["**/*.ts"],
      ignores: TEST_FILES,
      rules: {
        "@typescript-eslint/no-unsafe-argument": "error",
        "@typescript-eslint/no-unsafe-assignment": "error",
        "@typescript-eslint/no-unsafe-call": "error",
        "@typescript-eslint/no-unsafe-member-access": "error",
        "@typescript-eslint/no-unsafe-return": "error",
      },
    },
  );
