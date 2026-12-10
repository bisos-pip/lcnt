# -*- coding: utf-8 -*-
""" #+begin_org
* ~[Summary]~ :: The single source of facts of LCNT's speech-to-text: the faster-whisper engine, its
isolated venv and its hash-pinned set, and the Whisper model it uses. Pure: no side effects at import.
#+end_org """

import os
import pathlib
import typing

from bisos.lcnt import lcntTtsInfo

#
# Decided with the user, 2026-12-03 (aiActivity_EmacsConf26 AI-WorkPlan.org, 4.4):
#   - Captions come from what was actually said: Whisper's transcript, not the pnote text.
#   - Whisper replaces aeneas (unmaintained, hard to install on current Python, needs espeak) for
#     the timing as well: its word timestamps are the timing.
#   - faster-whisper (CTranslate2), not openai-whisper (PyTorch): a much smaller runtime, int8 on CPU.
#   - CPU only for now. The GPU of the first host (an RTX 5060 Ti, compute 12.0) would need the CUDA 12
#     cuBLAS and cuDNN 9 wheels (about 1.5 GB) beside ctranslate2; not done. Not near real time.
#

# An exception to asc, in a venv of its own under /bisos/venv/py3/isolated/ (as Piper's): ctranslate2,
# onnxruntime, av and numpy are large binary wheels nothing in asc needs, and the set is pinned as a whole.
venv = pathlib.Path("/bisos/venv/py3/isolated/fasterWhisper")
venvPython = lcntTtsInfo.venvPython
fasterWhisperVersion = "1.2.1"

# The whole resolved set of faster-whisper 1.2.1 (2026-12-03, pip --dry-run --report), each sha256 being
# PyPI's published digest. Binary wheels for CPython 3.13, x86_64: the set is for amd64 + Python 3.13 only.
reqsArch = "amd64"
reqs: typing.Tuple[typing.Tuple[str, str, str], ...] = (
    ("anyio", "4.16.0", "c66ae634e0b8228396b801741beb3294326d4b6102f7bba4041c0dfb58c29026"),
    ("av", "19.0.2", "9c1da7aad0fa6c13b4a5c1e7985be0d13f8526a96284573acaf3d55ead6d3fe8"),
    ("click", "8.5.1", "8bb5376d2006950386f8c6427613334a2acadc5f559cb80e638d00b4df957e37"),
    ("ctranslate2", "4.9.1", "a336bd1731d0470c0eb40dc37659cec10ff6029d48cfb4fe51f55ef4f0c22c44"),
    ("faster-whisper", fasterWhisperVersion, "79a66ad50688c0b794dd501dc340a736992a6342f7f95e5811be60b5224a26a7"),
    ("filelock", "4.3.2", "02a8801bc6b2a80921bf3d7895c63084d53bae2a3c86783adce5ae2b89a1825b"),
    ("flatbuffers", "25.12.19", "7634f50c427838bb021c2d66a3d1168e9d199b0607e6329399f04846d42e20b4"),
    ("fsspec", "2026.9.0", "8dd6e646e99ea382bd85f97a45e6b526a442d79423a7dc673f1e2756d05fcb5f"),
    ("h11", "0.16.0", "63cf8bbe7522de3bf65932fda1d9c2772064ffb3dae62d55932da54b31cb6c86"),
    ("hf-xet", "1.8.0", "29dab7c904cd1914a0439c6e1306c12c7497c8bd32290fbe563ebf51ca4b6d6d"),
    ("httpcore2", "2.17.1", "b2c2d4eea12e99def2ff6df2b3c79db51a443af605ba05aff597dea495a0a5f8"),
    ("httpx2", "2.17.1", "8bfe9522275b4ba60161493b4cd22d2c397ad31e52e99a594c46c91a519beae6"),
    ("huggingface-hub", "2.5.0", "f8565260f2031f5a62301d01d8d80bf6f889390f3c3f1b1cfe6d7e10b5a02db8"),
    ("idna", "3.20", "ab7ae7122974553370f0bdb919e1a960b2cd1bc1ef0276416d896db81c14582c"),
    ("numpy", "2.5.5", "824025655df929268bfe6b47ed91a00d14209a6f760847cf150be446829e1ce4"),
    ("onnxruntime", "1.32.0", "02ea12a28c069ea8510093d95a7f6ff8126bfd9fc5c0d3381c03b80fb2b424ba"),
    ("packaging", "26.4", "81383611a09c1bc0b08b76e0fd5829d7c6824c65b27a6aee339da133f4233ea2"),
    ("protobuf", "7.36.2", "89f23aa53c24553a2416fd4fd1ec06f74fa42b14b546d8883128813f775bbfd2"),
    ("pyyaml", "6.0.4", "50588147ab2c6a59b5f990a4905db80899a6c2bd197e046a6201f1e67587e794"),
    ("tokenizers", "0.23.3", "376851d22bcf9d650a5c3090bb83e6cf9e895fbf0595369fa4cd43c1f69b5f87"),
    ("tqdm", "4.70.1", "c293e525e6fef9c20e8728fd4612df02a0aa31bb5fe91ecd93e123b1b7bffa73"),
    ("truststore", "0.10.5", "9aaaedaefaf06d8b206278cf8b5012bc897f485a874503501e12d776df78951c"),
    ("typing-extensions", "4.16.0", "481caa481374e813c1b176ada14e97f1f67a4539ce9cfeb3f350d78d6370c2e8"),
)

venvPythonBin = venv / "bin" / "python"

# The model: OpenAI's Whisper large-v3 weights (MIT), converted to CTranslate2 by Systran, fetched at one
# pinned revision, never by name at run time, each file checked against its sha256 (model.bin's is also
# its Hugging Face LFS oid). README.md is kept beside it as the record of its origin and licence.
modelName = "faster-whisper-large-v3"
modelRepo = "https://huggingface.co/Systran/faster-whisper-large-v3"
modelRevision = "edaa852ec7e145841d8ffdb056a99866b5f0a478"   # main, 2026-12-03
modelDir = pathlib.Path("/bisos/var/lcnt/whisperModels") / modelName
modelFiles: typing.Tuple[typing.Tuple[str, str], ...] = (
    ("config.json", "a9306624f5ec14270a014b647e5c316b6e03a662c369758d1b90697a7b0655b9"),
    ("model.bin", "69f74147e3334731bc3a76048724833325d2ec74642fb52620eda87352e3d4f1"),
    ("preprocessor_config.json", "7ccc62c6f2765af1f3b46c00c9b5894426835a05021c8b9c01eecb6dfb542711"),
    ("tokenizer.json", "6d8cbd7cd0d8d5815e478dac67b85a26bbe77c1f5e0c6d76d1ce2abc0e5f21ca"),
    ("vocabulary.json", "c69260f2ab26d659b7c398f9a2b2b48ed0df16c3b47d7326782fd9cba71690c1"),
    ("README.md", "39e96252229f5a3d0141dc81afb65a36fd205461ac21e5b70f2cd1248ef0082c"),
)


def reqsContent() -> str:
    """The hashed requirements file of faster-whisper's isolated venv."""
    return "".join(f"{n}=={v} --hash=sha256:{h}\n" for n, v, h in reqs)


def venvSetupScript() -> str:
    """Bash: the isolated venv, created once, then the hashed set installed into it. Idempotent.

    As lcntTtsInfo.venvSetupScript: --require-hashes --no-deps, refused on another architecture.
    """
    return f"""
set -e
a=$(dpkg --print-architecture)
[ "$a" = "{reqsArch}" ] || {{ echo "{venv.name}: hashed set covers {reqsArch} only, not $a" >&2; exit 1; }}
if [ ! -x {venv}/bin/pip ] ; then
    mkdir -p {venv.parent}
    {venvPython} -m venv {venv}
fi
reqs=$(mktemp)
trap 'rm -f "$reqs"' EXIT
cat > "$reqs" <<'ISOLATED_REQS_EOF'
{reqsContent()}ISOLATED_REQS_EOF
{venv}/bin/pip install --quiet --disable-pip-version-check --require-hashes --no-deps -r "$reqs"
{venv}/bin/pip check
"""


def modelFetchScript() -> str:
    """Bash: the model's files into modelDir at modelRevision, each checked. Idempotent.

    A file already there with the right sha256 is left alone; a download is checked before it is moved
    into place, so a bad or changed file never lands.
    """
    lines = ["set -e", f"mkdir -p {modelDir}"]
    for fileName, sha in modelFiles:
        dest = modelDir / fileName
        url = f"{modelRepo}/resolve/{modelRevision}/{fileName}"
        lines.append(f"""
if echo "{sha}  {dest}" | sha256sum --check --status 2>/dev/null ; then
    echo "{fileName} -- in place"
else
    tmp=$(mktemp {modelDir}/.fetch.XXXXXX)
    curl -fsSL -o "$tmp" {url}
    if echo "{sha}  $tmp" | sha256sum --check --status ; then
        chmod 644 "$tmp"
        mv "$tmp" {dest}
        echo "{fileName} -- fetched"
    else
        rm -f "$tmp"
        echo "{fileName}: sha256 differs from the pin; not installed" >&2
        exit 1
    fi
fi""")
    return "\n".join(lines) + "\n"


def modelPresent() -> bool:
    """Every file of the model is in modelDir with its pinned sha256 (model.bin: 3 GB, a few seconds)."""
    return all(lcntTtsInfo.fileSha256(modelDir / fileName) == sha for fileName, sha in modelFiles)


def fasterWhisperPresent() -> bool:
    return os.access(venvPythonBin, os.X_OK) and (venv / "lib").exists() and any(
        (venv / "lib").glob("python3*/site-packages/faster_whisper"))
