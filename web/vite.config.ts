import react from "@vitejs/plugin-react";
import type { Plugin, Rollup } from "vite";
import { defineConfig } from "vitest/config";

// scripts/dev.py sets this when a second copy of the app runs on other ports.
const apiPort = process.env.TROVE_API_PORT ?? "8000";

/** Pages load their code when first opened (app/App.tsx), so the shelf's code was only asked for once the app's own
 *  had downloaded and run: a second wait, about a second on a slow phone. Most visits begin on the shelf, so on a
 *  shelf address (/ or /books/<id>) the page asks for the shelf's code, and its styles, alongside the app's. Other
 *  addresses download nothing extra. */
function preloadShelf(): Plugin {
  return {
    name: "trove-preload-shelf",
    apply: "build",
    transformIndexHtml: {
      order: "post",
      handler(html, context) {
        const chunks = Object.values(context.bundle ?? {}).filter(
          (output): output is Rollup.OutputChunk => output.type === "chunk",
        );
        const entry = chunks.find((chunk) => chunk.isEntry);
        const shelf = chunks.find((chunk) =>
          chunk.facadeModuleId?.endsWith("/features/discovery/ShelfPage.tsx"),
        );
        if (!entry || !shelf) return html;
        const loaded = new Set([entry.fileName, ...entry.imports]);
        const byName = new Map(chunks.map((chunk) => [chunk.fileName, chunk]));
        const scripts: string[] = [];
        const styles = new Set<string>();
        const visit = (name: string) => {
          const chunk = byName.get(name);
          if (!chunk || loaded.has(name) || scripts.includes(name)) return;
          scripts.push(name);
          for (const css of chunk.viteMetadata?.importedCss ?? []) styles.add(css);
          chunk.imports.forEach(visit);
        };
        visit(shelf.fileName);
        const add = (links: string[][]) =>
          `if (/^\\/(?:books\\/[^/]+\\/?)?$/.test(location.pathname)) for (const [rel, href] of ${JSON.stringify(links)}) { const link = document.createElement("link"); link.rel = rel; link.href = href; link.crossOrigin = ""; document.head.appendChild(link); }`;
        // The code at the top, so it isn't held back by the stylesheets above a later script; the styles after the
        // app's own, where the app would add them (the app skips a stylesheet that is already there).
        const tags = [
          {
            tag: "script",
            children: add(scripts.map((name) => ["modulepreload", `/${name}`])),
            injectTo: "head-prepend",
          },
          {
            tag: "script",
            children: add([...styles].map((name) => ["stylesheet", `/${name}`])),
            injectTo: "head",
          },
        ] as const;
        return { html, tags: [...tags] };
      },
    },
  };
}

/** The fonts (ui/fonts) are found only once the app has rendered text in them, after its code has downloaded and
 *  run, and the first screen waits for them (ui/Loading.tsx). Barlow Condensed 800, the titles every first screen
 *  opens with, is asked for from the page's head. Only that one, and after the stylesheet: on a slow phone more
 *  preloads, or earlier ones, took bandwidth from the app's own code and made the first paint later (2026-12-08). */
const FIRST_FONTS = ["barlowcondensed-800-latin.woff2"];

function preloadFonts(): Plugin {
  return {
    name: "trove-preload-fonts",
    apply: "build",
    transformIndexHtml: {
      order: "post",
      handler(html, context) {
        const assets = Object.values(context.bundle ?? {}).filter(
          (output): output is Rollup.OutputAsset => output.type === "asset",
        );
        const tags = FIRST_FONTS.map((font) => {
          const asset = assets.find((output) => output.names.includes(font));
          if (!asset) throw new Error(`The font ${font} to preload isn't in the build.`);
          return {
            tag: "link",
            attrs: {
              rel: "preload",
              as: "font",
              type: "font/woff2",
              href: `/${asset.fileName}`,
              crossorigin: "",
            },
            injectTo: "head" as const,
          };
        });
        return { html, tags };
      },
    },
  };
}

export default defineConfig({
  plugins: [react(), preloadShelf(), preloadFonts()],
  server: {
    host: "127.0.0.1",
    port: 5173,
    // The app calls /api/...; in development Vite forwards those requests to FastAPI.
    proxy: {
      "/api": {
        target: `http://127.0.0.1:${apiPort}`,
        changeOrigin: true,
        rewrite: (path) => path.replace(/^\/api/, ""),
      },
    },
  },
  test: { environment: "jsdom", globals: true, setupFiles: "./src/test/setup.ts" },
});
