"""按仓库中的验收清单核验 Nexus。仅 --publish 可以调用 Maven 上传。"""
import argparse
import hashlib
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, build_opener
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
VERSION = "11.32"
UPSTREAM = "1.32"
COMMIT = "49e794037c6be07053ce930f71f9c31b09180920"
CHANGES = "version-only"
HOSTED = "maven-releases"
GROUP = "maven-public"
STEM = f"snakeyaml-{VERSION}"
FILES = {
    "jars": f"{STEM}.jar",
    "sources": f"{STEM}-sources.jar",
    "javadocs": f"{STEM}-javadoc.jar",
    "poms": f"{STEM}.pom",
}


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as data:
        for block in iter(lambda: data.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def inventory(local):
    manifest = ROOT / "checksums" / f"{VERSION}.sha256"
    output = ROOT / "artifacts" / VERSION
    if local and (output / "SHA256SUMS").read_bytes() != manifest.read_bytes():
        raise ValueError(f"{VERSION} 本地 SHA256SUMS 与验收清单不符")
    entries = {}
    for line in manifest.read_text().splitlines():
        digest, relative = line.split()
        if relative in entries or not re.fullmatch("[0-9a-f]{64}", digest):
            raise ValueError(f"清单条目错误 {relative}")
        entries[relative] = digest
    expected = {f"{kind}/{name}" for kind, name in FILES.items()}
    if set(entries) != expected:
        raise ValueError(f"清单应恰好包含 {sorted(expected)}")
    files = {}
    for kind, name in FILES.items():
        digest = entries[f"{kind}/{name}"]
        path = output / kind / name
        if local:
            if path.is_symlink() or not path.is_file() or sha256(path) != digest:
                raise ValueError(f"本地文件校验失败 {path.name}")
        files[kind] = (path, digest)
    if local:
        pom = ET.parse(files["poms"][0]).getroot()
        for node in pom.iter():
            node.tag = node.tag.split("}")[-1]
        for key, value in {"groupId": "org.yaml", "artifactId": "snakeyaml", "version": VERSION,
                           "properties/whaleops.upstream.version": UPSTREAM,
                           "properties/whaleops.upstream.commit": COMMIT,
                           "properties/whaleops.changes": CHANGES}.items():
            if pom.findtext(key) != value:
                raise ValueError(f"POM 字段不符 {key}")
    return files


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def fetch(url):
    try:
        with build_opener(ProxyHandler({}), NoRedirect()).open(url, timeout=30) as response:
            if response.status != 200:
                raise ValueError(f"Nexus 返回 HTTP {response.status}")
            digest = hashlib.sha256()
            for chunk in iter(lambda: response.read(1024 * 1024), b""):
                digest.update(chunk)
            return digest.hexdigest()
    except HTTPError as error:
        error.close()
        if error.code == 404:
            return None
        raise


def present(repo, files):
    found = 0
    for kind, (_, digest) in files.items():
        actual = fetch(f"{repo}/org/yaml/snakeyaml/{VERSION}/{FILES[kind]}")
        if actual is None:
            continue
        if actual != digest:
            raise ValueError(f"远端 SHA-256 不符 {FILES[kind]}")
        found += 1
    if 0 < found < len(files):
        raise ValueError(f"远端制品不完整 {VERSION}，停止操作")
    return found == len(files)


def inspect(repo, files):
    complete = present(repo, files)
    total = len(files)
    print(f"{repo.split('/')[-1]} 校验一致 {total if complete else 0}/{total} 个文件")
    return not complete


def deploy(repo, files, server_id, settings):
    mvn = os.environ.get("MVN_BIN", "mvn")
    args = [mvn, "-B", "-ntp", "-nsu"]
    if settings:
        args.extend(["-s", settings])
    args.extend(["org.apache.maven.plugins:maven-deploy-plugin:3.1.1:deploy-file",
                 f"-Durl={repo}/", f"-DrepositoryId={server_id}", "-DgeneratePom=false"])
    # 只将已核对的文件交给 Maven，避免构建目录被并发重建。
    with tempfile.TemporaryDirectory() as tmp:
        staged = {}
        for kind, (path, digest) in files.items():
            data = path.read_bytes()
            if hashlib.sha256(data).hexdigest() != digest:
                raise ValueError(f"预检后文件发生变化 {path.name}")
            staged[kind] = Path(tmp) / FILES[kind]
            staged[kind].write_bytes(data)
        wrapper = ROOT / ".mvn"
        if wrapper.is_dir():
            shutil.copytree(wrapper, Path(tmp) / ".mvn")
        args.append(f"-DpomFile={staged['poms']}")
        args.extend([f"-Dfile={staged['jars']}",
                     f"-Dsources={staged['sources']}",
                     f"-Djavadoc={staged['javadocs']}"])
        if present(repo, files):
            return
        subprocess.run(args, cwd=tmp, check=True, timeout=330)
        if not present(repo, files):
            raise ValueError("发布后未找到制品")


def run(args):
    base = os.environ.get("NEXUS_BASE_URL", "").rstrip("/")
    url = urlsplit(base)
    if (url.scheme not in ("http", "https") or not url.hostname or url.username is not None
            or url.path or url.query or url.fragment or any(c.isspace() for c in base)):
        raise ValueError("请设置 NEXUS_BASE_URL，仅包含协议、主机和可选端口")
    hosted = f"{base}/repository/{HOSTED}"
    group = f"{base}/repository/{GROUP}"
    files = inventory(args.publish or args.dry_run)
    if inspect(hosted, files):
        print(f"缺少 org.yaml:snakeyaml:{VERSION}")
        if args.dry_run:
            return
        if not args.publish:
            raise ValueError("发布库校验未通过")
        server_id = os.environ.get("NEXUS_SERVER_ID", "")
        if not re.fullmatch("[A-Za-z0-9_.-]+", server_id):
            raise ValueError("请设置 NEXUS_SERVER_ID，引用 Maven settings.xml 的 server id")
        deploy(hosted, files, server_id, os.environ.get("NEXUS_SETTINGS", ""))
    if inspect(group, files):
        raise ValueError("下载组校验未通过，请检查 Nexus 同步状态")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true", help="预检本地产物及远端状态，不上传")
    mode.add_argument("--publish", action="store_true", help="仅向发布库上传完全缺失的坐标")
    try:
        run(parser.parse_args())
    except (OSError, ValueError, ET.ParseError, subprocess.SubprocessError) as error:
        sys.exit(f"停止操作，{error}")
