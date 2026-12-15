"""Static guard audit for the Odin K8 read-only FTS build option."""
from pathlib import Path
import re
import sys

if len(sys.argv) != 2:
    raise SystemExit("usage: verify_odin_k8_readonly_paths.py <kernel-source-root>")
root = Path(sys.argv[1]) / "drivers/input/touchscreen/fts_spi"
files = {
    "fts.c": root / "fts.c",
    "fts_proc.c": root / "fts_proc.c",
    "ftsFlash.c": root / "fts_lib/ftsFlash.c",
}
texts = {name: path.read_text(encoding="utf-8", errors="strict") for name, path in files.items()}
option = "CONFIG_TOUCHSCREEN_ST_FTS_V521_SPI_K8_READONLY"

checks = {
    "automatic probe/deferred FW update": ("fts.c", r"IS_ENABLED\(" + option + r"\)\)\s*\n\s*return fts_fw_verify_existing"),
    "sysfs firmware update entry": ("fts.c", r"fts_fwupdate_store[\s\S]{0,500}IS_ENABLED\(" + option + r"\)[\s\S]{0,180}return -EOPNOTSUPP"),
    "THP/raw mode replacement": ("fts.c", r"IS_ENABLED\(" + option + r"\)\)\s*&&\s*\(\(en"),
    "proc flash procedure": ("fts_proc.c", r"case CMD_FLASHPROCEDURE:[\s\S]{0,220}IS_ENABLED\(" + option + r"\)"),
    "proc flash unlock": ("fts_proc.c", r"case CMD_FLASHUNLOCK:[\s\S]{0,180}IS_ENABLED\(" + option + r"\)"),
    "proc erase unlock": ("fts_proc.c", r"case CMD_FLASHERASEUNLOCK:[\s\S]{0,180}IS_ENABLED\(" + option + r"\)"),
    "proc page erase": ("fts_proc.c", r"case CMD_FLASHERASEPAGE:[\s\S]{0,180}IS_ENABLED\(" + option + r"\)"),
    "flash procedure hard guard": ("ftsFlash.c", r"int flashProcedure\([\s\S]{0,250}IS_ENABLED\(" + option + r"\)[\s\S]{0,160}return ERROR_FLASH_PROCEDURE"),
    "flash burn hard guard": ("ftsFlash.c", r"int flash_burn\([\s\S]{0,180}IS_ENABLED\(" + option + r"\)[\s\S]{0,150}return ERROR_FLASH_BURN_FAILED"),
    "flash erase unlock hard guard": ("ftsFlash.c", r"int flash_erase_unlock\([\s\S]{0,260}IS_ENABLED\(" + option + r"\)[\s\S]{0,100}return ERROR_FLASH_BURN_FAILED"),
    "full erase hard guard": ("ftsFlash.c", r"int flash_full_erase\([\s\S]{0,180}IS_ENABLED\(" + option + r"\)[\s\S]{0,100}return ERROR_FLASH_BURN_FAILED"),
    "page erase hard guard": ("ftsFlash.c", r"int flash_erase_page_by_page\([\s\S]{0,220}IS_ENABLED\(" + option + r"\)[\s\S]{0,100}return ERROR_FLASH_BURN_FAILED"),
}
failed = []
for label, (name, pattern) in checks.items():
    ok = re.search(pattern, texts[name]) is not None
    print(("PASS" if ok else "FAIL") + ": " + label)
    if not ok:
        failed.append(label)
if failed:
    raise SystemExit("missing guards: " + ", ".join(failed))
print("PASS: all audited FTS flash/programming paths are blocked in K8 read-only mode")
