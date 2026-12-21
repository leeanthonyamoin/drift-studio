import { defineConfig } from "vite";

// The embeddable chat widget: one ES module with its CSS inlined, served at /widget/drift-chat.js.
export default defineConfig({
  publicDir: false,
  build: {
    outDir: "dist/widget",
    emptyOutDir: true,
    lib: { entry: "src/widget/drift-chat.ts", formats: ["es"], fileName: () => "drift-chat.js" },
  },
});
