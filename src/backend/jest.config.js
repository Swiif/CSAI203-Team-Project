const path = require('path');

module.exports = {
  rootDir: path.resolve(__dirname, '../..'),
  roots: ['<rootDir>/tests/backend'],
  testMatch: ['**/*.test.ts'],
  transform: { '^.+\\.ts$': require.resolve('@swc/jest') },
  modulePaths: [path.resolve(__dirname, 'node_modules')],
  testEnvironment: 'node',
  testTimeout: 15000
};