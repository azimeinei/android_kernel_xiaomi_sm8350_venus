"""Validate Odin 6.18 K8 firmware + USB config without touching the device."""
import hashlib
from pathlib import Path
import re
import sys

args = sys.argv[3:]
config_only = '--config-only' in args
if len(sys.argv) < 3:
    raise SystemExit('usage: verify_odin_k8_config.py <kernel.config> <st_fts_k8.ftb> [Image.gz] [--config-only] [--auto-conf PATH]')
config_path, fw_path = map(Path, sys.argv[1:3])
if '--auto-conf' in args:
    auto_idx = args.index('--auto-conf')
    if auto_idx + 1 >= len(args):
        raise SystemExit('--auto-conf requires a path')
    auto_path = Path(args[auto_idx + 1])
    del args[auto_idx:auto_idx + 2]
else:
    auto_path = None
args = [arg for arg in args if arg != '--config-only']
if config_only and args:
    raise SystemExit('do not provide Image.gz together with --config-only')
if len(args) > 1:
    raise SystemExit('unexpected extra arguments')
image_path = None if config_only else (Path(args[0]) if args else None)

def parse_config(path):
    values = {}
    for line in path.read_text(encoding='utf-8', errors='replace').splitlines():
        line = line.strip()
        if line.startswith('# CONFIG_') and line.endswith(' is not set'):
            values[line[2:].split()[0]] = 'n'
        elif line.startswith('CONFIG_') and '=' in line:
            key, val = line.split('=', 1)
            values[key] = val.strip()
    return values

values = parse_config(config_path)
auto_values = parse_config(auto_path) if auto_path else None

required_y = [
    'CONFIG_ARCH_QCOM', 'CONFIG_ARCH_LAHAINA', 'CONFIG_MACH_XIAOMI',
    'CONFIG_MACH_XIAOMI_ODIN', 'CONFIG_ANDROID_VENDOR_HOOKS', 'CONFIG_FTRACE', 'CONFIG_SCHED_WALT',
    'CONFIG_INPUT', 'CONFIG_INPUT_TOUCHSCREEN',
    'CONFIG_TOUCHSCREEN_ST_FTS_V521_SPI',
    'CONFIG_TOUCHSCREEN_ST_FTS_V521_SPI_K8_READONLY',
    'CONFIG_INPUT_TOUCHSCREEN',
    'CONFIG_TOUCHSCREEN_XIAOMI_TOUCHFEATURE',
    'CONFIG_SPI', 'CONFIG_SPI_MASTER', 'CONFIG_MSM_GENI_SE',
    'CONFIG_SPI_MSM_GENI',
    'CONFIG_F2FS_UNFAIR_RWSEM',
    'CONFIG_USB_GADGET', 'CONFIG_USB_CONFIGFS', 'CONFIG_USB_CONFIGFS_F_FS',
    'CONFIG_USB_DWC3', 'CONFIG_USB_DWC3_DUAL_ROLE', 'CONFIG_USB_DWC3_QCOM',
    'CONFIG_PHY_QCOM_USB_SNPS_FEMTO_V2',
    'CONFIG_ARM64_VA_BITS_39', 'CONFIG_ARM64_PA_BITS_48',
    'CONFIG_PHY_QCOM_UFS', 'CONFIG_QCOM_COMMAND_DB', 'CONFIG_QCOM_RPMH',
    'CONFIG_HWSPINLOCK', 'CONFIG_QCOM_SMEM', 'CONFIG_SERIAL_MSM_GENI',
    'CONFIG_ANDROID_BINDER_IPC', 'CONFIG_ANDROID_BINDERFS',
    'CONFIG_SCSI_UFSHCD_QTI', 'CONFIG_SCSI_UFS_QCOM',
    'CONFIG_SCSI_UFS_CRYPTO_QTI', 'CONFIG_REGULATOR',
    'CONFIG_QGKI', 'CONFIG_SCSI', 'CONFIG_SCSI_DMA',
    'CONFIG_RESET_CONTROLLER', 'CONFIG_GENERIC_MSI_IRQ',
    'CONFIG_SCSI_UFSHCD', 'CONFIG_SCSI_UFSHCD_PLATFORM',
    'CONFIG_SCSI_UFS_QCOM', 'CONFIG_SERIAL_MSM_GENI_HALF_SAMPLING',
    'CONFIG_SERIAL_EARLYCON',
    'CONFIG_REGULATOR_RPMH', 'CONFIG_PINCTRL_MSM',
    'CONFIG_PINCTRL_LAHAINA', 'CONFIG_INTERCONNECT',
    'CONFIG_INTERCONNECT_QCOM_LAHAINA',
    'CONFIG_COMMON_CLK_QCOM', 'CONFIG_QCOM_CLK_RPMH',
    'CONFIG_SM_GCC_8350', 'CONFIG_SM_DISPCC_8250', 'CONFIG_SM_GPUCC_8350',
    'CONFIG_SM_VIDEOCC_8350', 'CONFIG_QCOM_LLCC', 'CONFIG_QCOM_LAHAINA_LLCC',
    'CONFIG_ARM_QCOM_LPM_CPUIDLE', 'CONFIG_POWER_RESET_QCOM_REBOOT_REASON',
    'CONFIG_SPMI', 'CONFIG_MFD_SPMI_PMIC',
    'CONFIG_POWER_RESET_MSM', 'CONFIG_POWER_RESET_QCOM_REBOOT_REASON',
    'CONFIG_SPS', 'CONFIG_SPS_SUPPORT_NDP_BAM',
    'CONFIG_RPMSG_QCOM_GLINK_SPSS', 'CONFIG_QCOM_GLINK_PKT',
    'CONFIG_QCOM_SMP2P_SLEEPSTATE',
]
for key in required_y:
    print(f'{key}={values.get(key,"MISSING")}')
    if values.get(key)!='y': raise SystemExit(f'required config missing: {key}')
if values.get('CONFIG_MACH_XIAOMI_VENUS') == 'y':
    raise SystemExit('wrong board enabled: CONFIG_MACH_XIAOMI_VENUS=y')
if values.get('CONFIG_EFI_STUB') == 'y' or values.get('CONFIG_EFI') == 'y':
    raise SystemExit('legacy ARM64 Image diagnostic requires EFI stub/config disabled')
if values.get('CONFIG_ARM64_BTI_KERNEL') == 'y':
        raise SystemExit('stock-compatible PE header requires CONFIG_ARM64_BTI_KERNEL disabled')
if values.get('CONFIG_TOUCHSCREEN_ST_FTS_V521_SPI_K2') == 'y':
    raise SystemExit('wrong touch variant enabled: K2 option must be off for Odin K8')
if values.get('CONFIG_TOUCHSCREEN_ST_FTS_V521_SPI_K2_AUTO_UPDATE') == 'y':
    raise SystemExit('K2 automatic update must be off for Odin K8 candidate')
if values.get('CONFIG_USB_DWC3_MSM') == 'y':
    raise SystemExit('legacy USB_DWC3_MSM must be off for Odin K8 candidate')
if values.get('CONFIG_KSU') == 'y':
    raise SystemExit('KernelSU must be off in the minimal Odin K8 validation candidate')
for key in ('CONFIG_MIUS_IIO', 'CONFIG_SND_SOC_WCD9XXX_V2', 'CONFIG_SND_SOC_WCD937X', 'CONFIG_SND_SOC_WCD937X_SLAVE'):
    if values.get(key) == 'y':
        raise SystemExit(f'incompatible optional vendor subsystem must be off: {key}')
if auto_values is not None:
    for key in ('CONFIG_MIUS_IIO', 'CONFIG_SND_SOC_WCD9XXX_V2', 'CONFIG_SND_SOC_WCD937X', 'CONFIG_SND_SOC_WCD937X_SLAVE'):
        if auto_values.get(key) == 'y':
            raise SystemExit(f'vendor auto.conf re-enabled incompatible option: {key}')
for key in ('CONFIG_ARM64_VA_BITS_52', 'CONFIG_ARM64_LPA2', 'CONFIG_ARM64_PA_BITS_52'):
    if values.get(key) == 'y':
        raise SystemExit(f'Odin stock MMU contract forbids 52-bit/LPA2 option: {key}')
if values.get('CONFIG_USB_FUNCTIONFS') != 'y' or values.get('CONFIG_USB_FUNCTIONFS_GENERIC') != 'y':
    raise SystemExit('FunctionFS and FunctionFS_GENERIC must both be enabled for ADB gadget')

fw=fw_path.read_bytes()
want='dedfe0fd65d0801d2d7a557f6d87d01fa1fe6d341494a565f28fa623d5144c79'
h=hashlib.sha256(fw).hexdigest()
print('K8 firmware bytes=',len(fw),'sha256=',h,'magic=',fw[:4].hex())
if len(fw)!=124072 or h!=want or fw[:4]!=b'\x55\xaa\x55\xaa':
    raise SystemExit('K8 firmware does not match extracted stock vendor file')
if 'st_fts_k8.ftb' not in values.get('CONFIG_EXTRA_FIRMWARE',''):
    raise SystemExit('K8 firmware not embedded in built-in firmware list')
if 'st_fts_k2.ftb' in values.get('CONFIG_EXTRA_FIRMWARE',''):
    raise SystemExit('K2 firmware must not be embedded in Odin candidate')
if image_path is not None:
    if not image_path.is_file() or image_path.read_bytes()[:2] != b'\x1f\x8b':
        raise SystemExit('Image.gz missing or invalid gzip header')
    print('Image.gz bytes=',image_path.stat().st_size,'sha256=',hashlib.sha256(image_path.read_bytes()).hexdigest())
else:
    print('Image.gz validation deferred until after build')
print('PASS: Odin board, FTS K8, firmware and USB gadget config validated')
