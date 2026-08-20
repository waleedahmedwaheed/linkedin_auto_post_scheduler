"""Seed ready-to-publish LinkedIn posts for AI engineers."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.database import SessionLocal, init_db
from app.models import PostStatus
from app.services.post_service import PostService

AI_ENGINEER_POSTS = [
    {
        "title": "RAG vs Fine-Tuning",
        "content": """Most teams reach for fine-tuning too early.

Before you touch a model weights file, ask three questions:
→ Does your app need fresh, private data at runtime?
→ Can retrieval + a good prompt solve 80% of cases?
→ Do you have eval data to prove fine-tuning helps?

RAG shines when knowledge changes often — docs, tickets, internal wikis.
Fine-tuning makes sense when you need a consistent style, format, or domain vocabulary baked in.

The best production setups I've seen combine both: RAG for facts, fine-tuning (or strong system prompts) for tone and structure.

Start simple. Measure. Then optimize.

#AIEngineering #LLM #RAG #MachineLearning #MLOps""",
    },
    {
        "title": "LLM Evals Before Launch",
        "content": """Shipping an LLM feature without evals is like deploying code without tests.

You don't need a massive benchmark on day one. Start with:

1. 20–30 real user questions from your domain
2. Expected behaviors (not exact wording)
3. A simple pass/fail rubric: factual, safe, on-topic, actionable

Run evals on every prompt change, model swap, or retrieval tweak.

What breaks most often in production:
• Hallucinations on edge-case queries
• Prompt regressions after "small" edits
• Retrieval returning irrelevant chunks

Evals won't catch everything — but they catch the obvious failures before your users do.

Build the habit early. Your future self will thank you.

#AIEngineering #LLMs #Evals #SoftwareEngineering #GenAI""",
    },
    {
        "title": "Production Prompt Design",
        "content": """A production prompt is not a ChatGPT conversation.

Treat it like an API contract:

→ Explicit output format (JSON, bullets, max length)
→ Clear boundaries ("use only provided context")
→ Fallback behavior when info is missing
→ Examples for ambiguous cases

The biggest mistake: one giant prompt that tries to do everything.

Split responsibilities:
• System: role, constraints, safety
• Context: retrieved docs or user data
• User: the actual task

Version your prompts in git. Review diffs like code reviews.

If you can't explain why a prompt word changed, you shouldn't ship it.

#PromptEngineering #AIEngineering #LLM #DevOps""",
    },
    {
        "title": "Building Reliable AI Agents",
        "content": """Autonomous agents are exciting. Reliable agents are hard.

Patterns that actually work in production:

1. **Tool boundaries** — give agents narrow, testable tools (search, query DB, send draft — not "do anything")

2. **Human-in-the-loop** — approval gates for external actions (email, posts, payments)

3. **Timeouts and step limits** — agents that loop forever burn budget and trust

4. **Structured logging** — log every tool call, input, and output for debugging

5. **Graceful degradation** — if a tool fails, return partial results instead of crashing

The goal isn't full autonomy on day one. It's incremental trust.

Start with read-only agents. Add write actions slowly.

#AIAgents #AIEngineering #Automation #LLM #SoftwareArchitecture""",
    },
    {
        "title": "Vector DB Practical Tips",
        "content": """Vector search is easy to demo. Hard to get right in production.

Quick wins most teams miss:

→ **Chunk size matters** — too small loses context, too large dilutes relevance
→ **Metadata filters** — filter by date, team, doc type before vector search
→ **Hybrid search** — combine keyword + semantic for better recall
→ **Re-rank** — top-20 from vector DB, re-rank to top-5 with a cross-encoder or LLM

Also: embed the *question*, not just the document. Query expansion helps.

Monitor retrieval quality separately from generation quality. A perfect answer from bad context is still wrong.

Your RAG pipeline is only as good as what you retrieve.

#VectorDatabase #RAG #AIEngineering #Embeddings #Search""",
    },
    {
        "title": "LLM Cost Optimization",
        "content": """LLM bills creep up quietly. Here's what actually moves the needle:

1. **Route by complexity** — small model for classification/routing, big model for hard tasks
2. **Cache embeddings** — don't re-embed the same docs every request
3. **Cache responses** — semantic cache for repeated similar queries
4. **Trim context** — send only relevant chunks, not entire documents
5. **Batch where possible** — offline jobs vs real-time inference

Measure cost per successful task, not cost per token.

A cheap model that fails 40% of the time isn't cheaper — it's expensive in retries and user trust.

Instrument everything: tokens in/out, latency, success rate, cost per feature.

#MLOps #LLM #CostOptimization #AIEngineering #FinOps""",
    },
    {
        "title": "From Demo to Production AI",
        "content": """The gap between a demo and production AI is larger than most teams expect.

Demo checklist:
✓ Works on 5 curated examples
✓ Impressive in a meeting

Production checklist:
✓ Handles empty/malicious inputs
✓ Fails gracefully with clear errors
✓ Has evals and monitoring
✓ Latency and cost within budget
✓ Privacy and data retention defined
✓ Rollback plan when model/prompt changes

The unglamorous work — logging, evals, guardrails, fallbacks — is what separates a toy from a product.

If you're building AI features, budget time for the boring infrastructure. That's where reliability lives.

#AIEngineering #Production #LLM #SoftwareEngineering #GenAI""",
    },
]


def seed_posts() -> None:
    init_db()
    db = SessionLocal()
    try:
        service = PostService(db)
        existing = {p.title for p in service.list_posts(limit=500)}
        created = 0
        for post_data in AI_ENGINEER_POSTS:
            if post_data["title"] in existing:
                continue
            service.create_post(
                title=post_data["title"],
                content=post_data["content"],
                status=PostStatus.DRAFT.value,
            )
            created += 1
        print(f"Created {created} draft posts ({len(AI_ENGINEER_POSTS) - created} already existed).")
    finally:
        db.close()


if __name__ == "__main__":
    seed_posts()
