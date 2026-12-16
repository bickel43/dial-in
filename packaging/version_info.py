"""Writes packaging/version_info.txt (Windows file properties) from app/version.py."""
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ver = re.search(r'"(.+?)"', open(os.path.join(ROOT, "app", "version.py")).read()).group(1)
nums = tuple((list(map(int, re.findall(r"\d+", ver))) + [0, 0, 0, 0])[:4])
open(os.path.join(ROOT, "packaging", "version_info.txt"), "w").write(f"""VSVersionInfo(
  ffi=FixedFileInfo(filevers={nums}, prodvers={nums}, mask=0x3f, flags=0x0, OS=0x40004, fileType=0x1, subtype=0x0, date=(0, 0)),
  kids=[
    StringFileInfo([StringTable('040904B0', [
      StringStruct('FileDescription', 'Dial-in'),
      StringStruct('ProductName', 'Dial-in'),
      StringStruct('FileVersion', '{ver}'),
      StringStruct('ProductVersion', '{ver}'),
      StringStruct('OriginalFilename', 'Dial-in.exe'),
      StringStruct('LegalCopyright', 'MIT License')])]),
    VarFileInfo([VarStruct('Translation', [1033, 1200])])
  ]
)
""")
print(ver)
