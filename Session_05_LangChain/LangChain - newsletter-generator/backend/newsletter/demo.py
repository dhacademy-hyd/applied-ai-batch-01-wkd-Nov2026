import asyncio
import json
from pathlib import Path

from langchain_core.runnables import RunnableLambda

from .articles import ArticleError, extract_article
from .chains import build_chains
from .models import SOURCE_IDS

FIXTURES = Path(__file__).with_name("fixtures")
SLUGS = ("night-bus", "seed-library", "river-sensors", "repair-clinic")
DEMO_SLUGS = dict(zip(SOURCE_IDS, SLUGS, strict=True))
SUMMARY_DELAYS = {"A1": 0.95, "A2": 0.34, "A3": 1.22, "A4": 0.63}
SUMMARIES = {
    "night-bus": "Morrow Transit plans a six-week Friday and Saturday late-night bus pilot starting October 16. The pilot has not started.",
    "seed-library": "The Juniper Library opened its seed library on September 12. Visitors can take up to three packets per visit.",
    "river-sensors": "Researchers deployed three river sensors on September 9. The first public readings will follow two weeks of calibration.",
    "repair-clinic": "The Civic Tool Shed logged 47 items at its September repair clinic. Volunteers repaired 31 during the event.",
}


async def fetch_demo_article(article_id, url, fixture_base):
    slug = DEMO_SLUGS[article_id]
    if url.strip() != f"https://newsletter.example/articles/{slug}":
        raise ArticleError("The backend is in demo mode. Load the four demo URLs in the frontend, or switch the backend to OpenRouter mode.")
    await asyncio.sleep(0.13)
    html = (FIXTURES / f"{slug}.html").read_text(encoding="utf-8")
    return extract_article(article_id, f"{fixture_base}/{slug}", html)


def prompt_data(prompt):
    return json.loads(prompt.to_messages()[-1].content)


def article_slug(title):
    return {"Late-night bus pilot": "night-bus", "Seed library opens": "seed-library",
            "Three river sensors deployed": "river-sensors", "September repair clinic": "repair-clinic"}[title]


async def demo_summary(prompt):
    payload = prompt_data(prompt)
    await asyncio.sleep(SUMMARY_DELAYS[payload["id"]])
    return SUMMARIES[article_slug(payload["title"])]


async def demo_writer(prompt):
    payload = prompt_data(prompt)
    await asyncio.sleep(0.5)
    if payload["previous_draft"]:
        draft = payload["previous_draft"]
        for issue in payload["issues"]:
            for section in draft["sections"]:
                source_id = section["source_ids"][0]
                if source_id in issue["source_ids"] and any(item["id"] == source_id for item in payload["excerpts"]):
                    section["body"] = next(item["summary"] for item in payload["summaries"] if item["id"] == source_id)
        return json.dumps(draft)

    headings = dict(zip(SUMMARIES.values(), ("Transit after hours", "Seeds to share", "River monitoring", "Repair in numbers"), strict=True))
    return json.dumps({
        "headline": "The Community Brief",
        "introduction": "Four local updates on transit, shared resources, river monitoring and repair.",
        "sections": [
            {"heading": headings[item["summary"]], "body": "The late-night bus pilot has already begun."
             if item["summary"] == SUMMARIES["night-bus"] else item["summary"], "source_ids": [item["id"]]}
            for item in payload["summaries"]
        ],
    })


async def demo_evaluator(prompt):
    payload = prompt_data(prompt)
    await asyncio.sleep(0.49)
    transit = next(source for source in payload["sources"] if article_slug(source["title"]) == "night-bus")
    transit_sections = [section for section in payload["draft"]["sections"] if transit["id"] in section["source_ids"]]
    passed = ("plans to begin" in transit["text"] and bool(transit_sections)
              and all(section["body"] == SUMMARIES["night-bus"] for section in transit_sections))
    return json.dumps({
        "verdict": "pass" if passed else "revise",
        "issues": [] if passed else [{
            "source_ids": [transit["id"]],
            "detail": "Describe the bus pilot as planned and give its scheduled start date.",
        }],
    })


def build_demo_chains():
    return build_chains(RunnableLambda(demo_summary), RunnableLambda(demo_writer), RunnableLambda(demo_evaluator))
