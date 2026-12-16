// Default ESLint settings, used when the project has no ESLint config.
import js from "@eslint/js";
import stylistic from "@stylistic/eslint-plugin";
import globals from "globals";
import tseslint from "typescript-eslint";

// Set by lint.py: the project formats with Prettier, or runs on Apps Script.
const { LINT_NO_STYLE, LINT_APPS_SCRIPT } = process.env;

const style = [
  stylistic.configs.customize({
    indent: 2,
    quotes: "double",
    semi: true,
    jsx: true,
    braceStyle: "1tbs",
    commaDangle: "always-multiline",
    arrowParens: true,
  }),
  {
    rules: {
      "@stylistic/max-len": [
        "error",
        {
          code: 80,
          ignoreUrls: true,
          ignoreStrings: true,
          ignoreTemplateLiterals: true,
          ignoreRegExpLiterals: true,
        },
      ],
    },
  },
];

// Apps Script shares one global scope across files and adds its own services.
const appsScript = {
  languageOptions: { sourceType: "script" },
  rules: {
    "no-undef": "off",
    "@typescript-eslint/no-unused-vars": ["error", { vars: "local" }],
  },
};

export default [
  js.configs.recommended,
  ...tseslint.configs.recommended,
  // Reported by the typescript-eslint rule, on JS files too.
  { rules: { "no-unused-vars": "off" } },
  {
    languageOptions: {
      globals: {
        ...globals.browser,
        ...globals.node,
        ...globals.serviceworker,
      },
      parserOptions: { ecmaFeatures: { jsx: true } },
    },
  },
  ...(LINT_NO_STYLE ? [] : style),
  ...(LINT_APPS_SCRIPT ? [appsScript] : []),
].map((config) => ({
  files: ["**/*.{js,jsx,mjs,cjs,ts,tsx,mts,cts}"],
  ...config,
}));
