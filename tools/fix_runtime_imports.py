from pathlib import Path
import re

RUNTIME_DIR = Path("app/runtime")

# Collect every runtime module name automatically.
MODULES = sorted(
    p.stem for p in RUNTIME_DIR.glob("*.py")
    if p.name != "__init__.py"
)

if not MODULES:
    raise RuntimeError("No runtime modules found.")

module_pattern = "|".join(re.escape(m) for m in MODULES)

for py_file in RUNTIME_DIR.glob("*.py"):
    text = py_file.read_text(encoding="utf-8")
    original = text

    # Fix: from stemi_x import Something
    text = re.sub(
        rf"(?m)^(\s*)from\s+({module_pattern})\s+import\s+",
        r"\1from app.runtime.\2 import ",
        text
    )

    # Fix: import stemi_x
    def replace_import(match: re.Match) -> str:
        indent = match.group(1)
        module = match.group(2)
        alias = match.group(4)
        comment = match.group(5) or ""

        if alias:
            return f"{indent}import app.runtime.{module} as {alias}{comment}"

        return f"{indent}import app.runtime.{module} as {module}{comment}"

    text = re.sub(
        rf"(?m)^(\s*)import\s+({module_pattern})(\s+as\s+([A-Za-z_][A-Za-z0-9_]*))?(\s*#.*)?$",
        replace_import,
        text
    )

    if text != original:
        py_file.write_text(text, encoding="utf-8")
        print(f"Updated imports: {py_file}")
