/** @type {import('tailwindcss').Config} */
export default {
  content: ["./src/**/*.{html,js,svelte,ts}"],
  theme: {
    extend: {
      colors: {
        yoto: {
          blue: "#40bfd9",
          green: "#9eff00",
          yellow: "#ffb800",
          red: "#ff0000",
          orange: "#ff3900",
          lilac: "#f57399",
        },
      },
    },
  },
  plugins: [],
};
