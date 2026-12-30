import "@fontsource-variable/anek-latin/wdth.css";
import "./styles.css";

import { createRoot } from "react-dom/client";

import { App } from "./app/App";
import { startTranslations } from "./i18n";

await startTranslations();
const root = document.getElementById("root");
if (root) createRoot(root).render(<App />);
