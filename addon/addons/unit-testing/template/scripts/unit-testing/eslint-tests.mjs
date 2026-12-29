// Lint rules of the Vitest test files.
import vitest from "@vitest/eslint-plugin";

// The parser of TypeScript, present in the repos that use it.
const typescript = await import("typescript-eslint").catch(() => null);

const config = {
  plugins: { vitest },
  // A comment in a test cannot turn a rule off.
  linterOptions: {
    noInlineConfig: true,
    reportUnusedDisableDirectives: "off",
  },
  languageOptions: { parserOptions: { ecmaFeatures: { jsx: true } } },
  rules: {
    ...vitest.configs.recommended.rules,
    "vitest/no-focused-tests": "error",
    "vitest/no-disabled-tests": "error",
    "vitest/expect-expect": [
      "error",
      {
        assertFunctionNames: [
          "expect",
          "expect.**",
          "expectTypeOf",
          "assert",
          "assert.**",
        ],
      },
    ],
  },
};

export default [
  { ...config, files: ["**/*.{js,jsx,mjs,cjs}"] },
  {
    ...config,
    files: ["**/*.{ts,tsx,mts,cts}"],
    languageOptions: typescript
      ? { parser: typescript.default.parser }
      : config.languageOptions,
  },
];
