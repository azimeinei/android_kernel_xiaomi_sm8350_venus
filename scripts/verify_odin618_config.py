#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Verify the odin 6.18 kernel config before building.

Kept in the kernel tree (scripts/) so CI can call it right after olddefconfig
and fail fast when a driver switch we depend on is silently dropped.
"""
import sys

REQUIRED = [
    # USB gadget stack (adb / MTP / UVC)
    'CONFIG_USB_GADGET',
    'CONFIG_USB_CONFIGFS',
    'CONFIG_USB_LIBCOMPOSITE',
    'CONFIG_USB_F_FS',
    'CONFIG_USB_CONFIGFS_F_FS',
    # FunctionFS VFS - the stock vendor init does
    #   mkdir /dev/usb-ffs/adb ; mount functionfs adb /dev/usb-ffs/adb
    # so without this the mount fails and adbd never binds.
    'CONFIG_USB_FUNCTIONFS',
    # DWC3 + Qualcomm PHYs (vendor DTB uses qcom,usb-hsphy-snps-femto)
    # Parent wrapper is qcom,dwc-usb3-msm; DWC3 MSM glue supplies OTG role events.
    'CONFIG_USB_DWC3',
    'CONFIG_USB_DWC3_MSM',
    'CONFIG_USB_DWC3_DUAL_ROLE',
    'CONFIG_USB_DWC3_QCOM',
    # Explicit Lahaina downstream OTG wrapper matching qcom,dwc-usb3-msm
    'CONFIG_USB_DWC3_MSM',
    'CONFIG_PHY_QCOM_USB_SNPS_FEMTO_V2',
    # Storage / platform needed to actually boot the phone
    'CONFIG_SCSI_UFSHCD',
    'CONFIG_SCSI_UFSHCD_QTI',
    'CONFIG_SCSI_UFS_QCOM',
    'CONFIG_QTI_PLH',
]


def main():
    if len(sys.argv) != 2:
        sys.stderr.write('usage: %s <.config>\n' % sys.argv[0])
        return 2
    values = {}
    with open(sys.argv[1], encoding='utf-8', errors='replace') as handle:
        for line in handle:
            line = line.strip()
            if line.startswith('# CONFIG_') and line.endswith(' is not set'):
                values[line[2:].split()[0]] = False
            elif line.startswith('CONFIG_') and '=' in line:
                key, val = line.split('=', 1)
                values[key] = val.strip()

    missing = [k for k in REQUIRED if values.get(k) != 'y']
    for key in REQUIRED:
        print('config-check: %-44s %s' % (key, values.get(key, 'MISSING')))
    if missing:
        sys.stderr.write('config-check FAILED, missing: %s\n' % ', '.join(missing))
        return 1
    print('config-check: all %d required switches are set' % len(REQUIRED))
    return 0


if __name__ == '__main__':
    sys.exit(main())
