// 模型元数据校验：models.json ↔ models/<dir>/MODEL.json ↔ 实际文件
// 用法：node tools/validate-models.mjs [--json] [--root <仓库目录>]
// 退出码：0 全部通过；1 有校验错误；2 参数错误。
//
// 本文件同时作为模块供 tools/build-site.mjs 复用；不要在这里直接 process.exit。

import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const SELF = fileURLToPath(import.meta.url);
const DEFAULT_ROOT = path.resolve(path.dirname(SELF), "..");

export const ALLOWED_CLS = new Set(["original", "derived", "tool"]);
export const ALLOWED_STATUS = new Set(["idea", "design", "done"]);
export const REQUIRED_FIELDS = ["id", "title", "category", "status", "cls", "summary", "dir"];

// SemVer 2.0.0（不接受 v 前缀；预发布/构建元数据按规范校验）。
const SEMVER =
  /^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)(?:-((?:0|[1-9]\d*|\d*[A-Za-z-][0-9A-Za-z-]*)(?:\.(?:0|[1-9]\d*|\d*[A-Za-z-][0-9A-Za-z-]*))*))?(?:\+([0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*))?$/;

const PNG_SIGNATURE = Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]);
const WEBP_RIFF = Buffer.from("RIFF", "ascii");
const WEBP_TAG = Buffer.from("WEBP", "ascii");
const IMAGE_EXT = new Set([".png", ".jpg", ".jpeg", ".webp"]);
const LFS_POINTER_PREFIX = "version https://git-lfs.github.com/spec/v1";

const isObject = (value) => value !== null && typeof value === "object" && !Array.isArray(value);
const has = (object, key) => Object.prototype.hasOwnProperty.call(object, key);
const isNonEmptyString = (value) => typeof value === "string" && value.trim() !== "";

function readDir(dir) {
  try {
    return fs.readdirSync(dir, { withFileTypes: true });
  } catch {
    return null;
  }
}

function addError(errors, id, field, problem) {
  errors.push({ id, field, problem });
}

// 按目录项原名逐段核对，macOS 默认大小写不敏感，不能用 existsSync 代替。
function exactChild(parent, name) {
  const entries = readDir(parent);
  if (!entries) return null;
  return entries.find((entry) => entry.name === name) ?? null;
}

function pathIsInside(base, target) {
  const rel = path.relative(base, target);
  return rel === "" || (!rel.startsWith(`..${path.sep}`) && rel !== ".." && !path.isAbsolute(rel));
}

function checkRelativePath({ base, modelsRoot, modelsRootReal, rel, id, field, errors }) {
  if (typeof rel !== "string" || rel.trim() === "") {
    addError(errors, id, field, "路径必须是非空字符串");
    return null;
  }
  if (path.isAbsolute(rel)) {
    addError(errors, id, field, `不允许绝对路径：${rel}`);
    return null;
  }
  if (rel.includes("\\")) {
    addError(errors, id, field, `路径必须使用 / 分隔，不能含反斜杠：${rel}`);
    return null;
  }

  const segments = rel.split("/");
  if (segments.some((segment) => segment === "" || segment === ".")) {
    addError(errors, id, field, `路径含空段或 . 段：${rel}`);
    return null;
  }
  if (segments.includes("..")) {
    addError(errors, id, field, `路径不能包含 ..：${rel}`);
    return null;
  }

  const absolute = path.resolve(base, rel);
  if (!pathIsInside(modelsRoot, absolute)) {
    addError(errors, id, field, `路径越出 models/ 目录：${rel}`);
    return null;
  }

  let current = base;
  for (let index = 0; index < segments.length; index += 1) {
    const segment = segments[index];
    const entry = exactChild(current, segment);
    if (!entry) {
      addError(errors, id, field, `文件不存在（大小写敏感）：${rel}`);
      return null;
    }
    const next = path.join(current, segment);
    const last = index === segments.length - 1;
    if (!last && !entry.isDirectory()) {
      addError(errors, id, field, `路径中间段不是目录：${rel}`);
      return null;
    }
    current = next;
  }

  let stat;
  try {
    stat = fs.statSync(current);
  } catch {
    addError(errors, id, field, `文件无法读取（可能是失效符号链接）：${rel}`);
    return null;
  }
  if (!stat.isFile()) {
    addError(errors, id, field, `不是普通文件：${rel}`);
    return null;
  }

  try {
    const real = fs.realpathSync(current);
    if (!pathIsInside(modelsRootReal, real)) {
      addError(errors, id, field, `符号链接指向 models/ 目录之外：${rel}`);
      return null;
    }
  } catch {
    addError(errors, id, field, `文件真实路径无法解析：${rel}`);
    return null;
  }

  return current;
}

// LFS 文件在工作树里可能仍是指针；返回 { size }（size 缺失时为 null），非指针返回 null。
function readLfsPointer(absolute, statSize) {
  if (statSize > 1024) return null;
  let fd;
  try {
    fd = fs.openSync(absolute, "r");
    const head = Buffer.alloc(256);
    const bytes = fs.readSync(fd, head, 0, head.length, 0);
    const text = head.subarray(0, bytes).toString("utf8");
    if (!text.startsWith(`${LFS_POINTER_PREFIX}\n`)) return null;
    const match = text.match(/^size (\d+)$/m);
    return { size: match ? Number(match[1]) : null };
  } catch {
    return null;
  } finally {
    if (fd !== undefined) fs.closeSync(fd);
  }
}

function verifyStoredSize({ absolute, rel, size, id, field, errors }) {
  let stat;
  try {
    stat = fs.statSync(absolute);
  } catch {
    return; // 文件缺失已由 checkRelativePath 报出。
  }
  const pointer = readLfsPointer(absolute, stat.size);
  if (pointer) {
    if (pointer.size === null) {
      addError(errors, id, field, `LFS 指针缺少 size 行：${rel}`);
      return;
    }
    if (size !== pointer.size) {
      addError(errors, id, field, `与 LFS 指针 size 不一致：${size} ≠ ${pointer.size}（${rel}）`);
    }
    return;
  }
  if (size !== stat.size) {
    addError(errors, id, field, `与实际文件大小不一致：${size} ≠ ${stat.size}（${rel}）`);
  }
}

function checkPreviewImage({ absolute, rel, id, field, errors, requireImage = false }) {
  const ext = path.extname(rel).toLowerCase();
  if (!IMAGE_EXT.has(ext)) {
    if (requireImage) {
      addError(errors, id, field, `不是支持的图片扩展名（${[...IMAGE_EXT].join(" / ")}）：${rel}`);
    }
    return;
  }

  let stat;
  try {
    stat = fs.statSync(absolute);
  } catch {
    return;
  }
  if (stat.size === 0) {
    addError(errors, id, field, `预览图为空文件：${rel}`);
    return;
  }
  // 指针里没有图片内容，无法校验 magic；发布前跑 script 时会用真实文件。
  if (readLfsPointer(absolute, stat.size)) return;

  let fd;
  try {
    fd = fs.openSync(absolute, "r");
    const head = Buffer.alloc(12);
    const bytes = fs.readSync(fd, head, 0, head.length, 0);
    if (ext === ".png" && (bytes < 8 || !head.subarray(0, 8).equals(PNG_SIGNATURE))) {
      addError(errors, id, field, `PNG 文件头不正确：${rel}`);
    }
    if ((ext === ".jpg" || ext === ".jpeg") && (bytes < 3 || head[0] !== 0xff || head[1] !== 0xd8 || head[2] !== 0xff)) {
      addError(errors, id, field, `JPEG 文件头不正确：${rel}`);
    }
    if (ext === ".webp" && (bytes < 12 || !head.subarray(0, 4).equals(WEBP_RIFF) || !head.subarray(8, 12).equals(WEBP_TAG))) {
      addError(errors, id, field, `WebP 文件头不正确：${rel}`);
    }
  } catch {
    addError(errors, id, field, `预览图无法读取：${rel}`);
  } finally {
    if (fd !== undefined) fs.closeSync(fd);
  }
}

function checkOptionalViewerVersion({ value, id, field, errors }) {
  if (value === undefined) return;
  if (typeof value !== "string") {
    addError(errors, id, field, "viewerVersion 必须是字符串");
    return;
  }
  if (!SEMVER.test(value)) {
    addError(errors, id, field, `viewerVersion 不是合法 semver：${value}`);
  }
}

function checkPathList({ value, field, base, modelsRoot, modelsRootReal, id, errors, checkImage, fileRels }) {
  if (value === undefined) return;
  if (!Array.isArray(value)) {
    addError(errors, id, field, "必须是数组");
    return;
  }
  value.forEach((rel, index) => {
    const itemField = `${field}[${index}]`;
    const absolute = checkRelativePath({ base, modelsRoot, modelsRootReal, rel, id, field: itemField, errors });
    if (absolute && checkImage) {
      checkPreviewImage({ absolute, rel, id, field: itemField, errors });
    }
    if (absolute && fileRels && !fileRels.has(rel)) {
      addError(errors, id, itemField, `不在 files[] 中（可能未跟踪或索引过期）：${rel}`);
    }
  });
}

function checkFiles({ value, id, dir, modelDirAbsolute, modelsRoot, modelsRootReal, errors }) {
  if (value === undefined) return null;
  if (!Array.isArray(value)) {
    addError(errors, id, "files", "必须是数组");
    return null;
  }
  const byRel = new Map();
  value.forEach((file, index) => {
    const field = `files[${index}]`;
    if (!isObject(file)) {
      addError(errors, id, field, "必须是对象");
      return;
    }
    let rel = null;
    if (!isNonEmptyString(file.rel)) {
      addError(errors, id, `${field}.rel`, "必须是非空字符串");
    } else {
      rel = file.rel;
      if (byRel.has(rel)) {
        addError(errors, id, `${field}.rel`, `重复：${rel}`);
      } else {
        byRel.set(rel, file);
      }
      if (!Number.isInteger(file.size) || file.size < 0) {
        addError(errors, id, `${field}.size`, "必须是非负整数");
      } else if (modelDirAbsolute) {
        const absolute = checkRelativePath({
          base: modelDirAbsolute,
          modelsRoot,
          modelsRootReal,
          rel,
          id,
          field: `${field}.rel`,
          errors,
        });
        if (absolute) {
          verifyStoredSize({ absolute, rel, size: file.size, id, field: `${field}.size`, errors });
        }
      }
    }
    if (!isNonEmptyString(file.url)) {
      addError(errors, id, `${field}.url`, "必须是非空字符串");
    } else if (isNonEmptyString(dir) && rel && file.url !== `models/${dir}/${rel}`) {
      addError(errors, id, `${field}.url`, `必须等于 models/${dir}/${rel}，实际为 ${file.url}`);
    }
  });
  return byRel;
}

function checkHtml({ value, id, dir, repoRoot, modelsRoot, modelsRootReal, fileRels, errors }) {
  if (value === undefined) return;
  if (!Array.isArray(value)) {
    addError(errors, id, "html", "必须是数组");
    return;
  }
  value.forEach((item, index) => {
    const field = `html[${index}]`;
    if (!isObject(item)) {
      addError(errors, id, field, "必须是对象");
      return;
    }
    if (!isNonEmptyString(item.rel)) {
      addError(errors, id, `${field}.rel`, "必须是非空字符串");
    } else if (isNonEmptyString(dir)) {
      const prefix = `models/${dir}/`;
      if (!item.rel.startsWith(prefix)) {
        addError(errors, id, `${field}.rel`, `必须以 ${prefix} 开头：${item.rel}`);
      } else {
        const fileRel = item.rel.slice(prefix.length);
        if (fileRels) {
          const file = fileRels.get(fileRel);
          if (!file) {
            addError(errors, id, `${field}.rel`, `不在 files[] 中：${item.rel}`);
          } else if (Number.isInteger(item.size) && item.size !== file.size) {
            addError(errors, id, `${field}.size`, `与 files[] 不一致：${item.size} ≠ ${file.size}`);
          }
        } else {
          checkRelativePath({
            base: repoRoot,
            modelsRoot,
            modelsRootReal,
            rel: item.rel,
            id,
            field: `${field}.rel`,
            errors,
          });
        }
      }
    }
    if (!Number.isInteger(item.size) || item.size < 0) {
      addError(errors, id, `${field}.size`, "必须是非负整数");
    }
    if (item.title !== undefined && typeof item.title !== "string") {
      addError(errors, id, `${field}.title`, "必须是字符串");
    }
  });
}

function checkDownloadGroups({ value, id, downloads, fileRels, errors }) {
  if (value === undefined) return;
  if (!Array.isArray(value)) {
    addError(errors, id, "downloadGroups", "必须是数组");
    return;
  }
  const candidates = Array.isArray(downloads) ? downloads : fileRels ? [...fileRels.keys()] : null;
  value.forEach((group, index) => {
    const field = `downloadGroups[${index}]`;
    if (!isObject(group)) {
      addError(errors, id, field, "必须是对象");
      return;
    }
    if (!isNonEmptyString(group.label)) {
      addError(errors, id, `${field}.label`, "必须是非空字符串");
    }
    if (!isNonEmptyString(group.prefix)) {
      addError(errors, id, `${field}.prefix`, "必须是非空字符串");
    } else if (candidates && !candidates.some((rel) => typeof rel === "string" && rel.startsWith(group.prefix))) {
      addError(errors, id, `${field}.prefix`, `没有匹配的下载文件：${group.prefix}`);
    }
    if (group.note !== undefined && typeof group.note !== "string") {
      addError(errors, id, `${field}.note`, "必须是字符串");
    }
  });
}

function checkMetaSync({ entry, meta, id, dir, errors }) {
  for (const field of ["title", "category", "status", "cls", "summary", "downloads", "gallery", "downloadGroups", "release"]) {
    const indexed = has(entry, field) ? entry[field] : null;
    const source = has(meta, field) ? meta[field] : null;
    if (JSON.stringify(indexed) !== JSON.stringify(source)) {
      addError(errors, id, `MODEL.json#${field}`, `与 models.json 不一致：${JSON.stringify(source)}`);
    }
  }
  const indexedCover = has(entry, "cover") ? entry.cover : null;
  const sourceCover = typeof meta.cover === "string" && isNonEmptyString(dir) ? `${dir}/${meta.cover}` : has(meta, "cover") ? meta.cover : null;
  if (JSON.stringify(indexedCover) !== JSON.stringify(sourceCover)) {
    addError(errors, id, "MODEL.json#cover", `与 models.json 不一致：${JSON.stringify(sourceCover)}`);
  }
}

/**
 * 校验模型元数据。
 * @param {{root?: string, entries?: unknown[]}} options
 *   entries 省略时读取 <root>/models.json；build-site 可传入即将生成的条目复用同一逻辑。
 */
export function validateModels({ root = DEFAULT_ROOT, entries } = {}) {
  const repoRoot = path.resolve(root);
  const modelsRoot = path.join(repoRoot, "models");
  let modelsRootReal = modelsRoot;
  try {
    modelsRootReal = fs.realpathSync(modelsRoot);
  } catch {
    // models/ 不存在时由每条目的 dir 校验报错。
  }
  const modelsJsonPath = path.join(repoRoot, "models.json");
  const errors = [];
  const warnings = [];
  const fromModelsJson = entries === undefined;

  let list = entries;
  if (list === undefined) {
    let raw;
    try {
      raw = fs.readFileSync(modelsJsonPath, "utf8");
    } catch {
      addError(errors, "models.json", "file", `无法读取：${modelsJsonPath}`);
      return { ok: false, checked: 0, modelsJson: modelsJsonPath, modelsDir: modelsRoot, errors, warnings };
    }
    try {
      list = JSON.parse(raw);
    } catch (error) {
      addError(errors, "models.json", "file", `JSON 解析失败：${error.message}`);
      return { ok: false, checked: 0, modelsJson: modelsJsonPath, modelsDir: modelsRoot, errors, warnings };
    }
  }

  if (!Array.isArray(list)) {
    addError(errors, "models.json", "root", "顶层必须是模型数组");
    return { ok: false, checked: 0, modelsJson: modelsJsonPath, modelsDir: modelsRoot, errors, warnings };
  }

  const idOwners = new Map();
  const dirOwners = new Map();

  list.forEach((entry, index) => {
    const fallbackId = `#${index + 1}`;
    if (!isObject(entry)) {
      addError(errors, fallbackId, "entry", "必须是对象");
      return;
    }

    const id = isNonEmptyString(entry.id) ? entry.id : fallbackId;

    for (const field of REQUIRED_FIELDS) {
      if (!has(entry, field)) {
        addError(errors, id, field, "必填字段缺失");
      }
    }

    if (has(entry, "id")) {
      if (!isNonEmptyString(entry.id)) {
        addError(errors, id, "id", "必须是非空字符串");
      } else if (idOwners.has(entry.id)) {
        addError(errors, id, "id", `重复：与第 ${idOwners.get(entry.id) + 1} 条相同`);
      } else {
        idOwners.set(entry.id, index);
      }
    }

    for (const field of ["title", "category"]) {
      if (has(entry, field) && !isNonEmptyString(entry[field])) {
        addError(errors, id, field, "必须是非空字符串");
      }
    }

    // 现有 mark-variants 条目以 null 表示“作者未写”；字段存在即视为已声明。
    if (has(entry, "summary") && entry.summary !== null && typeof entry.summary !== "string") {
      addError(errors, id, "summary", "必须是字符串或 null");
    }

    if (has(entry, "cls") && !ALLOWED_CLS.has(entry.cls)) {
      addError(errors, id, "cls", `只能是 ${[...ALLOWED_CLS].join(" / ")}，实际为 ${JSON.stringify(entry.cls)}`);
    }

    if (has(entry, "status") && !ALLOWED_STATUS.has(entry.status)) {
      addError(errors, id, "status", `不在允许集合 ${[...ALLOWED_STATUS].join(" / ")} 内，实际为 ${JSON.stringify(entry.status)}`);
    }

    checkOptionalViewerVersion({ value: entry.viewerVersion, id, field: "viewerVersion", errors });

    let modelDir = null;
    let modelDirAbsolute = null;
    if (has(entry, "dir")) {
      if (!isNonEmptyString(entry.dir)) {
        addError(errors, id, "dir", "必须是非空字符串");
      } else if (entry.dir.includes("/") || entry.dir.includes("\\") || entry.dir === "." || entry.dir === "..") {
        addError(errors, id, "dir", `必须是 models/ 下的单层目录名：${entry.dir}`);
      } else if (dirOwners.has(entry.dir)) {
        addError(errors, id, "dir", `重复：与第 ${dirOwners.get(entry.dir) + 1} 条相同`);
      } else {
        dirOwners.set(entry.dir, index);
        modelDir = entry.dir;
        const dirEntry = exactChild(modelsRoot, modelDir);
        if (!dirEntry) {
          addError(errors, id, "dir", `目录不存在（大小写敏感）：models/${modelDir}`);
        } else if (!dirEntry.isDirectory()) {
          addError(errors, id, "dir", `不是目录：models/${modelDir}`);
        } else {
          modelDirAbsolute = path.join(modelsRoot, modelDir);
          const modelJsonEntry = exactChild(modelDirAbsolute, "MODEL.json");
          if (!modelJsonEntry) {
            addError(errors, id, "dir", `目录缺少 MODEL.json：models/${modelDir}`);
          } else if (!modelJsonEntry.isFile()) {
            addError(errors, id, "dir", `MODEL.json 不是普通文件：models/${modelDir}/MODEL.json`);
          } else {
            const modelJsonPath = path.join(modelDirAbsolute, "MODEL.json");
            let meta;
            try {
              meta = JSON.parse(fs.readFileSync(modelJsonPath, "utf8"));
            } catch (error) {
              addError(errors, id, "MODEL.json", `无法解析：${error.message}`);
            }
            if (meta !== undefined) {
              if (!isObject(meta)) {
                addError(errors, id, "MODEL.json", "顶层必须是对象");
              } else {
                if (has(meta, "id") && meta.id !== entry.id) {
                  addError(errors, id, "MODEL.json#id", `与 models.json 不一致：${JSON.stringify(meta.id)}`);
                }
                checkOptionalViewerVersion({ value: meta.viewerVersion, id, field: "MODEL.json#viewerVersion", errors });
                if (has(entry, "viewerVersion") && has(meta, "viewerVersion") && entry.viewerVersion !== meta.viewerVersion) {
                  addError(errors, id, "viewerVersion", `与 MODEL.json 不一致：${JSON.stringify(entry.viewerVersion)} ≠ ${JSON.stringify(meta.viewerVersion)}`);
                }
                checkMetaSync({ entry, meta, id, dir: modelDir, errors });
              }
            }
          }
        }
      }
    }

    // files/bytes 由 build-site 生成；models.json 必须带，调用方传入的 entries 可省略。
    let filesByRel = null;
    if (has(entry, "files")) {
      filesByRel = checkFiles({
        value: entry.files,
        id,
        dir: modelDir,
        modelDirAbsolute,
        modelsRoot,
        modelsRootReal,
        errors,
      });
    } else if (fromModelsJson) {
      addError(errors, id, "files", "缺少 files 数组（models.json 应由 build-site 生成）");
    }

    if (has(entry, "bytes")) {
      if (!Number.isInteger(entry.bytes) || entry.bytes < 0) {
        addError(errors, id, "bytes", "必须是非负整数");
      } else if (filesByRel) {
        let sum = 0;
        let sizesOk = true;
        for (const file of filesByRel.values()) {
          if (!Number.isInteger(file.size) || file.size < 0) {
            sizesOk = false;
            break;
          }
          sum += file.size;
        }
        if (sizesOk && entry.bytes !== sum) {
          addError(errors, id, "bytes", `与 files[].size 合计不一致：${entry.bytes} ≠ ${sum}`);
        }
      }
    } else if (fromModelsJson) {
      addError(errors, id, "bytes", "缺少 bytes 字段（models.json 应由 build-site 生成）");
    }

    const coverIsPath = typeof entry.cover === "string";
    if (has(entry, "cover") && entry.cover !== null && entry.cover !== undefined && !coverIsPath) {
      addError(errors, id, "cover", "必须是字符串、null 或省略");
    }
    if (coverIsPath) {
      if (isNonEmptyString(entry.dir)) {
        const prefix = `${entry.dir}/`;
        if (!entry.cover.startsWith(prefix)) {
          addError(errors, id, "cover", `必须位于 models/${entry.dir}/ 下：${entry.cover}`);
        } else if (filesByRel && !filesByRel.has(entry.cover.slice(prefix.length))) {
          addError(errors, id, "cover", `不在 files[] 中（可能未跟踪或索引过期）：${entry.cover}`);
        }
      }
      const absolute = checkRelativePath({
        base: modelsRoot,
        modelsRoot,
        modelsRootReal,
        rel: entry.cover,
        id,
        field: "cover",
        errors,
      });
      if (absolute) checkPreviewImage({ absolute, rel: entry.cover, id, field: "cover", errors, requireImage: true });
    }

    if (modelDirAbsolute) {
      checkPathList({
        value: entry.gallery,
        field: "gallery",
        base: modelDirAbsolute,
        modelsRoot,
        modelsRootReal,
        id,
        errors,
        checkImage: true,
        fileRels: filesByRel,
      });
      checkPathList({
        value: entry.downloads,
        field: "downloads",
        base: modelDirAbsolute,
        modelsRoot,
        modelsRootReal,
        id,
        errors,
        checkImage: false,
        fileRels: filesByRel,
      });
    } else {
      for (const field of ["gallery", "downloads"]) {
        if (has(entry, field) && !Array.isArray(entry[field])) {
          addError(errors, id, field, "必须是数组");
        }
      }
    }

    checkHtml({
      value: entry.html,
      id,
      dir: modelDir,
      repoRoot,
      modelsRoot,
      modelsRootReal,
      fileRels: filesByRel,
      errors,
    });
    checkDownloadGroups({
      value: entry.downloadGroups,
      id,
      downloads: entry.downloads,
      fileRels: filesByRel,
      errors,
    });
  });

  // models.json 是索引；models/ 下有 MODEL.json 的目录必须都在索引里。
  if (fromModelsJson) {
    for (const dirEntry of readDir(modelsRoot) ?? []) {
      if (!dirEntry.isDirectory()) continue;
      const dirPath = path.join(modelsRoot, dirEntry.name);
      if (!exactChild(dirPath, "MODEL.json")) continue;
      if (!dirOwners.has(dirEntry.name)) {
        addError(errors, dirEntry.name, "models.json", `目录 models/${dirEntry.name} 含 MODEL.json，但未出现在索引中（请重建）`);
      }
    }
  }

  return {
    ok: errors.length === 0,
    checked: list.length,
    modelsJson: modelsJsonPath,
    modelsDir: modelsRoot,
    errors,
    warnings,
  };
}

export function formatError(error) {
  return `✗ ${error.id}: ${error.field} -> ${error.problem}`;
}

export function formatValidation(result) {
  return result.ok
    ? `✓ ${result.checked} 个模型全部通过`
    : result.errors.map(formatError).join("\n");
}

function parseArgs(argv) {
  let json = false;
  let root = DEFAULT_ROOT;
  for (let index = 0; index < argv.length; index += 1) {
    const arg = argv[index];
    if (arg === "--json") {
      json = true;
    } else if (arg === "--root") {
      const value = argv[index + 1];
      if (!value) throw new Error("--root 需要一个目录参数");
      root = path.resolve(value);
      index += 1;
    } else {
      throw new Error(`未知参数：${arg}`);
    }
  }
  return { json, root };
}

function main() {
  let options;
  try {
    options = parseArgs(process.argv.slice(2));
  } catch (error) {
    console.error(error.message);
    console.error("用法：node tools/validate-models.mjs [--json] [--root <仓库目录>]");
    process.exit(2);
  }

  const result = validateModels({ root: options.root });
  if (options.json) {
    process.stdout.write(`${JSON.stringify(result, null, 2)}\n`);
  } else if (result.ok) {
    console.log(formatValidation(result));
  } else {
    console.error(formatValidation(result));
  }
  process.exit(result.ok ? 0 : 1);
}

const invokedPath = process.argv[1];
if (invokedPath) {
  try {
    if (fs.realpathSync(invokedPath) === fs.realpathSync(SELF)) main();
  } catch {
    // 路径不存在时不是本模块的直接调用，保持可导入。
  }
}
