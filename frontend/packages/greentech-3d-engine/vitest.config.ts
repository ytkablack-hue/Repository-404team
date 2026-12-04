import { defineConfig } from 'vitest/config'
export default defineConfig({ test: { environment: 'node', include: ['packages/greentech-3d-engine/tests/**/*.test.ts'] } })
