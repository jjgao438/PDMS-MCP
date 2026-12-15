# -*- coding: utf-8 -*-
"""Search the bundled AVEVA knowledge base (references/*.md)."""
from __future__ import annotations

import os
import re
from pathlib import Path

from config import Config


class Knowledge:
    def __init__(self, cfg: Config):
        roots = getattr(cfg, "knowledge_roots", None)
        if roots is None:
            roots = [cfg.knowledge_dir] if cfg.knowledge_dir else []
        self.roots: list[str] = []
        self._files: list[Path] = []
        seen: set[str] = set()
        for root in roots:
            path = Path(root)
            if not path.is_dir():
                continue
            self.roots.append(str(path))
            for p in sorted(path.rglob("*.md")):
                key = os.path.normcase(str(p.resolve()))
                if key in seen:
                    continue
                seen.add(key)
                self._files.append(p)
        self.root = self.roots[0] if self.roots else cfg.knowledge_dir
        self._workspace = os.path.normcase(
            str(Path(__file__).resolve().parents[1] / "knowledge")) + os.sep
        # mtime/size-keyed cache: the reference corpus is ~1 MB / ~50 files;
        # re-reading and re-lowercasing it on every query dominated the search.
        self._cache: dict[str, tuple[int, int, list[str], list[str]]] = {}

    def _load(self, path: Path):
        try:
            st = path.stat()
        except OSError:
            return None
        key = str(path)
        cached = self._cache.get(key)
        if cached and cached[0] == st.st_mtime_ns and cached[1] == st.st_size:
            return cached[2], cached[3]
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            return None
        lines = text.splitlines()
        lower = [line.lower() for line in lines]
        self._cache[key] = (st.st_mtime_ns, st.st_size, lines, lower)
        return lines, lower

    def _rescan(self) -> None:
        """Re-scan the knowledge roots for *.md files.

        The scan is cheap (two small directories) and lets documents dropped
        into the corpus become searchable immediately, without restarting the
        server.  Content is still cached per (mtime, size) in _load().
        """
        seen: set[str] = set()
        files: list[Path] = []
        for root in self.roots:
            path = Path(root)
            if not path.is_dir():
                continue
            for p in sorted(path.rglob("*.md")):
                key = os.path.normcase(str(p.resolve()))
                if key in seen:
                    continue
                seen.add(key)
                files.append(p)
        self._files = files

    @property
    def available(self) -> bool:
        self._rescan()
        return bool(self._files)

    def _scan(self, paths, specs, phrase, use_regex, context):
        hits: list[dict] = []
        for path in paths:
            loaded = self._load(path)
            if loaded is None:
                continue
            lines, lower_lines = loaded
            heading_low = ""
            workspace = os.path.normcase(str(path)).startswith(self._workspace)
            for i, line in enumerate(lines):
                stripped = line.strip()
                if stripped.startswith("#"):
                    heading_low = stripped.lstrip("#").strip().lower()
                low = lower_lines[i]
                counts = []
                for kind, spec in specs:
                    if kind == "re":
                        counts.append(len(spec.findall(low if not use_regex else line)))
                    else:
                        counts.append(low.count(spec))
                matched = [1 for c in counts if c]
                if not matched:
                    continue
                if stripped.startswith("关键词："):
                    continue                         # metadata line, not a result
                score = float(sum(counts))
                if phrase and phrase in low:
                    score += 8.0                     # exact phrase wins
                score += 1.0 * len(matched)          # query-term breadth
                if heading_low and any(
                        (spec.search(heading_low) if kind == "re" else spec in heading_low)
                        for kind, spec in specs):
                    score += 1.5                     # under a matching heading
                if stripped.startswith("#"):
                    score += 1.0                     # heading line itself
                if stripped.startswith("```"):
                    score -= 1.0
                if workspace:
                    score += 2.0                     # curated corpus first on ties
                lo = max(0, i - context)
                hi = min(len(lines), i + context + 1)
                snippet = "\n".join(lines[lo:hi])
                hits.append({
                    "file": str(path),
                    "line": i + 1,
                    "score": round(score, 2),
                    "text": stripped[:300],
                    "snippet": snippet[:1200],
                })
        return hits

    def search(self, query: str, limit: int = 8, use_regex: bool = False,
               context: int = 2) -> list[dict]:
        if not query.strip() or limit <= 0:
            return []
        self._rescan()          # pick up new/dropped documents without a restart
        specs = []          # literal: ("lit", lowered_term); regex: ("re", rx)
        if use_regex:
            try:
                rx = re.compile(query, re.I)
            except re.error as exc:
                raise ValueError("正则表达式无效：%s" % exc)
            specs = [("re", rx)]
        else:
            # Plain queries are split on whitespace.  For Chinese words, add
            # character bigrams so a natural question ("批量删除管道") can match
            # lines that contain only "批量/删除" or "管道"; the full phrase gets
            # an exact-match bonus below.
            words = [w for w in re.split(r"\s+", query.strip()) if w]
            terms: list[str] = []
            for word in words:
                terms.append(word)
                cjk = re.sub(r"[^\u4e00-\u9fff]", "", word)
                if len(cjk) >= 3:
                    terms.extend(cjk[i:i + 2] for i in range(len(cjk) - 1))
            stop = {"怎么", "么写", "如何", "怎样", "什么", "为什", "么不", "可以",
                    "能不", "是否", "吗", "呢", "这个", "那个", "一下"}
            seen_terms: set[str] = set()
            unique_terms: list[str] = []
            for t in terms:
                if t in stop or t in seen_terms:
                    continue
                seen_terms.add(t)
                unique_terms.append(t)
            for t in unique_terms:
                if re.fullmatch(r"[A-Za-z0-9_]+", t):
                    specs.append(("re", re.compile(
                        r"(?<![A-Za-z0-9_])" + re.escape(t).lower() +
                        r"(?![A-Za-z0-9_])")))
                else:
                    specs.append(("lit", t.lower()))
        phrase = query.strip().lower()

        # Curated corpus first.  If it has a strong exact/heading hit, return it
        # without scanning the much larger AVEVA reference tree.  This keeps
        # command queries in the low-millisecond range; PML/.NET questions that
        # the curated corpus does not cover fall through to the references.
        workspace_paths = [p for p in self._files
                           if os.path.normcase(str(p)).startswith(self._workspace)]
        reference_paths = [p for p in self._files
                           if not os.path.normcase(str(p)).startswith(self._workspace)]
        hits = self._scan(workspace_paths, specs, phrase, use_regex, context)
        if hits:
            hits.sort(key=lambda h: (-h["score"], h["file"], h["line"]))
            if (hits[0]["score"] >= 10.0 and
                    len(hits) >= min(limit, 3)):
                return hits[:limit]
        hits.extend(self._scan(reference_paths, specs, phrase, use_regex, context))
        hits.sort(key=lambda h: (-h["score"], h["file"], h["line"]))
        return hits[:limit]
