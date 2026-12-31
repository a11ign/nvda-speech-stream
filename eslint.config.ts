/** This repository's lint: `recommended-type-checked`, `ai`, `jsdoc` and `package-json` of @hey-proxie/clean-code-lint. No comment can turn a rule off. */
import cleanCode from "@hey-proxie/clean-code-lint";
import type { Linter } from "eslint";
import tseslint from "typescript-eslint";

const config: Linter.Config[] = [
  { ignores: ["node_modules/**", "dist/**", "addon/**"] },
  { linterOptions: { noInlineConfig: true } },
  ...cleanCode.configs["recommended-type-checked"],
  ...cleanCode.configs.ai,
  ...cleanCode.configs.jsdoc,
  ...cleanCode.configs["package-json"],
  { files: ["**/*.ts"], languageOptions: { parser: tseslint.parser } },
];

export default config;
