#!/usr/bin/env node
'use strict';

const fs = require('fs');
const path = require('path');

const USAGE = `Usage: node validate-chapter-archive.js [--check|--accept] [--json] <book-root> <chapter-or-archive-path>

Validate or accept a chapter archive JSON against chapter-archive-contract.md.

Modes:
  --check   Validate only (default). Exit 1 on rejected rules, 0 on accepted.
  --accept  Same validation; if pass, write meta.status=accepted and meta.archived_at.

Arguments:
  book-root              Book directory (contains 大纲/, 正文/, 追踪/)
  chapter-or-archive     Chapter number (e.g. 12) or path to .archive.json

Exit codes:
  0  accepted (warnings may still print to stderr)
  1  rejected
  2  usage / read error`;

const REQUIRED_STRING_PATHS = [
  'sources.outline',
  'sources.prose',
];

const REQUIRED_TOP = ['meta', 'sources', 'fulfillment', 'facts', 'review'];

function die(message, code = 2) {
  console.error(message);
  console.error(USAGE.trimEnd());
  process.exit(code);
}

function get(obj, dotted) {
  return dotted.split('.').reduce((acc, key) => (acc == null ? acc : acc[key]), obj);
}

function isNonEmptyString(v) {
  return typeof v === 'string';
}

function isStringArray(v) {
  return Array.isArray(v) && v.every((item) => typeof item === 'string');
}

function resolveArchivePath(bookRoot, arg) {
  const trimmed = String(arg).trim();
  if (/\.archive\.json$/i.test(trimmed) || trimmed.endsWith('.json')) {
    return path.resolve(bookRoot, trimmed);
  }
  const num = parseInt(trimmed, 10);
  if (!Number.isFinite(num) || num < 1) {
    die(`Invalid chapter number: ${arg}`);
  }
  const padded = String(num).padStart(3, '0');
  return path.join(path.resolve(bookRoot), '追踪', 'chapters', `chapter_${padded}.archive.json`);
}

function validateSchema(archive) {
  const errors = [];

  if (!archive || typeof archive !== 'object') {
    errors.push('root must be an object');
    return errors;
  }

  for (const key of REQUIRED_TOP) {
    if (!archive[key] || typeof archive[key] !== 'object') {
      errors.push(`missing or invalid top-level key: ${key}`);
    }
  }

  const chapter = get(archive, 'meta.chapter');
  if (!Number.isInteger(chapter) || chapter < 1) {
    errors.push('meta.chapter must be a positive integer');
  }

  if (!isNonEmptyString(get(archive, 'meta.title'))) {
    if (get(archive, 'meta.title') !== '') {
      errors.push('meta.title must be a string');
    }
  }

  for (const p of REQUIRED_STRING_PATHS) {
    if (!isNonEmptyString(get(archive, p))) {
      errors.push(`${p} must be a non-empty string`);
    }
  }

  const fulfillmentKeys = ['planned_nodes', 'covered_nodes', 'missed_nodes', 'extra_nodes'];
  for (const key of fulfillmentKeys) {
    const val = get(archive, `fulfillment.${key}`);
    if (!isStringArray(val)) {
      errors.push(`fulfillment.${key} must be a string array`);
    }
  }

  if (!isNonEmptyString(get(archive, 'facts.summary'))) {
    errors.push('facts.summary must be a non-empty string');
  }

  const verdict = get(archive, 'review.verdict');
  if (!isNonEmptyString(verdict)) {
    errors.push('review.verdict must be a non-empty string');
  }

  return errors;
}

function validateFiles(bookRoot, archive) {
  const errors = [];
  for (const rel of [get(archive, 'sources.outline'), get(archive, 'sources.prose')]) {
    if (!rel) continue;
    const full = path.join(bookRoot, rel.replace(/\\/g, '/'));
    if (!fs.existsSync(full)) {
      errors.push(`source file missing: ${rel}`);
    }
  }
  return errors;
}

function validateBusinessRules(archive) {
  const errors = [];
  const missed = get(archive, 'fulfillment.missed_nodes') || [];
  if (Array.isArray(missed) && missed.length > 0) {
    errors.push(`fulfillment.missed_nodes is non-empty (${missed.length}): ${missed.slice(0, 3).join('; ')}`);
  }
  return errors;
}

function collectWarnings(archive) {
  const warnings = [];
  const blocking = get(archive, 'review.blocking_count');
  const s1 = get(archive, 'review.s1_count');
  if (typeof blocking === 'number' && blocking > 0) {
    warnings.push(`review.blocking_count=${blocking} (accepted with WARN per mixed enforcement)`);
  }
  if (typeof s1 === 'number' && s1 > 0) {
    warnings.push(`review.s1_count=${s1} (accepted with WARN per mixed enforcement)`);
  }
  const summary = get(archive, 'review.issues_summary');
  if (Array.isArray(summary)) {
    for (const item of summary) {
      if (typeof item === 'string' && /^\[S[12]\]/i.test(item)) {
        warnings.push(item);
      }
    }
  }
  return warnings;
}

function runValidation(bookRoot, archivePath, options) {
  let raw;
  try {
    raw = fs.readFileSync(archivePath, 'utf8');
  } catch (error) {
    die(`${archivePath}: unable to read (${error.message})`);
  }

  let archive;
  try {
    archive = JSON.parse(raw);
  } catch (error) {
    die(`${archivePath}: invalid JSON (${error.message})`);
  }

  const schemaErrors = validateSchema(archive);
  const fileErrors = schemaErrors.length === 0 ? validateFiles(bookRoot, archive) : [];
  const businessErrors = schemaErrors.length === 0 ? validateBusinessRules(archive) : [];
  const allErrors = [...schemaErrors, ...fileErrors, ...businessErrors];
  const warnings = allErrors.length === 0 ? collectWarnings(archive) : [];
  const accepted = allErrors.length === 0;

  const result = {
    archive: archivePath,
    book_root: bookRoot,
    accepted,
    errors: allErrors,
    warnings,
    chapter: get(archive, 'meta.chapter'),
  };

  if (options.accept && accepted) {
    archive.meta.status = 'accepted';
    archive.meta.archived_at = new Date().toISOString();
    fs.mkdirSync(path.dirname(archivePath), { recursive: true });
    fs.writeFileSync(archivePath, `${JSON.stringify(archive, null, 2)}\n`, 'utf8');
    result.status_written = 'accepted';
  } else if (accepted) {
    result.status_written = null;
  }

  return result;
}

function main() {
  const args = process.argv.slice(2);
  let mode = 'check';
  let json = false;
  const positional = [];

  for (const arg of args) {
    if (arg === '--check') mode = 'check';
    else if (arg === '--accept') mode = 'accept';
    else if (arg === '--json') json = true;
    else if (arg === '-h' || arg === '--help') {
      process.stdout.write(`${USAGE}\n`);
      process.exit(0);
    } else if (arg.startsWith('-')) die(`Unknown option: ${arg}`);
    else positional.push(arg);
  }

  if (positional.length < 2) die('Expected: <book-root> <chapter-or-archive-path>');

  const bookRoot = path.resolve(positional[0]);
  const archivePath = resolveArchivePath(bookRoot, positional[1]);
  const result = runValidation(bookRoot, archivePath, { accept: mode === 'accept' });

  if (json) {
    process.stdout.write(`${JSON.stringify(result, null, 2)}\n`);
  } else {
    if (result.accepted) {
      console.log(`${archivePath}: ACCEPTED`);
      for (const w of result.warnings) {
        console.warn(`WARN: ${w}`);
      }
      if (result.status_written) {
        console.log(`Wrote meta.status=${result.status_written}`);
      }
    } else {
      console.error(`${archivePath}: REJECTED`);
      for (const e of result.errors) {
        console.error(`  - ${e}`);
      }
    }
  }

  process.exit(result.accepted ? 0 : 1);
}

main();
