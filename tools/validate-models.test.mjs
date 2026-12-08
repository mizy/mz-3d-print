// tools/validate-models.mjs 的最小自测。
// 用法：node --test tools/validate-models.test.mjs
//
// 所有 fixture 都在 os.tmpdir() 下新建，测试结束即删除；
// 不读取、不写入仓库的 models/ 与 models.json，可重复运行。

import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

import { validateModels } from "./validate-models.mjs";

const SELF = fileURLToPath(import.meta.url);
const VALIDATOR = path.join(path.dirname(SELF), "validate-models.mjs");
const REPO_ROOT = path.resolve(path.dirname(SELF), "..");

const PNG_BYTES = Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a, 0x00, 0x00, 0x00, 0x00]);
const STL_BYTES = Buffer.from("solid sample\nendsolid sample\n", "utf8");

// 在临时目录里生成一个最小但完整的仓库形状：
// <root>/models.json + <root>/models/<dir>/{MODEL.json,cover.png,Model/part.stl}
function writeFixture(root, { mutateEntry, mutateMeta } = {}) {
  const dir = "sample-model";
  const modelDir = path.join(root, "models", dir);
  fs.mkdirSync(path.join(modelDir, "Model"), { recursive: true });
  fs.writeFileSync(path.join(modelDir, "cover.png"), PNG_BYTES);
  fs.writeFileSync(path.join(modelDir, "Model", "part.stl"), STL_BYTES);

  const entry = {
    id: "sample-001",
    title: "样例模型",
    category: "测试 / 样例",
    status: "design",
    cls: "original",
    summary: "自测用最小条目。",
    dir,
    cover: `${dir}/cover.png`,
    downloads: ["Model/part.stl"],
    gallery: ["cover.png"],
    downloadGroups: [{ prefix: "Model/", label: "样例 · STL", note: "自测" }],
    files: [
      { rel: "cover.png", size: PNG_BYTES.length, url: `models/${dir}/cover.png` },
      { rel: "Model/part.stl", size: STL_BYTES.length, url: `models/${dir}/Model/part.stl` },
    ],
    bytes: PNG_BYTES.length + STL_BYTES.length,
    html: [{ rel: `models/${dir}/Model/part.stl`, size: STL_BYTES.length, title: "part" }],
  };
  const meta = {
    id: "sample-001",
    title: "样例模型",
    category: "测试 / 样例",
    status: "design",
    cls: "original",
    summary: "自测用最小条目。",
    cover: "cover.png",
    downloads: ["Model/part.stl"],
    gallery: ["cover.png"],
    downloadGroups: [{ prefix: "Model/", label: "样例 · STL", note: "自测" }],
  };

  mutateEntry?.(entry);
  mutateMeta?.(meta);

  fs.writeFileSync(path.join(root, "models.json"), `${JSON.stringify([entry], null, 2)}\n`);
  fs.writeFileSync(path.join(modelDir, "MODEL.json"), `${JSON.stringify(meta, null, 2)}\n`);
  return { dir, modelDir, entry, meta };
}

// 每个用例独立临时目录 + 必定清理；同时保证 fixture 不在仓库内。
function withFixture(options, run) {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), "validate-models-test-"));
  assert.ok(
    path.relative(REPO_ROOT, root).startsWith(".."),
    `fixture 不应落在仓库内：${root}`,
  );
  try {
    writeFixture(root, options);
    return run(root);
  } finally {
    fs.rmSync(root, { recursive: true, force: true });
  }
}

function fieldsOf(result) {
  return result.errors.map((error) => error.field);
}

test("合法条目通过", () => {
  withFixture({}, (root) => {
    const result = validateModels({ root });
    assert.equal(result.ok, true, JSON.stringify(result.errors));
    assert.equal(result.checked, 1);
    assert.deepEqual(result.errors, []);
  });
});

test("缺字段失败：title 缺失", () => {
  withFixture(
    {
      mutateEntry: (entry) => delete entry.title,
      mutateMeta: (meta) => delete meta.title,
    },
    (root) => {
      const result = validateModels({ root });
      assert.equal(result.ok, false);
      assert.ok(
        result.errors.some((error) => error.field === "title" && error.problem.includes("必填")),
        JSON.stringify(result.errors),
      );
    },
  );
});

test("非法枚举失败：cls 不在允许集合", () => {
  withFixture(
    {
      mutateEntry: (entry) => {
        entry.cls = "unknown";
      },
      mutateMeta: (meta) => {
        meta.cls = "unknown";
      },
    },
    (root) => {
      const result = validateModels({ root });
      assert.equal(result.ok, false);
      assert.ok(fieldsOf(result).includes("cls"), JSON.stringify(result.errors));
    },
  );
});

test("坏 SemVer 失败：viewerVersion", () => {
  withFixture(
    {
      mutateEntry: (entry) => {
        entry.viewerVersion = "v1.2";
      },
      mutateMeta: (meta) => {
        meta.viewerVersion = "v1.2";
      },
    },
    (root) => {
      const result = validateModels({ root });
      assert.equal(result.ok, false);
      assert.ok(fieldsOf(result).includes("viewerVersion"), JSON.stringify(result.errors));
    },
  );
});

test("缺文件失败：cover 指向的文件被删除", () => {
  withFixture({}, (root) => {
    fs.rmSync(path.join(root, "models", "sample-model", "cover.png"));
    const result = validateModels({ root });
    assert.equal(result.ok, false);
    assert.ok(
      result.errors.some((error) => error.field === "cover" && error.problem.includes("文件不存在")),
      JSON.stringify(result.errors),
    );
  });
});

test("CLI 退出码：合法返回 0，缺字段返回 1", () => {
  const runCli = (root) =>
    spawnSync(process.execPath, [VALIDATOR, "--root", root, "--json"], {
      encoding: "utf8",
    });

  withFixture({}, (root) => {
    const ok = runCli(root);
    assert.equal(ok.status, 0, ok.stderr);
    assert.equal(JSON.parse(ok.stdout).ok, true);
  });

  withFixture(
    {
      mutateEntry: (entry) => delete entry.title,
      mutateMeta: (meta) => delete meta.title,
    },
    (root) => {
      const bad = runCli(root);
      assert.equal(bad.status, 1, bad.stderr);
      assert.equal(JSON.parse(bad.stdout).ok, false);
    },
  );
});

test("自测不污染仓库：仓库 models.json 与 models/ 未被写入", () => {
  const modelsJson = path.join(REPO_ROOT, "models.json");
  const modelsDir = path.join(REPO_ROOT, "models");
  const beforeJson = fs.readFileSync(modelsJson, "utf8");
  const beforeDirMtime = fs.statSync(modelsDir).mtimeMs;

  withFixture({}, (root) => {
    validateModels({ root });
  });

  assert.equal(fs.readFileSync(modelsJson, "utf8"), beforeJson);
  assert.equal(fs.statSync(modelsDir).mtimeMs, beforeDirMtime);
});
