module.exports = {
  root: true,
  env: {
    browser: true,
    es2022: true,
    node: true,
  },
  parser: 'vue-eslint-parser',
  parserOptions: {
    parser: '@typescript-eslint/parser',
    ecmaVersion: 2022,
    sourceType: 'module',
    extraFileExtensions: ['.vue'],
    // 类型感知规则需要 project
    project: ['./tsconfig.json', './tsconfig.node.json'],
  },
  plugins: ['@typescript-eslint'],
  extends: [
    'plugin:vue/vue3-recommended',
    'airbnb-base',
    'airbnb-typescript/base',
    'plugin:@typescript-eslint/recommended',
    'prettier',
  ],
  settings: {
    'import/resolver': {
      typescript: {
        alwaysTryTypes: true,
        project: './tsconfig.json',
      },
    },
  },
  rules: {
    // 允许 console（前端联调期需要），但禁止遗留调试语句由 lint 规则提醒
    'no-console': 'off',
    // Airbnb 的 import 扩展名规则与 TS + bundler 解析冲突
    'import/extensions': 'off',
    'import/prefer-default-export': 'off',
    'import/no-extraneous-dependencies': ['error', { devDependencies: true }],
    // 命名规范：Airbnb 要求 camelCase / PascalCase，与项目「接口大驼峰 / 变量小驼峰」一致
    camelcase: ['error', { properties: 'never', ignoreDestructuring: false }],
    '@typescript-eslint/no-explicit-any': 'error',
    '@typescript-eslint/explicit-module-boundary-types': 'off',
    '@typescript-eslint/no-unused-vars': ['error', { argsIgnorePattern: '^_', varsIgnorePattern: '^_' }],
    '@typescript-eslint/consistent-type-definitions': ['error', 'interface'],
    'no-plusplus': 'off',
    // `void promise` 是「有意忽略返回的 Promise」的显式标记，与 Airbnb 默认相反
    'no-void': 'off',
    'max-len': ['error', { code: 120, ignoreUrls: true, ignoreTemplateLiterals: true }],
    'vue/multi-word-component-names': ['error', { ignores: ['App', 'index'] }],
    'vue/max-len': 'off',
    'vue/no-v-html': 'error',
    'vue/require-default-prop': 'off',
  },
  overrides: [
    {
      files: ['*.vue'],
      rules: {
        'max-len': 'off',
      },
    },
    {
      files: ['**/__tests__/**/*.spec.ts', '*.config.ts', 'vite.config.ts', 'vitest.config.ts'],
      rules: {
        '@typescript-eslint/no-explicit-any': 'off',
        'import/no-extraneous-dependencies': 'off',
        'max-len': 'off',
      },
    },
  ],
}
