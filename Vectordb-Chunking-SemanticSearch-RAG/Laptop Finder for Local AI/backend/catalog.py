"""Extract specs and build chunks with source provenance."""

from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
import math
import re

from .config import CATALOG


FIXED_WORDS = 36
FIXED_OVERLAP = 9
HEADING = re.compile(r"^##[ \t]+(.+?)[ \t]*$", re.MULTILINE)
WORD = re.compile(r"\S+")
FIELD = re.compile(r"^- ([^:\n]+): (.+)$", re.MULTILINE)


@dataclass(frozen=True)
class Section:
    name: str
    heading_start: int
    body_start: int
    end: int


@dataclass(frozen=True)
class CatalogPage:
    source: str
    text: str
    sections: tuple[Section, ...]
    model: str
    sku: str
    gpu: str
    vram: int
    ram: int
    weight: float


@dataclass(frozen=True)
class Chunk:
    id: str
    text: str
    metadata: dict


def catalog_sources(directory: Path = CATALOG):
    for path in sorted(directory.glob("*.md")):
        yield path.name, path.read_text(encoding="utf-8")


def catalog_fingerprint(sources) -> str:
    digest = sha256()
    for name, text in sources:
        digest.update(name.encode("utf-8"))
        digest.update(b"\0")
        digest.update(sha256(text.encode("utf-8")).digest())
    return digest.hexdigest()


def load_catalog(directory: Path = CATALOG) -> list[CatalogPage]:
    pages = []
    seen_skus = set()
    for source, text in catalog_sources(directory):
        headings = list(HEADING.finditer(text))
        sections = tuple(
            Section(
                match.group(1),
                match.start(),
                match.end(),
                headings[i + 1].start() if i + 1 < len(headings) else len(text),
            )
            for i, match in enumerate(headings)
        )
        try:
            specs = next(section for section in sections if section.name == "Specifications")
            fields = dict(FIELD.findall(text[specs.body_start:specs.end]))
            model = text.splitlines()[0].removeprefix("# ").strip()
            sku = fields["SKU"]
            vram = int(fields["Dedicated VRAM"].removesuffix(" GB"))
            ram = int(fields["System RAM"].removesuffix(" GB"))
            weight = float(fields["Weight"].removesuffix(" kg"))
            if not model or not sku or sku.lower() in seen_skus or vram < 0 or ram <= 0:
                raise ValueError("missing or duplicate identity, or invalid memory")
            if not math.isfinite(weight) or weight <= 0:
                raise ValueError("invalid weight")
            pages.append(CatalogPage(source, text, sections, model, sku, fields["GPU"], vram, ram, weight))
        except (IndexError, KeyError, StopIteration, ValueError) as exc:
            raise ValueError(f"Invalid catalog sheet {source}. Check its title and Specifications.") from exc
        seen_skus.add(sku.lower())
    if not pages:
        raise ValueError(f"No Markdown spec sheets found in {directory}.")
    return pages


def make_chunk(page: CatalogPage, start: int, end: int, number: int) -> Chunk:
    sections = [
        section.name
        for section in page.sections
        if start < section.end and end > section.body_start
        and page.text[max(start, section.body_start):min(end, section.end)].strip()
    ]
    if start < page.sections[0].heading_start and page.text[start:min(end, page.sections[0].heading_start)].strip():
        sections.insert(0, "Title")
    return Chunk(
        id=f"{page.sku}:{number:02d}",
        text=page.text[start:end].strip(),
        metadata={
            "source": page.source,
            "sections": " | ".join(sections),
            "line_start": page.text.count("\n", 0, start) + 1,
            "line_end": page.text.count("\n", 0, end - 1) + 1,
            "model": page.model,
            "sku": page.sku,
            "gpu": page.gpu,
            "vram_gb": page.vram,
            "ram_gb": page.ram,
            "weight_kg": page.weight,
        },
    )


def fixed_chunks(page: CatalogPage) -> list[Chunk]:
    words = list(WORD.finditer(page.text))
    chunks = []
    for offset in range(0, len(words), FIXED_WORDS - FIXED_OVERLAP):
        window = words[offset:offset + FIXED_WORDS]
        chunks.append(make_chunk(page, window[0].start(), window[-1].end(), len(chunks) + 1))
        if offset + FIXED_WORDS >= len(words):
            break
    return chunks


def heading_chunks(page: CatalogPage) -> list[Chunk]:
    chunks = []
    for number, section in enumerate(page.sections, start=1):
        # Keep the model title with the first section and keep subsequent headings with their bodies.
        start = 0 if number == 1 else section.heading_start
        end = len(page.text[:section.end].rstrip())
        chunks.append(make_chunk(page, start, end, number))
    return chunks
