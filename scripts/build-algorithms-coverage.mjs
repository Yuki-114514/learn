#!/usr/bin/env node

import fs from "node:fs";
import path from "node:path";
import process from "node:process";
import { createHash } from "node:crypto";

const args = new Map();
for (let index = 2; index < process.argv.length; index += 2) {
  args.set(process.argv[index], process.argv[index + 1]);
}

const sourceDir = args.get("--source-dir");
const repoRoot = args.get("--repo-root") ?? process.cwd();
if (!sourceDir) {
  throw new Error("usage: node scripts/build-algorithms-coverage.mjs --source-dir <dir> [--repo-root <dir>]");
}

const courseDir = path.join(repoRoot, "curriculum", "algorithms-princeton");
// coverage/ contains learner-authored progress and must never be a build output.
const outputDir = path.join(courseDir, "source-inventory");
fs.mkdirSync(outputDir, { recursive: true });
const generatedOn = new Date().toISOString();
const capturedOn = args.get("--captured-on") ?? null;
if (capturedOn !== null && !/^\d{4}-\d{2}-\d{2}$/.test(capturedOn)) {
  throw new Error("--captured-on must be YYYY-MM-DD");
}

const partDefinitions = [
  {
    id: "part1",
    sourceFile: "part1.md",
    sourceUrl: "https://www.coursera.org/learn/algorithms-part1",
    unitIds: [
      "alg-p1.m00",
      "alg-p1.m01",
      "alg-p1.m02",
      "alg-p1.m03",
      "alg-p1.m04",
      "alg-p1.m05",
      "alg-p1.m06",
      "alg-p1.m07",
      "alg-p1.m08",
      "alg-p1.m09",
      "alg-p1.m10",
      "alg-p1.m11",
      "alg-p1.m12",
    ],
  },
  {
    id: "part2",
    sourceFile: "part2.md",
    sourceUrl: "https://www.coursera.org/learn/algorithms-part2",
    unitIds: [
      "alg-p2.m00",
      "alg-p2.m01",
      "alg-p2.m02",
      "alg-p2.m03",
      "alg-p2.m04",
      "alg-p2.m05",
      "alg-p2.m06",
      "alg-p2.m07",
      "alg-p2.m08",
      "alg-p2.m09",
      "alg-p2.m10",
      "alg-p2.m11",
      "alg-p2.m12",
      "alg-p2.m13",
    ],
  },
];

const slideMappings = [
  ["00Intro", "alg-p1.m00"],
  ["00Intro", "alg-p2.m00"],
  ["15UnionFind", "alg-p1.m01"],
  ["14AnalysisOfAlgorithms", "alg-p1.m02"],
  ["13StacksAndQueues", "alg-p1.m03"],
  ["21ElementarySorts", "alg-p1.m04"],
  ["22Mergesort", "alg-p1.m05"],
  ["23Quicksort", "alg-p1.m06"],
  ["24PriorityQueues", "alg-p1.m07"],
  ["31ElementarySymbolTables", "alg-p1.m08"],
  ["32BinarySearchTrees", "alg-p1.m08"],
  ["33BalancedSearchTrees", "alg-p1.m09"],
  ["99GeometricSearch", "alg-p1.m10"],
  ["34HashTables", "alg-p1.m11"],
  ["35SearchingApplications", "alg-p1.m12"],
  ["41UndirectedGraphs", "alg-p2.m01"],
  ["42DirectedGraphs", "alg-p2.m02"],
  ["43MinimumSpanningTrees", "alg-p2.m03"],
  ["44ShortestPaths", "alg-p2.m04"],
  ["64MaxFlow", "alg-p2.m05"],
  ["51StringSorts", "alg-p2.m06"],
  ["52Tries", "alg-p2.m07"],
  ["53SubstringSearch", "alg-p2.m08"],
  ["54RegularExpressions", "alg-p2.m09"],
  ["55DataCompression", "alg-p2.m10"],
  ["65Reductions", "alg-p2.m11", 1, 39],
  ["99LinearProgramming", "alg-p2.m12"],
  ["65Reductions", "alg-p2.m13", 40, 56],
];

function normalize(text) {
  return text.replace(/\s+/g, " ").trim();
}

function markdownCell(text) {
  return normalize(text).replaceAll("|", "\\|");
}

function parseCoursePage(definition) {
  const sourcePath = path.join(sourceDir, definition.sourceFile);
  const lines = fs.readFileSync(sourcePath, "utf8").split(/\r?\n/);
  const modules = [];
  let insideModules = false;
  let currentModule;
  let currentSection = "";

  for (const line of lines) {
    if (/^## There are \d+ modules/.test(line)) {
      insideModules = true;
      continue;
    }
    if (!insideModules) continue;
    if (line === "### Instructors") break;

    if (line.startsWith("### ")) {
      currentModule = { name: line.slice(4).trim(), items: [] };
      modules.push(currentModule);
      currentSection = "";
      continue;
    }
    if (line.startsWith("##### ")) {
      currentSection = line.slice(6).trim();
      continue;
    }
    if (currentModule && currentSection && line.startsWith("*   ")) {
      const rawItem = line.slice(4).trim();
      const separator = rawItem.lastIndexOf("•");
      const title = separator >= 0 ? rawItem.slice(0, separator).trim() : rawItem;
      const duration = separator >= 0 ? rawItem.slice(separator + 1).trim() : "";
      const section = currentSection.toLowerCase();
      let type;
      let prefix;
      if (section.includes("programming assignment")) {
        type = "programming assignment";
        prefix = "p";
      } else if (section.includes("video")) {
        type = "video";
        prefix = "v";
      } else if (section.includes("reading")) {
        type = "reading";
        prefix = "r";
      } else {
        type = "assessment";
        prefix = "e";
      }
      currentModule.items.push({ title, duration, type, prefix });
    }
  }

  if (modules.length !== definition.unitIds.length) {
    throw new Error(
      `${definition.id}: expected ${definition.unitIds.length} modules, parsed ${modules.length}`,
    );
  }

  return modules.map((module, index) => {
    const counters = new Map();
    const moduleIsOptional = /\(optional\)/i.test(module.name);
    const items = module.items.map((item) => {
      const number = (counters.get(item.prefix) ?? 0) + 1;
      counters.set(item.prefix, number);
      return {
        ...item,
        id: `${definition.unitIds[index]}.${item.prefix}${String(number).padStart(2, "0")}`,
        requirement:
          moduleIsOptional || /\(optional\)/i.test(item.title) ? "optional" : "required",
      };
    });
    return {
      ...module,
      id: definition.unitIds[index],
      part: definition.id,
      sourceUrl: definition.sourceUrl,
      items,
    };
  });
}

function parseSlideDeck(baseName, unitId, fromPage, toPage) {
  const sourcePath = path.join(sourceDir, `${baseName}.txt`);
  if (!fs.existsSync(sourcePath)) {
    throw new Error(`missing extracted slide text: ${sourcePath}`);
  }

  const allPages = fs.readFileSync(sourcePath, "utf8").split("\f");
  if (allPages.at(-1)?.trim() === "") allPages.pop();
  const lastPage = toPage ?? allPages.length;
  const firstPage = fromPage ?? 1;
  if (lastPage > allPages.length) {
    throw new Error(`${baseName}: requested page ${lastPage}, only ${allPages.length} extracted`);
  }

  const pages = [];
  for (let pageNumber = firstPage; pageNumber <= lastPage; pageNumber += 1) {
    const pageText = allPages[pageNumber - 1];
    const title =
      pageText
        .split(/\r?\n/)
        .map((line) => normalize(line))
        .find(Boolean) ?? "[no text extracted]";
    if (!pageText.trim()) throw new Error(`${baseName}: empty extracted page ${pageNumber}`);
    pages.push({ pageNumber, title, sha256: createHash("sha256").update(pageText).digest("hex") });
  }

  return {
    baseName,
    unitId,
    firstPage,
    lastPage,
    totalDeckPages: allPages.length,
    sourceUrl: `https://algs4.cs.princeton.edu/lectures/keynote/${baseName}.pdf`,
    pages,
  };
}

const modules = partDefinitions.flatMap(parseCoursePage);
const modulesById = new Map(modules.map((module) => [module.id, module]));
const decks = slideMappings.map(([baseName, unitId, fromPage, toPage]) =>
  parseSlideDeck(baseName, unitId, fromPage, toPage),
);

for (const deck of decks) {
  const module = modulesById.get(deck.unitId);
  if (!module) throw new Error(`slide mapping references unknown module ${deck.unitId}`);
  module.decks ??= [];
  module.decks.push(deck);
}

for (const module of modules) {
  if (!module.decks?.length) {
    throw new Error(`module has no official slide mapping: ${module.id} ${module.name}`);
  }
}

const physicalDecks = new Map();
for (const deck of decks) physicalDecks.set(deck.baseName, deck.totalDeckPages);
const totalPhysicalSlidePages = [...physicalDecks.values()].reduce((sum, count) => sum + count, 0);
const totalMappedSlidePages = decks.reduce((sum, deck) => sum + deck.pages.length, 0);
const totalItems = modules.reduce((sum, module) => sum + module.items.length, 0);
const requiredItems = modules.reduce(
  (sum, module) => sum + module.items.filter((item) => item.requirement === "required").length,
  0,
);
const optionalItems = totalItems - requiredItems;

const indexLines = [
  "# Algorithms Source Inventory",
  "",
  "> Generated by `scripts/build-algorithms-coverage.mjs` from the official Coursera module pages and Princeton lecture PDFs.",
  `> Generated on ${generatedOn}; source captured on ${capturedOn ?? "unknown (not provided)"}. This is source inventory, not learner progress.`,
  "> Learner progress remains in ../coverage/. Item IDs and page mappings require reconciliation if the source changes.",
  "",
  "## Audit Totals",
  "",
  `- Official modules: ${modules.length} (${partDefinitions[0].unitIds.length} Part I + ${partDefinitions[1].unitIds.length} Part II)`,
  `- Official Coursera items: ${totalItems} (${requiredItems} required + ${optionalItems} optional)`,
  `- Official slide PDFs: ${physicalDecks.size}`,
  `- Physical slide pages extracted: ${totalPhysicalSlidePages}`,
  `- Module-mapped slide pages: ${totalMappedSlidePages} (shared introduction and split reductions are intentionally mapped by module)`,
  "- Empty extracted slide pages: 0",
  "",
  "## Module Inventory",
  "",
  "| Unit ID | Official module | Coursera items | Slide source units | Source audit |",
  "|---|---|---:|---:|---|",
];

for (const module of modules) {
  const slidePageCount = module.decks.reduce((sum, deck) => sum + deck.pages.length, 0);
  indexLines.push(
    `| [\`${module.id}\`](./${module.id}.md) | ${markdownCell(module.name)} | ${module.items.length} | ${slidePageCount} | indexed |`,
  );
}
fs.writeFileSync(path.join(outputDir, "index.md"), `${indexLines.join("\n")}\n`);

for (const module of modules) {
  const lines = [
    `# ${module.id} - ${module.name}`,
    "",
    "## Official Module Items",
    "",
    `Source: ${module.sourceUrl}`,
    "",
    "| Item ID | Type | Requirement | Official item | Duration |",
    "|---|---|---|---|---|",
  ];

  for (const item of module.items) {
    lines.push(
      `| \`${item.id}\` | ${item.type} | ${item.requirement} | ${markdownCell(item.title)} | ${markdownCell(item.duration || "-")} |`,
    );
  }

  lines.push(
    "",
    `Official item reconciliation: ${module.items.length} parsed, ${module.items.length} registered.`,
    "",
    "## Official Slide Source Units",
    "",
    "Every listed PDF page is an auditable source unit. Reconcile changes with ../coverage/ before changing any learner state.",
    "",
  );

  for (const deck of module.decks) {
    lines.push(
      `### ${deck.baseName}.pdf`,
      "",
      `Source: ${deck.sourceUrl}`,
      "",
      `Mapped pages: ${deck.firstPage}-${deck.lastPage} of ${deck.totalDeckPages}.`,
      "",
      "| Page | Extracted slide title |",
      "|---:|---|",
    );
    for (const page of deck.pages) {
      lines.push(
        `| ${page.pageNumber} | ${markdownCell(page.title)} |`,
      );
    }
    lines.push("");
  }

  fs.writeFileSync(path.join(outputDir, `${module.id}.md`), lines.join("\n"));
}

const audit = {
  generated_on: generatedOn,
  source_captured_on: capturedOn,
  sources: partDefinitions.map(({ id, sourceUrl }) => ({ id, url: sourceUrl })),
  validations: {
    modules_expected: 27,
    modules_registered: modules.length,
    coursera_items_registered: totalItems,
    required_items: requiredItems,
    optional_items: optionalItems,
    slide_pdfs: physicalDecks.size,
    physical_slide_pages: totalPhysicalSlidePages,
    module_mapped_slide_pages: totalMappedSlidePages,
    empty_extracted_slide_pages: 0,
    all_modules_have_slide_sources: modules.every((module) => module.decks?.length),
  },
  modules: modules.map((module) => ({
    id: module.id,
    name: module.name,
    official_items: module.items.length,
    slide_source_pages: module.decks.reduce((sum, deck) => sum + deck.pages.length, 0),
  })),
};
const sourceFiles = [...new Set([...partDefinitions.map((part) => part.sourceFile),
  ...decks.map((deck) => `${deck.baseName}.txt`)])].sort();
const hashes = Object.fromEntries(sourceFiles.map((name) => [name,
  createHash("sha256").update(fs.readFileSync(path.join(sourceDir, name))).digest("hex")]));
const inventoryPath = path.join(outputDir, "inventory.json");
const previous = fs.existsSync(inventoryPath) ? fs.readFileSync(inventoryPath) : null;
const previousInventory = previous ? JSON.parse(previous) : null;
if (previous) {
  const historyDir = path.join(outputDir, "history");
  fs.mkdirSync(historyDir, { recursive: true });
  const hash = createHash("sha256").update(previous).digest("hex");
  fs.writeFileSync(path.join(historyDir, `${hash}.json`), previous);
}
const inventory = { generated_on: generatedOn, source_captured_on: capturedOn,
  input_sha256: hashes, modules };
function identities(source) {
  const result = new Map();
  for (const module of source?.modules ?? []) {
    result.set(module.id, module.name);
    for (const item of module.items) {
      result.set(item.id, `${item.type}: ${item.title} (${item.requirement})`);
    }
    for (const deck of module.decks) {
      for (const page of deck.pages) {
        // Page hashes may be absent in the imported historical index.
        result.set(`${module.id}/${deck.baseName}/p${page.pageNumber}`, page.title);
      }
    }
  }
  return result;
}
const before = identities(previousInventory);
const after = identities(inventory);
const changes = [...new Set([...before.keys(), ...after.keys()])]
  .filter((id) => before.get(id) !== after.get(id))
  .map((id) => ({ id, before: before.get(id) ?? null, after: after.get(id) ?? null }));
const inputsChanged = previousInventory && JSON.stringify(previousInventory.input_sha256) !== JSON.stringify(hashes);
fs.writeFileSync(path.join(outputDir, "CHANGES.json"), `${JSON.stringify({
  requires_reconciliation: !previousInventory || changes.length > 0 || Boolean(inputsChanged),
  reason: "Review identities and source content before mapping any new source to learner progress. No learning state was written.",
  identity_changes: changes,
  input_hashes_changed: Boolean(inputsChanged),
}, null, 2)}\n`);
fs.writeFileSync(inventoryPath, `${JSON.stringify(inventory, null, 2)}\n`);
fs.writeFileSync(path.join(outputDir, "AUDIT.json"), `${JSON.stringify(audit, null, 2)}\n`);

console.log(
  JSON.stringify(
    {
      modules: modules.length,
      officialItems: totalItems,
      requiredItems,
      optionalItems,
      slidePdfs: physicalDecks.size,
      physicalSlidePages: totalPhysicalSlidePages,
      moduleMappedSlidePages: totalMappedSlidePages,
      outputDir,
    },
    null,
    2,
  ),
);
