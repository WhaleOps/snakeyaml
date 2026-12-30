# 变更记录

## 11.32

- 基于上游 1.32（commit 49e794037c6be07053ce930f71f9c31b09180920）构建内部版本 11.32，替代与 Maven Central 官方 2.0 同 GAV 的 `2.0` 编号，避免与中央官方 2.0 冲突导致的解析歧义和本地缓存遮蔽。
- POM 增加 `whaleops.upstream.version`、`whaleops.upstream.commit`、`whaleops.changes` 属性；JAR MANIFEST 增加 `Implementation-Vendor`、`Implementation-Version`、`Upstream-Name`、`Upstream-Version`、`Upstream-Commit`、`WhaleOps-Changes`。
- 新增 `scripts/collect.py`（本地校验、导出制品并生成 checksums）与 `scripts/publish.py`（只读核验 / `--dry-run` / `--publish`）。
- 2026-12-30 发布到内部 Nexus `maven-releases`，回读 `maven-releases` 与 `maven-public` 各 4 个文件，SHA-256 一致；同时撤回误发布的 `org.yaml:snakeyaml:2.0`。
- 无 Java 代码改动（与官方 1.32 JAR 除 `META-INF` 外逐条目一致），未修复 CVE-2022-1471。
