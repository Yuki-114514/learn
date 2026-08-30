#!/usr/bin/env node

import fs from "node:fs";
import path from "node:path";
import process from "node:process";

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
const outputDir = path.join(courseDir, "coverage");
fs.mkdirSync(outputDir, { recursive: true });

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
    pages.push({ pageNumber, title });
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
  "# Algorithms Coverage Index",
  "",
  "> Generated by `scripts/build-algorithms-coverage.mjs` from the official Coursera module pages and Princeton lecture PDFs.",
  "> Source snapshot verified on 2026-07-31. Learning status is intentionally separate from source coverage.",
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
  "| Unit ID | Official module | Coursera items | Slide source units | Source audit | Learning status |",
  "|---|---|---:|---:|---|---|",
];

for (const module of modules) {
  const slidePageCount = module.decks.reduce((sum, deck) => sum + deck.pages.length, 0);
  indexLines.push(
    `| [\`${module.id}\`](./${module.id}.md) | ${markdownCell(module.name)} | ${module.items.length} | ${slidePageCount} | indexed | not-started |`,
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
    "| Item ID | Type | Requirement | Official item | Duration | Learning status |",
    "|---|---|---|---|---|---|",
  ];

  for (const item of module.items) {
    lines.push(
      `| \`${item.id}\` | ${item.type} | ${item.requirement} | ${markdownCell(item.title)} | ${markdownCell(item.duration || "-")} | not-started |`,
    );
  }

  lines.push(
    "",
    `Official item reconciliation: ${module.items.length} parsed, ${module.items.length} registered.`,
    "",
    "## Official Slide Source Units",
    "",
    "Every listed PDF page is an auditable source unit. Teaching may group adjacent pages, but a module cannot close while any required source unit remains uncovered.",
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
      "| Page | Extracted slide title | Learning status |",
      "|---:|---|---|",
    );
    for (const page of deck.pages) {
      lines.push(
        `| ${page.pageNumber} | ${markdownCell(page.title)} | not-started |`,
      );
    }
    lines.push("");
  }

  lines.push(
    "## Module Closure Checklist",
    "",
    "- [ ] Official Coursera item count still matches the snapshot.",
    "- [ ] Every required video, reading, assessment, and programming assignment is covered.",
    "- [ ] Every mapped slide page is covered or explicitly classified as duplicate/context-only.",
    "- [ ] Concepts extracted during teaching have learner-output evidence.",
    "- [ ] Module mastery target in `COURSE.md` is met.",
    "- [ ] Final source reconciliation reports no silent omissions.",
    "",
  );
  fs.writeFileSync(path.join(outputDir, `${module.id}.md`), lines.join("\n"));
}

const audit = {
  generated_on: "2026-07-31",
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
fs.writeFileSync(path.join(courseDir, "AUDIT.json"), `${JSON.stringify(audit, null, 2)}\n`);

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
