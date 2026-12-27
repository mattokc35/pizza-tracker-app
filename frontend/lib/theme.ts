import { PaletteMode, ThemeOptions, createTheme } from "@mui/material/styles";

/**
 * "Modern Slate & Citrus" design tokens: a neutral slate/charcoal base with
 * a single amber accent used sparingly for CTAs, ratings, and highlights.
 * Shared between the light and dark palettes so both modes stay visually
 * consistent (see MUI_THEME.md for the rationale).
 */
const accent = {
  main: "#F5A623",
  dark: "#C9820F",
  contrastText: "#1E2328",
};

const lightPalette: ThemeOptions["palette"] = {
  mode: "light",
  primary: accent,
  secondary: {
    main: "#1E2328",
  },
  background: {
    default: "#F7F8FA",
    paper: "#FFFFFF",
  },
  text: {
    primary: "#1E2328",
    secondary: "#5B6472",
  },
  divider: "#E3E6EA",
  success: { main: "#2F9E64" },
  error: { main: "#E8543E" },
};

const darkPalette: ThemeOptions["palette"] = {
  mode: "dark",
  primary: {
    main: "#F7B13D",
    dark: "#C9820F",
    contrastText: "#1A1E23",
  },
  secondary: {
    main: "#F3F5F7",
  },
  background: {
    default: "#1A1E23",
    paper: "#23282E",
  },
  text: {
    primary: "#F3F5F7",
    secondary: "#9AA3AF",
  },
  divider: "#363C44",
  success: { main: "#4CC183" },
  error: { main: "#FF7A64" },
};

const sharedTypography: ThemeOptions["typography"] = {
  fontFamily: "var(--font-inter), system-ui, -apple-system, sans-serif",
  h1: { fontWeight: 800, letterSpacing: "-0.02em" },
  h2: { fontWeight: 800, letterSpacing: "-0.02em" },
  h3: { fontWeight: 700, letterSpacing: "-0.01em" },
  h4: { fontWeight: 700, letterSpacing: "-0.01em" },
  h5: { fontWeight: 700 },
  h6: { fontWeight: 700 },
  button: { fontWeight: 600, textTransform: "none" },
};

const sharedShape: ThemeOptions["shape"] = { borderRadius: 10 };

export function getTheme(mode: PaletteMode) {
  return createTheme({
    palette: mode === "light" ? lightPalette : darkPalette,
    typography: sharedTypography,
    shape: sharedShape,
    components: {
      MuiButton: {
        styleOverrides: {
          root: { borderRadius: 10 },
        },
      },
      MuiCard: {
        styleOverrides: {
          root: ({ theme }) => ({
            border: `1px solid ${theme.palette.divider}`,
            boxShadow:
              theme.palette.mode === "light"
                ? "0 1px 2px rgba(20,24,28,0.04), 0 4px 16px rgba(20,24,28,0.06)"
                : "0 1px 2px rgba(0,0,0,0.3), 0 8px 24px rgba(0,0,0,0.35)",
          }),
        },
      },
      MuiAppBar: {
        styleOverrides: {
          root: ({ theme }) => ({
            backgroundColor: theme.palette.background.paper,
            color: theme.palette.text.primary,
            borderBottom: `1px solid ${theme.palette.divider}`,
          }),
        },
        defaultProps: { elevation: 0 },
      },
    },
  });
}
