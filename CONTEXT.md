# CONTEXT

## Project Overview

This project explores whether modern, agent-based AI systems can perform **structured, evidence-aware analysis of complex fictional events**—specifically, damage and liability implications depicted in a feature film—at a level that is *credible, inspectable, and defensible* to professionals.

The test case is the 1988 film *Die Hard*, focusing on the fictional Nakatomi Plaza incident.

The goal is **not** to “fact-check” a movie for entertainment value alone, but to demonstrate a **repeatable analytical pipeline** that mirrors how real-world professionals (engineers, insurers, lawyers, underwriters) reason about incidents when evidence is incomplete, distributed, and multimodal.

---

## Why This Project Exists

### The problem being examined

One-shot AI analyses tend to:
- Overgeneralize
- Collapse uncertainty into confident prose
- Blur evidence with inference
- Fail to distinguish what is *known*, *implied*, or *missing*

This has led to skepticism—often justified—that AI outputs are “plausible but shallow,” especially in professional domains like engineering, risk assessment, and legal reasoning.

This project asks a narrower, more constructive question:

> **Can AI produce higher-quality analysis if we force it to work the way professionals actually do?**

---

## Core Hypothesis

AI-generated analysis becomes materially more credible when:

1. **Source material is decomposed into explicit units** (scenes)
2. **Claims are bounded to what the source actually supports**
3. **Uncertainty is made explicit**
4. **Missing evidence is flagged instead of hallucinated**
5. **Multimodal inputs (text + visuals) are requested intentionally**
6. **Each step leaves an auditable artifact**

This project is designed to test that hypothesis.

---

## What We Are Intentionally *Not* Doing

- We are **not** attempting to “watch a movie end-to-end” with AI.
- We are **not** claiming engineering precision or real-world code compliance.
- We are **not** replacing human expertise.
- We are **not** generating a single monolithic AI-written report.

Instead, we are building a pipeline that:
- **Surfaces uncertainty**
- **Directs attention to evidence**
- **Produces structured, inspectable outputs**

---

## What We Are Building

A scene-based analysis pipeline that:

1. **Splits a screenplay into discrete scenes**
2. **Normalizes each scene into Markdown**
3. **Generates a structured summary per scene**
4. **Flags scenes that require visual inspection**
5. **Produces bounded estimates of structural and life-safety impact**
6. **Explains *why* conclusions are drawn**
7. **Preserves traceability back to the source text**

Each scene becomes a standalone analytical unit with:
- Clear provenance
- Explicit confidence levels
- Identified unknowns
- Requests for additional evidence where needed

---

## What We Hope to Prove

### Primary proof point

That **agent-based AI systems**, when orchestrated properly, can:

- Perform *better-than-one-shot* reasoning
- Respect evidentiary limits
- Avoid overclaiming
- Produce analysis that professionals may disagree with—but cannot dismiss as unserious

### Secondary proof points

- Scripts can act as **indexes for visual evidence**, not substitutes for it
- Vision models are most effective when **asked narrow, scene-specific questions**
- AI systems benefit from being forced to “ask for more information” rather than guess
- The same architecture applies to real domains:
  - insurance loss modeling
  - underwriting
  - post-incident reviews
  - document-heavy investigations

---

## Why *Die Hard* Is a Useful Test Case

- Widely known source material (low barrier to critique)
- Clearly demarcated scenes
- Repeated depictions of:
  - explosions
  - fire
  - vertical shafts
  - façades
  - life-safety failures
- Mixed causes (terrorists, police, protagonist actions)
- Clear separation between **script intent** and **visual reality**

This makes it ideal for testing whether AI can:
- avoid narrative bias
- reason causally
- flag missing evidence
- separate responsibility from outcome

---

## Success Criteria

This project succeeds if:

- A skeptical professional can follow the logic scene-by-scene
- Every claim can be traced to:
  - script text
  - visual evidence
  - or an explicitly stated assumption
- The system **asks for vision input** instead of hallucinating details
- Outputs feel more like **consultant working papers** than AI prose

---

## Summary

This project is an experiment in **doing AI analysis the hard way**:

- decomposed
- bounded
- evidence-aware
- auditable

If successful, it demonstrates not that AI is “smart,” but that **AI can be made disciplined**—which is the real requirement for professional trust.
