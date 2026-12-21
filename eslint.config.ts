/**
 * This repository's lint: ESLint's recommended rules and typescript-eslint's, with the Clean Code limits that
 * a11ign/screenreader-worker holds (function length and complexity). No rule is turned off for a file that fails it.
 */
import js from "@eslint/js";
import type { Linter } from "eslint";
import globals from "globals";
import tseslint from "typescript-eslint";

const config: Linter.Config[] = [
  { ignores: ["node_modules/**", "dist/**", "**/*.json", "addon/**"] },
  js.configs.recommended,
  ...tseslint.configs.recommended,
  {
    files: ["**/*.ts", "**/*.mjs"],
    languageOptions: { ecmaVersion: 2023, sourceType: "module", globals: { ...globals.node } },
    rules: {
      "max-lines-per-function": ["error", { max: 70, skipBlankLines: true, skipComments: true }],
      complexity: ["error", 15],
    },
  },
];

export default config;
