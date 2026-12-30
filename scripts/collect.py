"""校验本地构建产物，导出 artifacts/11.32 并生成或核对 checksums/11.32.sha256。"""
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import zipfile
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
VERSION = "11.32"
UPSTREAM = "1.32"
ARTIFACT = "snakeyaml"
COMMIT = "49e794037c6be07053ce930f71f9c31b09180920"
CHANGES = "version-only"
CENTRAL_BASE = "https://repo.maven.apache.org/maven2/org/yaml/snakeyaml"


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as data:
        for block in iter(lambda: data.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def require(ok, item):
    if not ok:
        raise ValueError(f"校验失败 {item}")


def load_official():
    manifest = ROOT / "checksums" / f"{UPSTREAM}.sha256"
    lines = manifest.read_text().splitlines()
    require(len(lines) == 1, manifest)
    digest, name = lines[0].split()
    require(name == f"snakeyaml-{UPSTREAM}.jar", manifest)
    maven = Path(os.environ.get("M2_REPO", Path.home() / ".m2/repository"))
    cache = ROOT / ".cache/official" / name
    for path in (maven / "org/yaml/snakeyaml" / UPSTREAM / name, cache):
        if path.is_file():
            require(sha256(path) == digest, path)
            return path
    cache.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=cache.parent) as tmp:
        download = Path(tmp) / name
        subprocess.run(["curl", "--disable", "--fail", "--silent", "--show-error",
                        "--proto", "=https", "--connect-timeout", "15", "--max-time", "90",
                        "--retry", "3", "--retry-all-errors", "--output", str(download),
                        f"{CENTRAL_BASE}/{UPSTREAM}/{name}"], check=True)
        require(sha256(download) == digest, download)
        download.replace(cache)
    return cache


def check_pom(path):
    doc = ET.parse(path).getroot()
    for node in doc.iter():
        node.tag = node.tag.split("}")[-1]
    expected = {"groupId": "org.yaml", "artifactId": "snakeyaml", "version": VERSION,
                "packaging": "bundle",
                "properties/whaleops.upstream.version": UPSTREAM,
                "properties/whaleops.upstream.commit": COMMIT,
                "properties/whaleops.changes": CHANGES}
    for key, value in expected.items():
        require(doc.findtext(key) == value, (path, key))


def manifest_headers(jar):
    text = jar.read("META-INF/MANIFEST.MF").decode("utf-8")
    headers = {}
    for line in text.replace("\r\n ", "").replace("\r\n\t", "").split("\r\n"):
        if ":" in line:
            key, value = line.split(":", 1)
            headers[key.strip()] = value.strip()
    return headers


def check_jar(path, baseline):
    versions = {}
    with zipfile.ZipFile(path) as jar, zipfile.ZipFile(baseline) as official:
        require(jar.testzip() is None, path)
        headers = manifest_headers(jar)
        for key, value in [("Implementation-Vendor", "WhaleOps"),
                           ("Implementation-Version", VERSION),
                           ("Upstream-Name", "SnakeYAML"),
                           ("Upstream-Version", UPSTREAM),
                           ("Upstream-Commit", COMMIT),
                           ("WhaleOps-Changes", CHANGES)]:
            require(headers.get(key) == value, (path, key))
        for file in jar.namelist():
            if file.endswith(".class"):
                data = jar.read(file)
                require(data[:4] == bytes.fromhex("cafebabe"), file)
                versions[file] = int.from_bytes(data[6:8], "big")
        require(versions and max(versions.values()) <= 52, (path, "class version"))
        payload = sorted(n for n in jar.namelist() if not n.startswith("META-INF/") and not n.endswith("/"))
        expected = sorted(n for n in official.namelist() if not n.startswith("META-INF/") and not n.endswith("/"))
        require(payload == expected, (path, "条目与官方基线不一致"))
        for name in payload:
            require(jar.read(name) == official.read(name), (path, name))
        meta = sorted(n for n in jar.namelist() if n.startswith("META-INF/") and not n.endswith("/"))
        require(all(n in ("META-INF/MANIFEST.MF", "META-INF/maven/org.yaml/snakeyaml/pom.xml",
                          "META-INF/maven/org.yaml/snakeyaml/pom.properties") for n in meta), (path, meta))
    return len(versions), max(versions.values())


def check_archive(path, item):
    with zipfile.ZipFile(path) as archive:
        require(archive.testzip() is None, path)
        require(len(archive.namelist()) > 1, (path, item))


def main():
    baseline = load_official()
    target = ROOT / "target"
    stem = f"{ARTIFACT}-{VERSION}"
    sources = {
        f"jars/{stem}.jar": target / f"{stem}.jar",
        f"sources/{stem}-sources.jar": target / f"{stem}-sources.jar",
        f"javadocs/{stem}-javadoc.jar": target / f"{stem}-javadoc.jar",
        f"poms/{stem}.pom": ROOT / "pom.xml",
    }
    check_pom(sources[f"poms/{stem}.pom"])
    classes, max_version = check_jar(sources[f"jars/{stem}.jar"], baseline)
    check_archive(sources[f"sources/{stem}-sources.jar"], "sources")
    check_archive(sources[f"javadocs/{stem}-javadoc.jar"], "javadoc")

    out = ROOT / "artifacts" / VERSION
    checksums = []
    for name, original in sorted(sources.items()):
        dest = out / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(original, dest)
        checksums.append(f"{sha256(dest)}  {name}\n")
    (out / "SHA256SUMS").write_text("".join(checksums))
    manifest = ROOT / "checksums" / f"{VERSION}.sha256"
    if manifest.exists():
        require(manifest.read_text() == "".join(checksums), "checksums/11.32.sha256 与本次产物不一致")
    else:
        manifest.write_text("".join(checksums))
    print(f"PASS {VERSION} 对应上游 {UPSTREAM}，{classes} 个 class 最高版本 {max_version}，4 个文件与官方基线一致")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.CalledProcessError, ET.ParseError) as error:
        sys.exit(f"校验失败，{error}")
