/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        evren: {
          bg: "#060B18",
          panel: "#0D1526",
          card: "#111C33",
          border: "#1E2D4A",
          blue: "#2563EB",
          cyan: "#22D3EE",
        },
      },
    },
  },
  plugins: [],
};
