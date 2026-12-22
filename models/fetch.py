"""Download the frozen KonIQ-10k MUSIQ checkpoint at build time only."""
from hashlib import sha256
from pathlib import Path
from urllib.request import urlopen

CHECKSUM = "e95806b9eae5f3814c410f574ba8e552362bd5bc63d758ed5b97860f5d6185aa"
URL = ("https://huggingface.co/chaofengc/IQA-PyTorch-Weights/"
       "resolve/main/musiq_koniq_ckpt-e95806b9.pth")
WEIGHTS = Path(__file__).with_name("musiq.pth")


def verify(data):
    if sha256(data).hexdigest() != CHECKSUM:
        raise ValueError("MUSIQ checkpoint checksum mismatch")


if __name__ == "__main__":
    if WEIGHTS.is_file():
        verify(WEIGHTS.read_bytes())
    else:
        with urlopen(URL, timeout=180) as response:
            data = response.read()
        verify(data)
        WEIGHTS.write_bytes(data)
