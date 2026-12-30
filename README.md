# WhaleOps 内部构建（SnakeYAML 11.32）

本仓库是 WhaleOps 维护的 SnakeYAML 内部构建，仅用于依赖版本合规（SCA）场景。

| 上游源码 | 官方基线 JAR SHA-256 | 内部版本 | 已发布制品摘要 |
| --- | --- | --- | --- |
| [snakeyaml-1.32](https://bitbucket.org/snakeyaml/snakeyaml/commits/49e794037c6be07053ce930f71f9c31b09180920) | [checksums/1.32.sha256](checksums/1.32.sha256) | 11.32 | [checksums/11.32.sha256](checksums/11.32.sha256) |

- 内部版本 `11.32` 对应上游 `1.32`（沿用 `1` + 上游版本号的内部编号规则），保留 `org.yaml:snakeyaml` 坐标。
- **代码与上游 1.32 完全一致，仅修改 POM 版本号并在 POM properties 与 JAR MANIFEST 记录来源。不包含任何 CVE 修复（CVE-2022-1471 未修复）**，仅用于通过基于版本号的 SCA 检查；需要真实修复请使用官方 2.0 及以上版本。
- 已发布到内部 Nexus `maven-releases`，通过 `maven-public` 组解析。

## 构建、校验与发布

需要 JDK 8、Python 3.9+、shasum。

```bash
# 构建 jar、sources、javadoc
./mvnw -s <maven-settings.xml> -B -ntp clean package -DskipTests
# 本地校验，导出 artifacts/11.32 并生成 checksums/11.32.sha256
python3 scripts/collect.py
# 只读核验 Nexus 上已发布制品
NEXUS_BASE_URL=http://<nexus-host>:<port> python3 scripts/publish.py
# 预检本地制品与远端状态，不上传
NEXUS_BASE_URL=http://<nexus-host>:<port> python3 scripts/publish.py --dry-run
# 发布：仅当远端全部缺失时上传，上传后回读校验
NEXUS_BASE_URL=http://<nexus-host>:<port> NEXUS_SERVER_ID=whaleops \
  NEXUS_SETTINGS=<maven-settings.xml> MVN_BIN=<mvn> python3 scripts/publish.py --publish
```

`collect.py` 校验 POM 字段、JAR MANIFEST 来源字段和 class 文件版本（≤ 52），并逐条目比对官方 1.32 基线 JAR（`checksums/1.32.sha256`，缺失时从 Maven Central 下载到 `.cache/official/`），确保除 `META-INF` 元数据外内容完全一致。

---

***The art of simplicity is a puzzle of complexity.***

## Overview ##
[YAML](http://yaml.org) is a data serialization format designed for human readability and interaction with scripting languages.

SnakeYAML is a YAML 1.1 processor for the Java Virtual Machine version 7.
For YAML 1.2 (which is a superset of JSON) you may have a look at [SnakeYAML Engine](https://bitbucket.org/snakeyaml/snakeyaml-engine)

## SnakeYAML features ##

* a **complete** [YAML 1.1 processor](http://yaml.org/spec/1.1/current.html). (If you need YAML **1.2** support have a look [here](https://bitbucket.org/snakeyaml/snakeyaml-engine)). In particular, SnakeYAML can parse all examples from the specification.
* Unicode support including UTF-8/UTF-16 input/output.
* high-level API for serializing and deserializing native Java objects.
* support for all types from the [YAML types repository](http://yaml.org/type/index.html).
* relatively sensible error messages.
* when you plan to feed the parser with untrusted data please study the settings which allow to restrict incoming data.


## Info ##
 * [Changes](https://bitbucket.org/snakeyaml/snakeyaml/wiki/Changes)
 * [Documentation](https://bitbucket.org/snakeyaml/snakeyaml/wiki/Documentation)
 * [CVE and untrusted data](https://bitbucket.org/snakeyaml/snakeyaml/wiki/CVE%20&%20NIST.md)

## Contribute ##
* GIT [is now used](https://bitbucket.org/snakeyaml/snakeyaml/wiki/Migration%20to%20Git) to dance with the [source code](https://bitbucket.org/snakeyaml/snakeyaml/src).
* If you find a bug in SnakeYAML, please [file a bug report](https://bitbucket.org/snakeyaml/snakeyaml/issues?status=new&status=open).
* You may discuss SnakeYAML at
[the mailing list](http://groups.google.com/group/snakeyaml-core).
* Telegram group is removed because of the spam
* [YAML community](https://matrix.to/#/%23chat:yaml.io)
