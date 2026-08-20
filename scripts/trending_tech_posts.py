"""Five trending-tech LinkedIn posts in first person.

Voice: "I implemented ..." — no company / office names.
Grounded in shipped work (agentic RAG, document AI, Playwright, RAG, scoped tools).
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class TrendingTechPost:
    title: str
    content: str
    image_style: str
    image_concept: str


TRENDING_TECH_POSTS: list[TrendingTechPost] = [
    TrendingTechPost(
        title="I Implemented Production Agentic RAG With Approval Gates",
        content="""Agentic AI is the 2026 headline. Shipping it is a different problem.

I implemented a production-style agent pipeline — not a demo that "does anything":

What I implemented:
→ Planner → Retriever → Drafter → Evaluator as sequential stages
→ RAG over policy-style documents with source citations
→ Human approval before any write action
→ Live agent traces so every tool step is visible
→ Mid-session document upload for fresh context

The pattern that actually works:
1. Narrow tool scope (read → draft → submit)
2. Explicit failure modes and retry limits
3. Observability on every retrieval and generation

Unbounded agents fail in front of stakeholders. Scoped agents with approval gates earn trust.

Tech: FastAPI, OpenAI, React, local vector index

If you're moving agents from demo to production, what's the first guardrail you add?

#AgenticAI #RAG #AIEngineering #LLM #ProductionAI #FastAPI #BuildInPublic""",
        image_style="3d",
        image_concept=(
            "Cinematic 3D production agent pipeline on a dark command-center hex grid: four glass "
            "pedestal modules labeled Planner, Retriever, Drafter, Evaluator connected by glowing cyan "
            "data cables; a chrome human-approval gate shield blocking write actions; live observability "
            "trace hologram on the right. Octane render, circuit traces, volumetric glow. No large headline."
        ),
    ),
    TrendingTechPost(
        title="I Implemented a Document AI Pipeline, Not a Chat Wrapper",
        content="""Most 2026 "AI products" are still a chat box on a PDF.

I implemented a document pipeline instead — because hiring and compliance teams need scores, not conversations.

What I implemented (CV / document analyzer):
→ Upload → parse (PDF / DOCX)
→ LangChain / LangGraph orchestration
→ OpenAI analysis
→ Structured scores, categories, and keywords

Why a pipeline beats a wrapper:
→ Repeatable output format
→ Testable stages (parser failures isolated from LLM failures)
→ Swappable models, embeddings, and vector stores

Tech: FastAPI, LangChain, LangGraph, Pinecone, Elasticsearch, MongoDB, Next.js

If you're building document AI, design stages — not one giant prompt.

What's the first stage in your document pipeline?

#DocumentAI #LangChain #FastAPI #RAG #LLM #AIEngineering #BuildInPublic""",
        image_style="3d",
        image_concept=(
            "Cinematic 3D document AI factory: stacked PDF/DOCX pages feeding a glass parser cube, "
            "LangGraph orchestration rings, LLM analysis core, then structured score cards with "
            "keyword chips. Teal-lime PCB hex floor, conveyor of documents, not a chat bubble UI. "
            "Octane/Cinema4D quality. No large headline overlay."
        ),
    ),
    TrendingTechPost(
        title="I Implemented Browser Agents With Playwright",
        content=""""Computer use" agents are trending. Most of them die the first time a UI changes.

I implemented browser automation as production infrastructure — not a one-off scraper.

What I implemented:
→ Persistent browser profile (login once, reuse the session)
→ Centralized selector dictionary with fallbacks
→ Image attach + caption restore when the composer wipes text
→ Native LinkedIn Schedule so posts live on their servers
→ Never bypass CAPTCHA or MFA — pause and let a human finish

Same Playwright pattern across:
→ Scheduled social publishing
→ Job-application browser flows
→ CRM portals when APIs aren't enough

2026 reality: LLMs write the content. Playwright talks to systems that have no clean API.

If you're building AI automation, browser state management is the hard part — not the model.

#Playwright #AIAgents #Automation #Python #FastAPI #ComputerUse #BuildInPublic""",
        image_style="3d",
        image_concept=(
            "Cinematic 3D Playwright hub: a glass browser window as the centerpiece with persistent "
            "profile vault, selector dictionary panels, schedule clock module, and three satellite "
            "nodes for social composer, job-application flow, and CRM portal. Cyan-coral cables. "
            "Forbidden: captcha bypass, MFA bypass, robot arms, hacking. No large headline."
        ),
    ),
    TrendingTechPost(
        title="I Implemented RAG First. Fine-Tuning Can Wait.",
        content="""Teams still jump to fine-tuning because it sounds more "AI".

I implemented RAG first — across coaching docs, CV analysis, and policy Q&A — because the knowledge changes every week.

When I use RAG:
→ Policies, methodology docs, and CV formats change often
→ You need citations and an audit trail
→ The content already lives in documents

When I would consider fine-tuning:
→ Output style must be locked across every prompt
→ You actually have labeled training data (I didn't — so I used RAG + prompts)

What I implemented:
→ Embeddings + retrieval before generation
→ Source citations on answers
→ Local JSON + NumPy index for demos, Pinecone / Elasticsearch when volume justified it

The 2019 research problem was ranking the right paper. The 2026 problem is retrieving the right chunk. Same idea, better tools.

Where does RAG sit in your stack vs fine-tuning?

#RAG #LLM #FineTuning #VectorSearch #AIEngineering #LangChain #BuildInPublic""",
        image_style="3d",
        image_concept=(
            "Cinematic 3D split architecture: left RAG vault with document stacks, vector-index crystals "
            "and citation beams; right fine-tuning weight-lattice that is dimmer and secondary. "
            "Query beam clearly prefers the RAG path. Emerald-mint hex grid, glass and chrome. "
            "No large headline overlay."
        ),
    ),
    TrendingTechPost(
        title="I Implemented Scoped Tool Calling: The Pattern MCP Is Standardizing",
        content="""MCP going stateless in 2026 is a protocol story. The product story is older: don't let an agent call unbounded tools.

I implemented scoped tool calling before it had a fashionable name:

What I implemented:
→ Named stages instead of one mega-tool ("do anything")
→ Human-in-the-loop before writes
→ Long-running work as an explicit status — not a fake "done"
→ Live traces so stakeholders see which tool ran and why

That maps cleanly to where agent infra is going:
→ Stateless tool servers you can load-balance
→ Task handles for slow jobs (tests, deploys, batch parse)
→ Approval as a first-class step, not a toast notification

Trend ≠ production. Production = narrow tools + durable tasks + an approval gate.

What's the one tool you refuse to let an agent call unsupervised?

#MCP #AgenticAI #AIEngineering #LLM #ToolCalling #MLOps #BuildInPublic""",
        image_style="3d",
        image_concept=(
            "Cinematic 3D MCP-style tool hub: chrome agent core with a few labeled plugin slots "
            "(read, draft, submit), a task-handle queue cylinder for long-running jobs, and a lock "
            "on write actions. Stateless HTTP server nodes in the background. Violet-amber lighting, "
            "hex PCB floor. No large headline overlay."
        ),
    ),
]
