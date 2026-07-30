import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./src/**/*.{js,ts,jsx,tsx,mdx}"],
  theme: {
    extend: {
      colors: {
        accent: {
          50: "#eef4ff",
          100: "#dbe7ff",
          500: "#3b6cf6",
          600: "#2a54d6",
          700: "#213fa3",
        },
      },
    },
  },
  plugins: [],
};

export default config;
