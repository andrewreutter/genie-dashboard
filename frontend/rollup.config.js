import commonjs from "@rollup/plugin-commonjs";
import nodeResolve from "@rollup/plugin-node-resolve";
import terser from "@rollup/plugin-terser";
import typescript from "@rollup/plugin-typescript";

const isProd = process.env.NODE_ENV === "production";

export default {
  input: "frontend/src/genie-dashboard-panel.ts",
  output: {
    file: "custom_components/genie_dashboard/www/genie-dashboard-panel.js",
    format: "es",
    sourcemap: true,
  },
  plugins: [
    nodeResolve({
      browser: true,
    }),
    commonjs(),
    typescript({
      tsconfig: "frontend/tsconfig.json",
    }),
    ...(isProd ? [terser()] : []),
  ],
};
