#!/usr/bin/env python3
"""Lint CCS signal copy: spoken tone, no banned phrases, balanced spintax."""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

BANNED_PHRASES = [
    "quick call",
    "short call",
    "quick chat",
    "a few minutes",
    "right now",
    "at no cost",
    "i wrote the campaign",
    "we handle introductions",
    "your team just shows up",
]

OPENERS = ("hey", "hi", "hello")
EM_DASH = "\u2014"
EN_DASH = "\u2013"
FREE_WORD = re.compile(r"\bfree\b", re.IGNORECASE)
SPINTAX = re.compile(r"(?<!\{)\{([^{}]+)\}(?!\})")
QUESTION = re.compile(r"\?")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Verify CCS copy rules on a draft file.")
    parser.add_argument("--file", required=True, help="Markdown or text file with copy drafts.")
    parser.add_argument(
        "--allow-free",
        action="store_true",
        help="Allow the word 'free' only when the student approved a real free offer.",
    )
    return parser.parse_args()


def extract_copy_blocks(text: str) -> list[tuple[str, str]]:
    """Pull email-like blocks. Instructional rule lists are skipped."""
    blocks: list[tuple[str, str]] = []
    current_title = "file"
    buf: list[str] = []
    in_copy = False

    def flush() -> None:
        nonlocal buf, in_copy
        body = "\n".join(buf).strip()
        if body:
            blocks.append((current_title, body))
        buf = []
        in_copy = False

    for line in text.splitlines():
        stripped = line.strip()
        heading = stripped.lower()
        if stripped.startswith("#"):
            flush()
            current_title = stripped.lstrip("# ").strip()
            continue
        if heading in {"template:", "filled in:"} or heading.startswith("## play") or heading.startswith("## step"):
            flush()
            current_title = stripped
            in_copy = True
            continue
        if in_copy:
            if stripped.startswith("## ") or stripped.startswith("### "):
                flush()
                current_title = stripped
                continue
            buf.append(line)
            continue
        if stripped.startswith("{{firstName}}"):
            in_copy = True
            buf.append(line)
    flush()

    if blocks:
        return blocks
    return [("file", text)]


def lint_block(title: str, body: str, allow_free: bool) -> list[str]:
    errors: list[str] = []
    lower = body.lower()
    if EM_DASH in body or EN_DASH in body:
        errors.append(f"{title}: em dash or en dash found")
    for phrase in BANNED_PHRASES:
        if phrase in lower:
            errors.append(f"{title}: banned phrase '{phrase}'")
    if not allow_free and FREE_WORD.search(body):
        # Allow instructional mentions only when the block is clearly rules text.
        if "{{firstname}}" in lower or "congrats" in lower or "saw " in lower or "bump" in lower:
            errors.append(f"{title}: 'free' is banned unless the student approved a real free offer")
    first_line = next((ln.strip() for ln in body.splitlines() if ln.strip()), "")
    first_word = re.sub(r"[^A-Za-z]", "", first_line.split(" ")[0]).lower() if first_line else ""
    if first_word in OPENERS:
        errors.append(f"{title}: do not open with Hey, Hi, or Hello")
    questions = QUESTION.findall(body)
    if len(questions) > 1 and "bump" not in lower:
        errors.append(f"{title}: more than one question")
    if body.count("{") != body.count("}"):
        errors.append(f"{title}: unbalanced braces")
    for match in SPINTAX.finditer(body):
        inner = match.group(1)
        if "|" not in inner:
            continue
        if inner.startswith("{") or inner.endswith("}"):
            errors.append(f"{title}: nested or broken spintax")
    if "step 2" in title.lower() or body.strip() == "{{firstName}} - bump":
        if "{{firstName}} - bump" not in body and body.strip() not in {"{{firstName}} - bump", "Step 2"}:
            if "bump" in lower and "{{firstName}} - bump" not in body:
                errors.append(f"{title}: Step 2 must be '{{{{firstName}}}} - bump'")
    return errors


def main() -> int:
    args = parse_args()
    path = Path(args.file)
    if not path.exists():
        raise SystemExit(f"File not found: {path}")
    text = path.read_text(encoding="utf-8")
    blocks = extract_copy_blocks(text)
    errors: list[str] = []
    print(f"Linting {path} ({len(blocks)} copy block(s))")
    for title, body in blocks:
        # Skip pure instructional sections that list the banned phrases as rules.
        instructional = any(
            token in body.lower()
            for token in (
                "reject any variant",
                "no em dashes",
                "copy lint",
                "banned",
            )
        ) and "{{firstname}}" not in body.lower()
        if instructional:
            print(f"  skip instructional block: {title}")
            continue
        block_errors = lint_block(title, body, args.allow_free)
        if block_errors:
            errors.extend(block_errors)
            print(f"  FAIL {title}")
        else:
            print(f"  OK   {title}")

    # Whole-file em dash check on copy examples only already handled per block.
    if errors:
        print()
        print("Copy lint failed:")
        for err in errors:
            print(f"- {err}")
        return 1
    print()
    print("Copy lint passed.")
    print("Step 2 remains: {{firstName}} - bump")
    print("Sequencer uploads stay draft-only. NEVER activate. NEVER attach or touch inboxes.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
