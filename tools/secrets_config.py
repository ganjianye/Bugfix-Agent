"""Encrypt or decrypt local BugFix secrets. Stdlib + OpenSSL."""
import argparse
import os
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "config"
PLAIN = CONFIG / "local.secrets.json"
ENC = CONFIG / "local.secrets.json.enc"
KEY = CONFIG / ".secrets.key"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def openssl(args):
    result = subprocess.run(
        ["openssl", *args],
        check=False,
        capture_output=True,
        text=True,
    )
    require(result.returncode == 0, result.stderr.strip() or "openssl 执行失败")


def ensure_key():
    CONFIG.mkdir(parents=True, exist_ok=True)
    if not KEY.is_file():
        KEY.write_bytes(os.urandom(32))
    require(KEY.stat().st_size >= 32, "密钥文件无效")
    return KEY


def encrypt():
    require(PLAIN.is_file(), "找不到 config/local.secrets.json")
    key = ensure_key()
    openssl(
        [
            "enc",
            "-aes-256-cbc",
            "-pbkdf2",
            "-salt",
            "-in",
            str(PLAIN),
            "-out",
            str(ENC),
            "-pass",
            "file:" + str(key),
        ]
    )
    print(ENC)


def decrypt():
    require(ENC.is_file(), "找不到 config/local.secrets.json.enc")
    require(KEY.is_file(), "找不到 config/.secrets.key，无法解密")
    openssl(
        [
            "enc",
            "-d",
            "-aes-256-cbc",
            "-pbkdf2",
            "-in",
            str(ENC),
            "-out",
            str(PLAIN),
            "-pass",
            "file:" + str(KEY),
        ]
    )
    print(PLAIN)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["encrypt", "decrypt"])
    args = parser.parse_args()
    if args.command == "encrypt":
        encrypt()
    else:
        decrypt()


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError) as exc:
        sys.exit("secrets 操作中止：{0}".format(exc))
