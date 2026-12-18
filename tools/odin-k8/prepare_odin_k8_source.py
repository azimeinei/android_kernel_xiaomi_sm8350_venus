"""Apply small, checked Odin K8 compatibility edits before kernel build."""
from pathlib import Path
import re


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

    # Avoid linking the legacy Qualcomm techpack into this isolated K8
    # validation image. Its display/audio/video snapshots use stale APIs; the
    # FTS driver gets a minimal no-event notifier shim below.
    arm64_mk = root / "arch/arm64/Makefile"
    arm64_text = arm64_mk.read_text(encoding="utf-8")
    generic_techpack = "# The Lahaina BSP requires the Qualcomm techpack (display/audio/camera/etc).\nifeq ($(CONFIG_ARCH_LAHAINA),y)\ndrivers-y += techpack/\nendif\n"
    odin_techpack = "# Odin K8 temporary validation omits the incompatible legacy techpack.\nifeq ($(CONFIG_ARCH_LAHAINA),y)\nifneq ($(CONFIG_MACH_XIAOMI_ODIN),y)\ndrivers-y += techpack/\nendif\nendif\n"
    prior_techpack = "# Odin K8 6.18 validation omits incompatible legacy vendor techpacks.\nifeq ($(CONFIG_ARCH_LAHAINA),y)\nifneq ($(CONFIG_MACH_XIAOMI_ODIN),y)\ndrivers-y += techpack/\nendif\nendif\n"
    prior_techpack_2 = "# Odin K8 read-only validation omits incompatible legacy techpack.\nifeq ($(CONFIG_ARCH_LAHAINA),y)\nifneq ($(CONFIG_MACH_XIAOMI_ODIN),y)\ndrivers-y += techpack/\nendif\nendif\n"
    prior_techpack_3 = "# Odin K8 temporary validation omits the incompatible legacy techpack.\nifeq ($(CONFIG_ARCH_LAHAINA),y)\nifneq ($(CONFIG_MACH_XIAOMI_ODIN),y)\ndrivers-y += techpack/\nendif\nendif\n"
    if generic_techpack in arm64_text:
        arm64_mk.write_text(arm64_text.replace(generic_techpack, odin_techpack, 1), encoding="utf-8", newline="")
    elif prior_techpack in arm64_text:
        arm64_mk.write_text(arm64_text.replace(prior_techpack, odin_techpack, 1), encoding="utf-8", newline="")
    elif prior_techpack_2 in arm64_text:
        arm64_mk.write_text(arm64_text.replace(prior_techpack_2, odin_techpack, 1), encoding="utf-8", newline="")
    elif prior_techpack_3 in arm64_text:
        arm64_mk.write_text(arm64_text.replace(prior_techpack_3, odin_techpack, 1), encoding="utf-8", newline="")
    elif odin_techpack not in arm64_text:
        raise SystemExit(f"expected Lahaina techpack selector in {arm64_mk}")

    # KernelSU's source is incomplete in this checkout (missing generated UAPI
    # headers). It is not needed for boot/touch/USB validation.
    # Provide notifier symbols globally because multiple built-in touch drivers
    # reference the display notifier ABI. This no-event shim keeps registration
    # functional without fabricating screen transitions.
    stub_dst = root / "drivers/odin_k8_display_stub.c"
    stub_src = Path(__file__).with_name("odin-display-stub.c")
    stub_text = stub_src.read_text(encoding="utf-8")
    if stub_dst.exists():
        if stub_dst.read_text(encoding="utf-8") != stub_text:
            raise SystemExit(f"unexpected existing display shim content: {stub_dst}")
    else:
        stub_dst.write_text(stub_text, encoding="utf-8", newline="")
    drivers_mk_global = root / "drivers/Makefile"
    driver_text = drivers_mk_global.read_text(encoding="utf-8")
    if "obj-$(CONFIG_MACH_XIAOMI_ODIN) += odin_k8_display_stub.o" not in driver_text:
        driver_text, n = re.subn(r"(?m)^obj-y\s+\+= platform/\s*$", lambda m: m.group(0) + "\nobj-$(CONFIG_MACH_XIAOMI_ODIN) += odin_k8_display_stub.o", driver_text, count=1)
        if n != 1:
            raise SystemExit(f"could not insert Odin display shim in {drivers_mk_global}")
        drivers_mk_global.write_text(driver_text, encoding="utf-8", newline="")

    drivers_mk = root / "drivers/Makefile"
    replace_once(
        drivers_mk,
        "obj-$(CONFIG_KSU) += kernelsu/\n",
        "ifneq ($(CONFIG_MACH_XIAOMI_ODIN),y)\nobj-$(CONFIG_KSU) += kernelsu/\nendif\n",
    )

    soc_h = root / "include/sound/soc.h"
    soc_text = soc_h.read_text(encoding="utf-8")
    guard = "#ifdef CONFIG_MACH_XIAOMI_VENUS"
    odin_guard = "#if defined(CONFIG_MACH_XIAOMI_VENUS) || defined(CONFIG_MACH_XIAOMI_ODIN)"
    if guard in soc_text:
        n = soc_text.count(guard)
        if n != 3:
            raise SystemExit(f"expected three Venus guards in {soc_h}, got {n}")
        soc_h.write_text(soc_text.replace(guard, odin_guard), encoding="utf-8", newline="")
    elif soc_text.count(odin_guard) != 3:
        raise SystemExit(f"expected three Odin-aware audio guards in {soc_h}")

    # The audio Makefile unconditionally imports Android prebuilt Lahaina
    # autoconfig for any Lahaina ARCH, overriding the selected final .config
    # (including optional IIO/WCD937 components) and force-including macros.
    # For this in-tree build, let Kconfig be the sole source of configuration.
    audio_mk = root / "techpack/audio/Makefile"
    replace_once(
        audio_mk,
        "ifeq ($(CONFIG_ARCH_LAHAINA), y)\ninclude $(srctree)/techpack/audio/config/lahainaauto.conf\nendif\n",
        "# Odin K8 in-tree build uses the generated .config, not vendor auto.conf.\n",
    )
    replace_once(
        audio_mk,
        "ifeq ($(CONFIG_ARCH_LAHAINA), y)\nLINUXINCLUDE    += \\\n                -include $(srctree)/techpack/audio/config/lahainaautoconf.h\nendif\n",
        "# Do not force-include vendor Lahaina autoconf in the K8 in-tree build.\n",
    )

    # Share Venus's private SCM entrypoint aliases with Odin, so the extension
    # implementation does not collide with generic qcom_scm.c symbol names.
    scm_h = root / "include/linux/qcom_scm.h"
    replace_once(
        scm_h,
        "#ifdef CONFIG_MACH_XIAOMI_VENUS\n#define qcom_scm_assign_mem venus_scm_assign_mem\n",
        "#if defined(CONFIG_MACH_XIAOMI_VENUS) || defined(CONFIG_MACH_XIAOMI_ODIN)\n#define qcom_scm_assign_mem venus_scm_assign_mem\n",
    )

    qcom_scm_c = root / "drivers/firmware/qcom/qcom_scm.c"
    replace_once(
        qcom_scm_c,
        "#ifdef CONFIG_MACH_XIAOMI_VENUS\n#include \"qcom_scm_venus.h\"\n",
        "#if defined(CONFIG_MACH_XIAOMI_VENUS) || defined(CONFIG_MACH_XIAOMI_ODIN)\n#include \"qcom_scm_venus.h\"\n",
    )

    # Odin and Venus share the Lahaina RPMh ABI. The generic mainline RPMh
    # implementation in this vendor tree collides with the old public RPMh
    # prototypes, while the vendor lahaina-rpmh backend matches the device ABI.
    rpmh_mk = root / "drivers/soc/qcom/Makefile"
    replace_once(
        rpmh_mk,
        "ifeq ($(CONFIG_MACH_XIAOMI_VENUS),y)\nobj-$(CONFIG_QCOM_RPMH) += lahaina-rpmh/\n",
        "ifneq ($(filter y,$(CONFIG_MACH_XIAOMI_VENUS) $(CONFIG_MACH_XIAOMI_ODIN)),)\nobj-$(CONFIG_QCOM_RPMH) += lahaina-rpmh/\n",
    )

    # The Venus-specific SCM extensions are also used on Odin; select this
    # object once for either board so common SCM symbols are not duplicated.
    scm_mk = root / "drivers/firmware/qcom/Makefile"
    scm_text = scm_mk.read_text(encoding="utf-8")
    legacy_scm_pair = "qcom-scm-$(CONFIG_MACH_XIAOMI_VENUS) += qcom_scm_venus.o\nqcom-scm-$(CONFIG_MACH_XIAOMI_ODIN) += qcom_scm_venus.o\n"
    old_scm = "qcom-scm-$(CONFIG_MACH_XIAOMI_VENUS) += qcom_scm_venus.o\n"
    new_scm = "qcom-scm-$(if $(filter y,$(CONFIG_MACH_XIAOMI_VENUS) $(CONFIG_MACH_XIAOMI_ODIN)),y) += qcom_scm_venus.o\n"
    if legacy_scm_pair in scm_text:
        scm_text = scm_text.replace(legacy_scm_pair, new_scm, 1)
    elif old_scm in scm_text:
        scm_text = scm_text.replace(old_scm, new_scm, 1)
    elif new_scm not in scm_text:
        raise SystemExit(f"unexpected SCM board extension in {scm_mk}")
    scm_text = scm_text.replace("qcom-scm-$(CONFIG_MACH_XIAOMI_ODIN) += qcom_scm_venus.o\n", "")
    scm_mk.write_text(scm_text, encoding="utf-8", newline="")

    # The Lahaina debug_ipc object belongs to another vendor DWC3 layout;
    # this candidate deliberately builds the modern upstream core instead.
    dwc3_mk = root / "drivers/usb/dwc3/Makefile"
    replace_once(dwc3_mk, "dwc3-y += debug_ipc.o\n", "# dwc3-y += debug_ipc.o  # incompatible with the upstream core layout\n")

    # Android scheduler hooks are defined by kernel/sched/vendor_hooks.c. The
    # WALT source should reference those declarations without redefining hooks.
    hooks_header = root / "include/trace/hooks/vendor_hooks.h"
    hooks_text = hooks_header.read_text(encoding="utf-8")
    generic_hook_guard = "#if defined(CONFIG_TRACEPOINTS)\n"
    specific_hook_guard = "#if defined(CONFIG_TRACEPOINTS) && defined(CONFIG_ANDROID_VENDOR_HOOKS)\n"
    if specific_hook_guard in hooks_text:
        pass
    elif hooks_text.count(generic_hook_guard) >= 1:
        hooks_header.write_text(hooks_text.replace(generic_hook_guard, specific_hook_guard, 1), encoding="utf-8", newline="")
    else:
        raise SystemExit(f"expected vendor hook config guard in {hooks_header}")

    hooks_c = root / "drivers/android/vendor_hooks.c"
    replace_once(
        hooks_c,
        "#include <trace/hooks/rwsem.h>\n#include <trace/hooks/sched.h>\n",
        "#include <trace/hooks/rwsem.h>\n",
    )

    qcom_scm_c = root / "drivers/firmware/qcom/qcom_scm.c"
    replace_once(
        qcom_scm_c,
        "\telse if (mode == VENUS_SCM_NORETRY && __get_convention() != SMC_CONVENTION_LEGACY)\n\t\tret = scm_smc_call_noretry(dev, &desc, __get_convention(), &res);\n",
        "\telse if (mode == VENUS_SCM_NORETRY && __get_convention() != SMC_CONVENTION_LEGACY)\n\t\tret = qcom_scm_call(dev, &desc, &res);\n",
    )

    # Reintroduce the two regulator fields consumed by downstream Lahaina
    # clock descriptors; upstream 6.18's qcom_cc_desc dropped them, but the
    # stock Lahaina providers in this source still initialize them.
    cc_common_h = root / "drivers/clk/qcom/common.h"
    cc_text = cc_common_h.read_text(encoding="utf-8")
    cc_anchor = "struct qcom_reset_map;\nstruct regmap;\n"
    cc_added = "struct qcom_reset_map;\nstruct clk_vdd_class;\nstruct regmap;\n"
    if cc_added not in cc_text:
        replace_once(cc_common_h, cc_anchor, cc_added)
    desc_anchor = "\tstruct qcom_cc_driver_data *driver_data;\n};\n"
    desc_added = "\tstruct qcom_cc_driver_data *driver_data;\n\tstruct clk_vdd_class **clk_regulators;\n\tsize_t num_clk_regulators;\n};\n"
    if desc_added not in cc_common_h.read_text(encoding="utf-8"):
        replace_once(cc_common_h, desc_anchor, desc_added)

    clk_opp_c = root / "drivers/clk/qcom/clk-opp.c"
    clk_opp_text = clk_opp_c.read_text(encoding="utf-8")
    clk_opp_old = "#include <linux/of_platform.h>\n"
    clk_opp_new = "#include <linux/of_platform.h>\n#include <linux/platform_device.h>\n"
    if clk_opp_new not in clk_opp_text:
        replace_once(clk_opp_c, clk_opp_old, clk_opp_new)

    # The vendor Lahaina clock controller sources predate the mainline qcom_cc
    # APIs in 6.18 and are not buildable as-is. Keep all clock providers except
    # the built-in GCC that is needed for early UART/UFS/SPI clocks out of the
    # validation image until their interfaces are ported.
    clk_mk = root / "drivers/clk/qcom/Makefile"
    clk_text = clk_mk.read_text(encoding="utf-8")
    lines = clk_text.splitlines(keepends=True)
    out = []
    for line in lines:
        if any(sym in line for sym in (
            "CONFIG_MSM_DISPCC_LAHAINA", "CONFIG_MSM_CAMCC_LAHAINA",
            "CONFIG_MSM_GPUCC_LAHAINA", "CONFIG_MSM_VIDEOCC_LAHAINA",
        )):
            if "CONFIG_MSM_GCC_LAHAINA" not in line:
                out.append("# Odin K8 6.18 validation: incompatible legacy clock provider omitted.\n")
                continue
        if "obj-$(CONFIG_COMMON_CLK_QCOM) += clk-dummy.o" in line:
            out.append("# Odin K8 uses the upstream clock reset core; omit legacy clk-dummy.\n")
            continue
        out.append(line)
    new_clk_text = "".join(out)
    if new_clk_text != clk_text:
        clk_mk.write_text(new_clk_text, encoding="utf-8", newline="")

    # Keep qcom-lahaina/ (the vendor-only clock code) out of the 6.18 build;
    # the board uses the upstream qcom/ clock framework after the GCC alias.
    root_clk_mk = root / "drivers/clk/Makefile"
    root_clk_text = root_clk_mk.read_text(encoding="utf-8")
    root_clk_lines = root_clk_text.splitlines(keepends=True)
    root_clk_out = []
    removed_root_clk = False
    for line in root_clk_lines:
        if "CONFIG_COMMON_CLK_QCOM" in line and "qcom-lahaina/" in line:
            root_clk_out.append("# Odin K8 uses upstream qcom clocks, not vendor qcom-lahaina/.\n")
            removed_root_clk = True
        else:
            root_clk_out.append(line)
    if removed_root_clk:
        root_clk_mk.write_text("".join(root_clk_out), encoding="utf-8", newline="")
    elif "Odin K8 uses upstream qcom clocks, not vendor qcom-lahaina/." not in root_clk_text:
        raise SystemExit(f"expected vendor qcom-lahaina Makefile rule in {root_clk_mk}")

    # Reuse the upstream SM8350 GCC (newer qcom_cc API) for the Lahaina DT
    # compatible. The vendor Lahaina clock providers in qcom-lahaina/ are
    # 5.4-only and fail to compile against this 6.18 common clock tree.
    gcc_sm8350_c = root / "drivers/clk/qcom/gcc-sm8350.c"
    gcc_text = gcc_sm8350_c.read_text(encoding="utf-8")
    gcc_old = '\t{ .compatible = "qcom,gcc-sm8350" },\n'
    gcc_new = '\t{ .compatible = "qcom,gcc-sm8350" },\n\t{ .compatible = "qcom,lahaina-gcc" },\n'
    if gcc_new not in gcc_text:
        replace_once(gcc_sm8350_c, gcc_old, gcc_new)

    # The mainline display/GPU/video clock providers share SM8350 blocks with
    # the vendor Lahaina compatible strings used by Odin's DTB.
    for rel, old, new in (
        (
            "drivers/clk/qcom/dispcc-sm8250.c",
            '\t{ .compatible = "qcom,sm8350-dispcc" },\n',
            '\t{ .compatible = "qcom,sm8350-dispcc" },\n\t{ .compatible = "qcom,lahaina-dispcc" },\n',
        ),
        (
            "drivers/clk/qcom/gpucc-sm8350.c",
            '\t{ .compatible = "qcom,sm8350-gpucc" },\n',
            '\t{ .compatible = "qcom,sm8350-gpucc" },\n\t{ .compatible = "qcom,lahaina-gpucc" },\n',
        ),
        (
            "drivers/clk/qcom/videocc-sm8350.c",
            '\t{ .compatible = "qcom,sm8350-videocc" },\n',
            '\t{ .compatible = "qcom,sm8350-videocc" },\n\t{ .compatible = "qcom,lahaina-videocc" },\n',
        ),
    ):
        provider = root / rel
        provider_text = provider.read_text(encoding="utf-8")
        if new not in provider_text:
            replace_once(provider, old, new)

    # system_pm.c now updates the PDC wakeup compare value unconditionally;
    # its matching arch-timer MMIO accessor was guarded for Venus only. Odin
    # has the same architectural timer layout and needs that implementation.
    arch_timer_mmio = root / "drivers/clocksource/arm_arch_timer_mmio.c"
    timer_text = arch_timer_mmio.read_text(encoding="utf-8")
    timer_old = "#ifdef CONFIG_MACH_XIAOMI_VENUS"
    timer_new = "#if defined(CONFIG_MACH_XIAOMI_VENUS) || defined(CONFIG_MACH_XIAOMI_ODIN)"
    if timer_new not in timer_text:
        count = timer_text.count(timer_old)
        if count != 2:
            raise SystemExit(f"expected two Venus timer guards in {arch_timer_mmio}, got {count}")
        arch_timer_mmio.write_text(timer_text.replace(timer_old, timer_new), encoding="utf-8", newline="")

    # The Xiaomi thermal message helper assumes vendor-only symbols omitted
    # with the legacy display stack; keep it out of the Odin validation build.
    thermal_mk = root / "drivers/thermal/Makefile"
    thermal_text = thermal_mk.read_text(encoding="utf-8")
    thermal_old = "obj-$(CONFIG_QTI_THERMAL) += mi_thermal_message.o\n"
    thermal_new = "ifneq ($(CONFIG_MACH_XIAOMI_ODIN),y)\nobj-$(CONFIG_QTI_THERMAL) += mi_thermal_message.o\nendif\n"
    if thermal_old in thermal_text:
        thermal_mk.write_text(thermal_text.replace(thermal_old, thermal_new, 1), encoding="utf-8", newline="")
    elif thermal_new not in thermal_text:
        raise SystemExit(f"expected QTI thermal object rule in {thermal_mk}")

    # Link the Qualcomm GENI early-console registration table. This source is
    # present in the checkout but omitted from its Makefile, so earlycon= on
    # the Odin bootargs otherwise produces no UART output before panic/reboot.
    serial_mk = root / "drivers/tty/serial/Makefile"
    serial_text = serial_mk.read_text(encoding="utf-8")
    serial_old = "obj-$(CONFIG_SERIAL_MSM_GENI) += msm_geni_serial.o\n"
    serial_new = "obj-$(CONFIG_SERIAL_MSM_GENI) += msm_geni_serial.o msm_geni_serial_console.o\n"
    if serial_old in serial_text:
        serial_mk.write_text(serial_text.replace(serial_old, serial_new, 1), encoding="utf-8", newline="")
    elif serial_new not in serial_text:
        raise SystemExit(f"expected GENI serial object rule in {serial_mk}")
    geni_console_c = root / "drivers/tty/serial/msm_geni_serial_console.c"
    geni_text = geni_console_c.read_text(encoding="utf-8")
    for old, new in (
        ("writel_relaxed_no_log(value, (base + offset));", "writel_relaxed(value, (base + offset));"),
        ("return readl_relaxed_no_log(base + offset);", "return readl_relaxed(base + offset);"),
        ("static void geni_write_reg_nolog_earlycon(", "static void geni_write_reg_nolog_earlycon("),
        ("static void msm_geni_serial_wr_char(struct uart_port *uport, int ch)", "static void msm_geni_serial_wr_char(struct uart_port *uport, unsigned char ch)"),
    ):
        if old in geni_text:
            geni_text = geni_text.replace(old, new, 1)
    if "writel_relaxed_no_log(value," in geni_text or "readl_relaxed_no_log(base" in geni_text:
        raise SystemExit(f"GENI early console no-log accessor patch failed in {geni_console_c}")
    geni_console_c.write_text(geni_text, encoding="utf-8", newline="")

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
