import { execFileSync } from "node:child_process";
import { existsSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const frontendDir = dirname(fileURLToPath(import.meta.url));
const repoDir = dirname(frontendDir);
const venvPython = [join(repoDir, ".venv", "bin", "python"), join(repoDir, ".venv", "Scripts", "python.exe")];
const python = process.env.PYTHON ?? venvPython.find((path) => existsSync(path)) ?? "python3";

execFileSync(python, [join(repoDir, "scripts", "dump_openapi.py")], { cwd: repoDir, stdio: "inherit" });
