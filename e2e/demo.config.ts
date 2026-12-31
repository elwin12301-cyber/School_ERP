import base from "./playwright.config";

export default { ...base, testDir: "demo", projects: [base.projects![0]!], reporter: "line" };
