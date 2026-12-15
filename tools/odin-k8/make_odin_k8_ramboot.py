"""Package an Image.gz with a stock v3 ramdisk for fastboot boot testing.

This only writes a local candidate image; it never invokes fastboot or flashes.
The K8 firmware is embedded in the kernel and separately verified here.
"""
from pathlib import Path
import hashlib, struct, sys

PAGE=4096
EXPECTED_FW_SHA='dedfe0fd65d0801d2d7a557f6d87d01fa1fe6d341494a565f28fa623d5144c79'

def pad(x): return x+b'\0'*((-len(x))%PAGE)
def sha(x): return hashlib.sha256(x).hexdigest()

if len(sys.argv)!=5: raise SystemExit('usage: make_odin_k8_ramboot.py <Image.gz> <stock_boot.img> <K8.ftb> <out.img>')
IMAGE,STOCK,FIRMWARE,OUT=map(Path,sys.argv[1:])
if not IMAGE.is_file() or not FIRMWARE.is_file() or not STOCK.is_file():
    raise SystemExit('missing input artifact')
if OUT.exists(): raise SystemExit(f'refusing overwrite {OUT}')
fw=FIRMWARE.read_bytes()
if len(fw)!=124072 or sha(fw)!=EXPECTED_FW_SHA or fw[:4]!=b'\x55\xaa\x55\xaa':
    raise SystemExit('K8 firmware size/hash/signature mismatch')
img=IMAGE.read_bytes()
if img[:2]!=b'\x1f\x8b': raise SystemExit('Image.gz signature mismatch')
boot=STOCK.read_bytes()
if boot[:8]!=b'ANDROID!': raise SystemExit('stock boot image magic mismatch')
ksz,rsz,osv,hdrsz=struct.unpack_from('<4I',boot,8)
if struct.unpack_from('<I',boot,40)[0] != 3: raise SystemExit('stock boot is not header v3')
off=PAGE+((ksz+PAGE-1)//PAGE)*PAGE
ram=boot[off:off+rsz]
if len(ram)!=rsz or ram[:2]!=b'\x1f\x8b': raise SystemExit('invalid stock ramdisk')
# Copy exact stock boot header and ramdisk; only substitute Image.gz payload.
h=bytearray(boot[:PAGE]); struct.pack_into('<I',h,8,len(img)); struct.pack_into('<I',h,12,len(ram)); struct.pack_into('<I',h,16,osv); struct.pack_into('<I',h,20,1580); struct.pack_into('<I',h,40,3)
blob=bytes(h)+pad(img)+pad(ram)
# Round-trip checks: kernel and ramdisk bytes match their inputs exactly.
k2,r2=struct.unpack_from('<II',blob,8); roff=PAGE+((k2+PAGE-1)//PAGE)*PAGE
assert blob[PAGE:PAGE+k2]==img
assert blob[roff:roff+r2]==ram
OUT.write_bytes(blob)
print('candidate',OUT,'size',len(blob),'sha256',sha(blob))
print('Image.gz',len(img),sha(img))
print('ramdisk',len(ram),sha(ram),'stock_ramdisk_sha',sha(boot[off:off+rsz]))
print('K8 firmware',len(fw),sha(fw),'embedded in kernel by CONFIG_EXTRA_FIRMWARE')
