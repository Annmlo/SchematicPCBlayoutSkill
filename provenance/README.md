# 校验发布文件

在 [Annmlo 的发布页](https://github.com/Annmlo/SchematicPCBlayoutSkill/releases) 确认版本和公钥指纹。第一次核对时从自己信任的来源保存指纹和核验程序。收到转发的压缩包时，先在独立目录解压。请用已保存的程序核验，避免运行待查包里的任何程序。

公钥文件 `public.pem` 的 SHA-256 按原始 PEM 文件字节计算，包含换行。

~~~text
768086a7f859170b71c378ae5d48be11745f5da9a78fa0de5410708a3873bbcb
~~~

## 核对 v1.1.0

在可信副本的根目录打开 PowerShell。使用 Python 3.11 或更高版本和 `cryptography`。已有环境装好该依赖时可跳过第一条。需要独立环境时请在待查目录之外建立。

~~~powershell
python -m pip install cryptography
python -I -B -X utf8 provenance/verify.py "../待查副本" --version v1.1.0
~~~

要检查刚从官方仓库取得的当前目录，可运行 `python -I -B -X utf8 provenance/verify.py . --version v1.1.0`。环境通过用户目录安装依赖时，隔离模式 `-I` 可能找不到它，请在独立虚拟环境安装依赖。

1. 先比对公钥文件指纹，再检查 `manifest.sig` 中的 Ed25519 签名。签名覆盖 `manifest.json` 的原始字节，包括最终换行。`parentCommit` 对应发布提交的上一提交。
2. 再比对清单中的仓库、许可、版本、文件名及 SHA-256。清单包含核验程序和公钥。清单与签名自身由上一步检查。发布副本只排除根目录的 `.git`，新增缓存、改换行、少文件和符号链接都可能使检查失败。建议对刚解压或检出的副本运行。
3. 返回码为零且显示 `OK` 表示符合本版签名清单。`CHANGED` 表示内容变化，`MISSING` 表示缺失，`EXTRA` 表示新增。与签名版本有差异时先查版本、换行及本地修改。允许的修改与再分发见 [LICENSE](../LICENSE)。

校验只能确认持有对应密钥的一方签过这份清单，以及受检文件是否符合清单。它不能单独判断作者身份、权利归属、修改原因或具体用途，也不会检查电路质量。
