import { dirname, join } from 'node:path'
import js from '@eslint/js'
import globals from 'globals'
import tseslint from 'typescript-eslint'
import pluginVue from 'eslint-plugin-vue'
import vueParser from 'vue-eslint-parser'
import importX from 'eslint-plugin-import-x'

const root = dirname(new URL(import.meta.url).pathname)
const srcDir = join(root, 'src')

/**
 * Aturan batas modul Fase 1 (04_TASK_BUGS_FIX.md checklist terakhir):
 * - src/user  tidak boleh mengimpor src/admin (dan sebaliknya).
 * - src/shared tidak boleh mengimpor src/user maupun src/admin.
 * src/app adalah composition root yang boleh mengimpor keduanya (router).
 */
const boundaryZones = [
  {
    target: join(srcDir, 'user'),
    from: join(srcDir, 'admin'),
    message:
      'Batas modul: src/user tidak boleh mengimpor src/admin (04 Fase 1). ' +
      'Pindahkan kode bersama ke src/shared.',
  },
  {
    target: join(srcDir, 'admin'),
    from: join(srcDir, 'user'),
    message:
      'Batas modul: src/admin tidak boleh mengimpor src/user (04 Fase 1). ' +
      'Pindahkan kode bersama ke src/shared.',
  },
  {
    target: join(srcDir, 'shared'),
    from: join(srcDir, 'user'),
    message:
      'Batas modul: src/shared tidak boleh mengimpor src/user (04 Fase 1). ' +
      'Shared harus netral role.',
  },
  {
    target: join(srcDir, 'shared'),
    from: join(srcDir, 'admin'),
    message:
      'Batas modul: src/shared tidak boleh mengimpor src/admin (04 Fase 1). ' +
      'Shared harus netral role.',
  },
]

export default tseslint.config(
  {
    ignores: [
      'dist/**',
      'node_modules/**',
      'coverage/**',
      'src/style/reference/**',
      '**/*.tsbuildinfo',
    ],
  },

  js.configs.recommended,
  ...tseslint.configs.recommended,
  ...pluginVue.configs['flat/recommended'],

  {
    files: ['**/*.{ts,tsx,vue}'],
    languageOptions: {
      ecmaVersion: 'latest',
      sourceType: 'module',
      globals: {
        ...globals.browser,
      },
    },
    rules: {
      // Selaraskan dengan tsc: parameter/variabel berawalan `_` disengaja tidak dipakai.
      '@typescript-eslint/no-unused-vars': [
        'error',
        {
          argsIgnorePattern: '^_',
          varsIgnorePattern: '^_',
          caughtErrorsIgnorePattern: '^_',
        },
      ],
    },
  },

  // Parser TypeScript di dalam <script setup> Vue.
  {
    files: ['**/*.vue'],
    languageOptions: {
      parser: vueParser,
      parserOptions: {
        parser: tseslint.parser,
        ecmaVersion: 'latest',
        sourceType: 'module',
      },
    },
  },

  // Aturan batas modul + resolver alias @ → src.
  {
    files: ['src/**/*.{ts,vue}'],
    plugins: {
      'import-x': importX,
    },
    settings: {
      'import-x/resolver': {
        typescript: {
          project: join(root, 'tsconfig.app.json'),
          alwaysTryTypes: true,
        },
        node: {
          extensions: ['.js', '.ts', '.vue'],
        },
      },
    },
    rules: {
      'import-x/no-restricted-paths': ['error', { zones: boundaryZones }],
    },
  },

  // File konfigurasi berjalan di Node.
  {
    files: ['vite.config.ts', 'eslint.config.js', '*.config.{js,ts,mjs}'],
    languageOptions: {
      globals: {
        ...globals.node,
      },
    },
  },

  // File tes: izinkan `any` untuk mock/stub; global browser tetap berlaku.
  {
    files: ['**/*.spec.ts', '**/*.test.ts'],
    rules: {
      '@typescript-eslint/no-explicit-any': 'off',
    },
  },

  // Design system (Fase 3): nama satu kata sesuai 03 §8 (Button, Input,
  // Avatar, Skeleton, Sonner, ...) dan props opsional tanpa default pada
  // primitif yang meneruskan atribut native adalah disengaja.
  {
    files: ['src/shared/ui/**/*.vue', 'src/shared/components/**/*.vue'],
    rules: {
      'vue/multi-word-component-names': 'off',
      'vue/require-default-prop': 'off',
    },
  },
)
