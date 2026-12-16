"""Apply small, checked Odin K8 compatibility edits before kernel build."""
from pathlib import Path


def replace_once(path: Path, old: str, new: str) -> None:
    text = path.read_text(encoding="utf-8")
    if new in text:
        return
    count = text.count(old)
    if count != 1:
        raise SystemExit(f"expected one patch anchor in {path}, got {count}: {old!r}")
    path.write_text(text.replace(old, new, 1), encoding="utf-8", newline="")


def main(root: Path) -> None:
    qcom_kconfig = root / "drivers/soc/qcom/Kconfig"
    replace_once(
        qcom_kconfig,
        'config MACH_XIAOMI_VENUS\n\tbool "Xiaomi Mi 11 (venus) platform"\n\tdepends on MACH_XIAOMI && ARCH_LAHAINA\n\thelp\n\t  Enable device-specific integration for the Xiaomi Mi 11 (venus).\n',
        'config MACH_XIAOMI_VENUS\n\tbool "Xiaomi Mi 11 (venus) platform"\n\tdepends on MACH_XIAOMI && ARCH_LAHAINA\n\thelp\n\t  Enable device-specific integration for the Xiaomi Mi 11 (venus).\n\nconfig MACH_XIAOMI_ODIN\n\tbool "Xiaomi MIX 4 (odin) platform"\n\tdepends on MACH_XIAOMI && ARCH_LAHAINA\n\thelp\n\t  Enable device-specific integration for Xiaomi MIX 4 (odin).\n',
    )

    soc_h = root / "include/sound/soc.h"
    replace_once(
        soc_h,
        "#ifdef CONFIG_MACH_XIAOMI_VENUS\nstruct soc_multi_mixer_control {",
        "#if defined(CONFIG_MACH_XIAOMI_VENUS) || defined(CONFIG_MACH_XIAOMI_ODIN)\nstruct soc_multi_mixer_control {", 
    )

    core_h = root / "drivers/usb/dwc3/core.h"
    replace_once(
        core_h,
        "#define DWC3_DEVICE_EVENT_SOF\t\t\t7\n",
        "#define DWC3_DEVICE_EVENT_SOF\t\t\t7\n#define DWC3_DEVICE_EVENT_EOPF\t\t\t8\n",
    )

    core_c = root / "drivers/usb/dwc3/core.c"
    replace_once(
        core_c,
        "\ttrace_dwc3_set_prtcap(mode);\n",
        "\t/* This vendor tree lacks the upstream dwc3_set_prtcap trace hook. */\n",
    )

    debug_h = root / "drivers/usb/dwc3/debug.h"
    replace_once(
        debug_h,
        "#ifdef CONFIG_DEBUG_FS\nextern void dwc3_debugfs_create_endpoint_dir(struct dwc3_ep *dep);\n",
        "#ifdef CONFIG_DEBUG_FS\nextern void dwc3_debugfs_create_endpoint_dir(struct dwc3_ep *dep);\nextern void dwc3_debugfs_remove_endpoint_dir(struct dwc3_ep *dep);\n",
    )
    replace_once(
        debug_h,
        "#else\nstatic inline void dwc3_debugfs_create_endpoint_dir(struct dwc3_ep *dep)\n{  }\n",
        "#else\nstatic inline void dwc3_debugfs_create_endpoint_dir(struct dwc3_ep *dep)\n{  }\nstatic inline void dwc3_debugfs_remove_endpoint_dir(struct dwc3_ep *dep)\n{  }\n",
    )

    qcom_c = root / "drivers/usb/dwc3/dwc3-qcom.c"
    replace_once(
        qcom_c,
        '\t{ .compatible = "qcom,snps-dwc3" },\n',
        '\t{ .compatible = "qcom,snps-dwc3" },\n\t{ .compatible = "qcom,dwc-usb3-msm" },\n',
    )
    print("PASS: Odin board Kconfig, audio guard, and DWC3 compatibility patches applied")


if __name__ == "__main__":
    import sys
    main(Path(sys.argv[1] if len(sys.argv) > 1 else "."))
