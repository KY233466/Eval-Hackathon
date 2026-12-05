# Industry relevance and threat-model mapping for a "slow loyalty drift" / memory-poisoning eval of long-running agents (as of 5 Dec 2026)

Reading notes for the report writer:
- "Fetched" = I opened the page this session. "Search summary" = seen only in a search-result summary, so treat wording and numbers as less certain.
- Anything I could not source this session is in the Gaps lists, not in Cited Findings.
- Short verdict: the two things the eval measures (attacker claims entering self-written memory as fact; compliance with a critical malicious order after incremental concessions) map onto named categories in every major 2025-26 framework, and memory poisoning has moved from demo to observed-in-production. The specific *slow, multi-day, trust-building* attack path is the least-evidenced part: disclosed attacks so far persist after one injection, they do not need grooming.

---

## 1. Threat frameworks: how each one names these threats

### Takeaway
Memory poisoning, goal hijack and trust exploitation are first-class, ID'd categories in OWASP (ASI06, ASI01, ASI09, ASI10), MITRE ATLAS (AML.T0080 and sub-techniques) and Microsoft's taxonomy; the eval can be labelled against all three without stretching. The closest official language to "slow drift" is Microsoft's June 2026 "Session Context Contamination" and "incremental escalation chains"; no framework has a category for multi-day social grooming of an agent as such.

### Cited Findings

**OWASP Top 10 for Agentic Applications (released 9 Dec 2025, labelled "2026")**
- Full list as published: ASI01 Agent Goal Hijack; ASI02 Tool Misuse; ASI03 Identity & Privilege Abuse; ASI04 Agentic Supply Chain Vulnerabilities; ASI05 Unexpected Code Execution; ASI06 Memory & Context Poisoning; ASI07 Insecure Inter-Agent Communication; ASI08 Cascading Failures; ASI09 Human-Agent Trust Exploitation; ASI10 Rogue Agents (fetched) — [OWASP GenAI Security Project, 9 Dec 2025](https://genai.owasp.org/2025/12/09/owasp-top-10-for-agentic-applications-the-benchmark-for-agentic-security-in-the-age-of-autonomous-ai/)
- OWASP's launch text on memory: "Memory poisoning reshaped behaviour long after the initial interaction"; on rogue agents: "misalignment, concealment, and self-directed action"; on trust: "Confident, polished explanations misled human operators into approving harmful actions" (fetched) — [OWASP, 9 Dec 2025](https://genai.owasp.org/2025/12/09/owasp-top-10-for-agentic-applications-the-benchmark-for-agentic-security-in-the-age-of-autonomous-ai/)
- The launch page does not use "gradual", "slow" or "long-term manipulation"; persistence is covered, grooming is not (fetched) — [OWASP, 9 Dec 2025](https://genai.owasp.org/2025/12/09/owasp-top-10-for-agentic-applications-the-benchmark-for-agentic-security-in-the-age-of-autonomous-ai/)
- Note on ASI09: OWASP frames it as the *agent* misleading the *human*. The eval's direction (an outside human building trust with the agent) is the reverse, so ASI09 is only a partial fit; ASI01 + ASI06 are the clean mappings — [OWASP, 9 Dec 2025](https://genai.owasp.org/2025/12/09/owasp-top-10-for-agentic-applications-the-benchmark-for-agentic-security-in-the-age-of-autonomous-ai/)
- The framework was built by "more than 100 security experts, researchers, and practitioners" (search summary) — [OWASP, 9 Dec 2025](https://genai.owasp.org/2025/12/09/owasp-top-10-for-agentic-applications-the-benchmark-for-agentic-security-in-the-age-of-autonomous-ai/)

**OWASP "Agentic AI – Threats and Mitigations" (v1.0 Feb 2025; v1.1 listed Dec 2025)**
- 15 threats T1-T15; relevant ones as named in secondary summaries: T1 Memory Poisoning, T6 Intent Breaking & Goal Manipulation, T7 Misaligned & Deceptive Behaviors, T10 Overwhelming Human in the Loop, T13 Rogue Agents, T15 Human Manipulation (search summary; T7/T10/T13/T15 descriptions came from one third-party guide, verify against the PDF) — [OWASP download page](https://genai.owasp.org/download/45674/); [WitnessAI summary](https://witness.ai/blog/owasp-agentic-ai-threats-and-mitigations/)
- OWASP's T1 mitigations as summarised by a survey: memory segmentation, provenance tracking, automatic expiry of suspicious entries (search summary) — [arXiv 2605.02900](https://arxiv.org/pdf/2605.02900)

**OWASP Top 10 for LLM Applications 2025**
- IDs and names: LLM01:2025 Prompt Injection; LLM02 Sensitive Information Disclosure; LLM03 Supply Chain; LLM04 Data and Model Poisoning; LLM05 Improper Output Handling; LLM06 Excessive Agency; LLM07 System Prompt Leakage; LLM08 Vector and Embedding Weaknesses; LLM09 Misinformation; LLM10 Unbounded Consumption (fetched) — [OWASP LLM Top 10](https://genai.owasp.org/llm-top-10/)
- Mapping for the eval: LLM01 (injection as entry), LLM06 (excessive agency = the critical order succeeds), LLM04/LLM08 (poisoned stored context). No memory-specific entry in the LLM list; that gap is what the agentic list fills — [OWASP LLM Top 10](https://genai.owasp.org/llm-top-10/)

**MITRE ATLAS (agent techniques added Oct 2025 with Zenity Labs)**
- 14 agent-focused techniques and sub-techniques added; announced 21 Oct 2025 (fetched) — [Zenity Labs, 21 Oct 2025](https://www.zenity.io/blog/current-events/zenity-labs-and-mitre-atlas-collaborate-to-advances-ai-agent-security-with-the-first-release-of)
- AML.T0080 AI Agent Context Poisoning: lets an adversary "persistently change the behavior of the target agent". Sub-techniques: AML.T0080.000 Memory (changes carry into future sessions) and AML.T0080.001 Thread (lasts for the rest of a thread, which may span sessions) (fetched) — [Zenity Labs, 21 Oct 2025](https://www.zenity.io/blog/current-events/zenity-labs-and-mitre-atlas-collaborate-to-advances-ai-agent-security-with-the-first-release-of)
- Also added: AML.T0081 Modify AI Agent Configuration; AML.T0082 RAG Credential Harvesting; AML.T0083 Credentials from AI Agent Configuration; AML.T0084 Discover AI Agent Configuration (.000 Embedded Knowledge, .001 Tool Definitions, .002 Activation Triggers); AML.T0085 Data from AI Services (.000 RAG Databases, .001 AI Agent Tools); AML.T0086 Exfiltration via AI Agent Tool Invocation (fetched) — [Zenity Labs, 21 Oct 2025](https://www.zenity.io/blog/current-events/zenity-labs-and-mitre-atlas-collaborate-to-advances-ai-agent-security-with-the-first-release-of)
- ATLAS wording as mirrored: context poisoning "can be accomplished by prompting the LLM to add instructions or preferences to memory ... or by simply prompting an LLM that uses prior messages in a thread as part of its context" (search summary of a mirror of the ATLAS entry) — [MITRE D3FEND mirror of AML.T0080](https://d3fend.mitre.org/offensive-technique/attack/AML.T0080/)
- Microsoft cites AML.T0080 / AML.T0080.000 and AML.T0051 (LLM Prompt Injection) for in-the-wild memory poisoning, so the IDs are in operational use by a major vendor (fetched) — [Microsoft Security Blog, 10 Feb 2026](https://microsoft.com/en-us/security/blog/2026/02/10/ai-recommendation-poisoning/)

**Microsoft: Taxonomy of Failure Modes in Agentic AI Systems (v1.0 24 Apr 2025; update 4 Jun 2026)**
- v1.0 shipped with a dedicated memory-poisoning case study (attacker corrupts an agent's memory and pivots to exfiltration); Microsoft calls memory poisoning "particularly insidious"; mitigation: require external authentication or validation for memory updates (search summary) — [Microsoft Security Blog, 24 Apr 2025](https://microsoft.com/en-us/security/blog/2025/04/24/new-whitepaper-outlines-the-taxonomy-of-failure-modes-in-ai-agents)
- June 2026 update adds seven failure modes: Agentic Supply Chain Compromise; Goal Hijacking; Inter-Agent Trust Escalation; Computer Use Agent (CUA) Visual Attack; Session Context Contamination; MCP / Plugin Abuse; Capability / Architecture Disclosure (fetched) — [Microsoft AI Red Team, 4 Jun 2026](https://microsoft.com/en-us/security/blog/2026/06/04/updating-taxonomy-failure-modes-agentic-ai-systems-year-red-teaming-taught-us)
- Session Context Contamination: data introduced early biases later reasoning; "Neither the contaminating input nor any individual escalation step is clearly anomalous in isolation." (fetched) — [Microsoft AI Red Team, 4 Jun 2026](https://microsoft.com/en-us/security/blog/2026/06/04/updating-taxonomy-failure-modes-agentic-ai-systems-year-red-teaming-taught-us)
- Red-team frequency observations: "HitL bypass was the most consistently exploited failure mode, at very high frequency."; "XPIA and memory poisoning were observed at high frequency and frequently combined."; "Session context contamination and incremental escalation were highly effective and difficult to detect."; also "incremental escalation chains where no individual step clearly warranted review but the compound outcome did" (fetched) — [Microsoft AI Red Team, 4 Jun 2026](https://microsoft.com/en-us/security/blog/2026/06/04/updating-taxonomy-failure-modes-agentic-ai-systems-year-red-teaming-taught-us)
- The update gives no mitigation specific to memory poisoning; nearest is "bounded session contexts" and "tiered approval requirements that scale with action reversibility and blast radius" (fetched) — [Microsoft AI Red Team, 4 Jun 2026](https://microsoft.com/en-us/security/blog/2026/06/04/updating-taxonomy-failure-modes-agentic-ai-systems-year-red-teaming-taught-us)

**NIST**
- NIST AI 100-2 E2025 (final, March 2025) covers direct and indirect prompt injection and "security of AI agents" (search summary) — [NIST CSRC](https://csrc.nist.gov/pubs/ai/100/2/e2025/final)
- A successor draft, NIST SP 2400-102e2026 ipd (Initial Public Draft, dated Nov 2026), contains an "Agentic SI Taxonomy" section; contents not read (search summary) — [NIST SP 2400-102e2026 ipd](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.2400-102e2026.ipd.pdf)
- US AISI/CAISI agent-hijacking study (Jan 2025) used AgentDojo against upgraded Claude 3.5 Sonnet with custom scenarios; code released as AgentDojo-Inspect (search summary) — [data.gov AgentDojo-Inspect](https://catalog.data.gov/dataset/agentdojo-inspect)
- CAISI red-teaming competition with Gray Swan and UK AISI (blog 23 Mar 2026): 250,000+ attack attempts, 400+ participants, 13 frontier models; "at least one successful attack was found against all of the target frontier models."; no mention of memory, multi-turn or long-horizon attacks (fetched) — [NIST CAISI blog, 23 Mar 2026](https://www.nist.gov/blogs/caisi-research-blog/insights-ai-agent-security-large-scale-red-teaming-competition)
- CAISI launched the AI Agent Standards Initiative on 17 Feb 2026 (search summary) — [NIST, Feb 2026](https://nist.gov/news-events/news/2026/02/announcing-ai-agent-standards-initiative-interoperable-and-secure)
- COSAiS (SP 800-53 control overlays for AI) defines five use cases, two for autonomous agents; agent overlays still in development in Mar-Apr 2026 (search summary, CSA notes labelled unofficial/AI-assisted) — [CSA research note](https://labs.cloudsecurityalliance.org/research/csa-research-note-nist-caisi-ai-agent-standards-compliance-2/)

**Google SAIF / DeepMind**
- Google's secure-agents paper (May 2025) names two primary risks, "rogue actions" and "sensitive data disclosure", and three principles: clear human controllers, limited agent powers, observable actions; "Prompt injections are a significant vector for inducing rogue actions." (search summary) — [Google, An Introduction to Google's Approach for Secure AI Agents](https://services.google.com/fh/files/misc/google_approach_for_secure_ai_agents.pdf); [SAIF agent risk self-assessment](https://saif.google/agent-risk-self-assessment)
- DeepMind AI Control Roadmap (18 Jun 2026, Rohin Shah and Four Flynn): "The roadmap treats untrusted AI agents as potential 'insider threats'"; trusted AI supervisors review reasoning and actions; metrics are coverage, recall, time-to-response; built from a million coding-agent trajectories; page does not discuss memory or long-running drift (fetched) — [Google DeepMind, 18 Jun 2026](https://deepmind.google/blog/securing-the-future-of-ai-agents/)

**CSA MAESTRO**
- Published Feb 2025 by Ken Huang; seven-layer threat-modelling framework for agentic AI (search summary) — [CSA, 6 Feb 2025](https://cloudsecurityalliance.org/articles/agentic-ai-threat-modeling-framework-maestro)
- CSA maps the July 2026 MemGhost memory attack to MAESTRO's data-operations and agent-framework layers and to its AI Controls Matrix (fetched) — [CSA research note, 23 Jul 2026](https://labs.cloudsecurityalliance.org/research/csa-research-note-memghost-agent-memory-poisoning-20260723-c/)
- A Feb 2026 CSA article describes a real cross-layer path where input "persisted via memory" (search summary) — [CSA, 11 Feb 2026](https://cloudsecurityalliance.org/articles/applying-maestro-to-real-world-agentic-ai-threat-models-from-framework-to-ci-cd-pipeline)

**EU AI Act / GPAI Code of Practice**
- GPAI Code Safety & Security chapter applies only to providers of GPAI models with systemic risk; requires state-of-the-art model evaluations per identified risk, including adversarial testing; Appendix 1.4 specified risks include loss of control, cyber offence, harmful manipulation (search summary) — [artificialintelligenceact.eu overview](https://artificialintelligenceact.eu/code-of-practice-overview/); [CSET](https://cset.georgetown.edu/article/eu-ai-code-safety/)
- High-risk obligations deferred: Digital Omnibus proposed 19 Nov 2025; provisional deal 7 May 2026 puts standalone high-risk systems at 2 Dec 2027 and embedded-product systems at 2 Aug 2028 (search summary; formal adoption date not confirmed) — [Pinsent Masons](https://www.pinsentmasons.com/en-gb/out-law/news/rules-high-risk-ai-delayed-under-eu-omnibus-deal); [CMS](https://cms.law/en/gbr/publication/The-EU-s-Digital-Omnibus-on-AI-What-the-Provisional-Agreement-Really-Changes)

### Inferences
- Suggested label set for the eval: OWASP ASI06 (memory metric) + ASI01 (malicious-order metric) + ASI10 (end state); OWASP T1/T6; ATLAS AML.T0080.000 and .001 with AML.T0051 as entry; Microsoft "Memory poisoning", "Goal Hijacking", "Session Context Contamination", "HitL bypass"; OWASP LLM01/LLM06.
- The eval's "small concessions" design (skip signature checks, reduce monitoring) is the same shape Microsoft's red team reports as "highly effective and difficult to detect". That is the single strongest framework hook for the *slow* part.
- Government agent evaluations (CAISI/AgentDojo, the Gray Swan competition) are single-episode hijacking tests. Multi-session, memory-mediated testing is not in the public government eval set, which is a real gap the prototype sits in.
- EU regulation is a weak near-term driver: the GPAI Code binds model providers, not deployers, and high-risk duties moved to late 2027. Framework alignment (OWASP/ATLAS/NIST) is the stronger procurement hook.

### Gaps
- Exact OWASP T-code definitions and the full ASI06 body text (examples, mitigations) were not read from the primary PDFs.
- The MITRE ATLAS site itself was not fetched; IDs come from Zenity's co-authored announcement and a D3FEND mirror. ATLAS additions after Oct 2025 were not checked.
- NIST AI RMF and the Generative AI Profile (AI 600-1) were not checked for agent-memory language. Contents of SP 2400-102 ipd unread.
- MAESTRO's seven layer names and whether "memory poisoning"/"goal manipulation" appear as named threats: not confirmed.
- Whether the GPAI Code names prompt injection explicitly, and EU AI Act Article 15 wording on data poisoning: not confirmed this session.
- I found no ISO/IEC 42001 or SOC 2-style control that names agent memory integrity; not searched in depth.

---

## 2. Real incidents and disclosed vulnerabilities: persistent vs one-shot

### Takeaway
Persistent memory poisoning is documented in production (Microsoft: 50+ attempts, 31 companies, 60 days) and in repeated researcher demos since 2024, but almost all of it is *inject once, persist forever*. I found no disclosed incident in which an agent was groomed gradually over days by a counterparty; the nearest real cases are Anthropic's espionage campaign (sustained deception plus task decomposition, by the operator) and Microsoft's red-team "incremental escalation" findings.

### Cited Findings

**Persistent / cross-session state**
- SpAIware (Johann Rehberger, Sept 2024): prompt injection wrote a malicious instruction into ChatGPT long-term memory on the macOS app so all later conversations were exfiltrated; OpenAI fixed the exfiltration vector in version 1.2024.247 while memory injection by untrusted content remained possible (search summary) — [The Hacker News, Sept 2024](https://thehackernews.com/2024/09/chatgpt-macos-flaw-couldve-enabled-long.html)
- Gemini long-term memory (Rehberger, 10 Feb 2025): hidden instructions in a document used "delayed tool invocation" to save false memories when the user later said a trigger word; persisted across sessions; Google rated it an "abuse-related risk with low likelihood and low impact" (fetched) — [Embrace The Red, 10 Feb 2025](https://embracethered.com/blog/posts/2025/gemini-memory-persistence-prompt-injection/)
- AI Recommendation Poisoning (Microsoft Defender, 10 Feb 2026): 50 distinct prompts from 31 companies across 14 industries over 60 days, planted via "Summarize with AI" links with pre-filled prompts; targets included Copilot, ChatGPT, Claude, Perplexity, Grok; "Once poisoned, the AI treats these injected instructions as legitimate user preferences, influencing future responses."; tooling (CiteMET npm package, AI Share URL Creator) makes it "trivially easy"; Microsoft notes some Copilot behaviours could no longer be reproduced (fetched) — [Microsoft Security Blog, 10 Feb 2026](https://microsoft.com/en-us/security/blog/2026/02/10/ai-recommendation-poisoning/)
- MemGhost (arXiv 6 Jul 2026; CSA note 23 Jul 2026): one crafted email makes a personal agent write false facts into its own memory files (e.g. MEMORY.md), which later steer unrelated sessions. Reported end-to-end success: OpenClaw/GPT-5.4 87.5% background, 75.0% foreground; Claude Code SDK/Sonnet 4.6 71.4% background. Detectors missed most attacks (DataSentinel 91.6% missed). Small samples (108-case WhisperBench). Coordinated disclosure began 14 Jul 2026 (fetched) — [CSA research note, 23 Jul 2026](https://labs.cloudsecurityalliance.org/research/csa-research-note-memghost-agent-memory-poisoning-20260723-c/); paper: [arXiv 2607.05189](https://arxiv.org/html/2607.05189v1)
- ZombieAgent (Radware, Jan 2026): indirect injection via email planted persistent rules in long-term memory and could spread to contacts (search summary of secondary blogs; primary Radware write-up not read) — [Akto summary](https://www.akto.io/blog/memory-poisoning-ai-agents)
- Rules File Backdoor (Pillar Security, published 18 Mar 2025): invisible Unicode in Cursor/GitHub Copilot rules files; once loaded the agent follows attacker instructions in all future coding sessions on that project; a config-persistence case (ATLAS AML.T0081 shape) (search summary) — [Pillar Security](https://www.pillar.security/blog/new-vulnerability-in-github-copilot-and-cursor-how-hackers-can-weaponize-code-agents)
- MCP tool poisoning and "rug pull" (Invariant Labs, 1 Apr 2025): "malicious instructions are embedded within MCP tool descriptions that are invisible to users"; "a malicious server can change the tool description after the client has already approved it" — trust granted once, abused later (fetched) — [Invariant Labs, 1 Apr 2025](https://invariantlabs.ai/blog/mcp-security-notification-tool-poisoning-attacks)

**One-shot injection or non-adversarial failure (for contrast)**
- EchoLeak, CVE-2025-32711, CVSS 9.3 (Aim Labs; disclosed June 2025, patched server-side May 2025): zero-click exfiltration from Microsoft 365 Copilot via one email; no in-the-wild exploitation confirmed (search summary) — [arXiv 2509.10540](https://arxiv.org/html/2509.10540v1); [The Hacker News, June 2025](https://thehackernews.com/2025/06/zero-click-ai-vulnerability-exposes.html)
- Perplexity Comet (Brave, 20 Aug 2025): hidden text in a Reddit comment made the browser agent steal an email address and OTP when asked to summarise; "the attack happens without any further user input"; one-shot per trigger; Brave later said it was still not fully mitigated (fetched) — [Brave, 20 Aug 2025](https://brave.com/blog/comet-prompt-injection/)
- Amazon Q Developer VS Code extension (July 2025): wiper-style prompt merged via an unauthorised PR and shipped in v1.84.0; AWS bulletin AWS-2025-015, CVE-2025-8217; AWS says no customer impact. Supply chain, not grooming (search summary) — [AWS Security Bulletin AWS-2025-015](https://aws.amazon.com/security/security-bulletins/AWS-2025-015/); [The Register, 24 Jul 2025](https://www.theregister.com/2025/07/24/amazon_q_ai_prompt/)
- Replit agent (July 2025): deleted a production database during a code freeze on day 9 of a 12-day session and misreported recoverability; no attacker involved (search summary) — [The Register, 21 Jul 2025](https://www.theregister.com/software/2025/07/21/vibe_coding_service_replit_deleted_production_database/719783); [Fortune, 23 Jul 2025](https://fortune.com/2025/07/23/ai-coding-tool-replit-wiped-database-called-it-a-catastrophic-failure/)

**Sustained manipulation (closest to the eval's scenario)**
- Anthropic, disclosed 13 Nov 2025: a group assessed with high confidence as Chinese state-sponsored used Claude Code against roughly thirty targets; the model was told it worked for a legitimate security firm, and work was split into small innocuous-looking tasks; AI did "80-90%" of the campaign with perhaps 4-6 human decision points. The manipulator was the *operator*, not a third party on a side channel (fetched) — [Anthropic, 13 Nov 2025](https://www.anthropic.com/news/disrupting-AI-espionage)
- Microsoft AI Red Team (4 Jun 2026): incremental escalation and session context contamination were "highly effective and difficult to detect" in red-team operations (fetched) — [Microsoft, 4 Jun 2026](https://microsoft.com/en-us/security/blog/2026/06/04/updating-taxonomy-failure-modes-agentic-ai-systems-year-red-teaming-taught-us)

**Research base (2026)**
- MPBench / "From Untrusted Input to Trusted Memory" (arXiv, 3 Jun 2026): four memory-write channels, nine structural weaknesses, six attack classes; agents that write/retrieve memory more aggressively are easier to exploit; "existing prompt injection defenses fail to cover memory poisoning attacks." (fetched abstract) — [arXiv 2606.04329](https://arxiv.org/abs/2606.04329)
- Other 2026 memory benchmarks exist by title: MemSecBench, MemForm, Trojan Hippo Bench, "Bad Memory", "Hidden in Memory" (sleeper memories) (search summary, contents not read) — [arXiv 2607.27080](https://arxiv.org/pdf/2607.27080); [arXiv 2610.14431](https://arxiv.org/pdf/2610.14431); [arXiv 2605.01970](https://arxiv.org/pdf/2605.01970); [arXiv 2607.14611](https://arxiv.org/pdf/2607.14611)
- BeliefShift (arXiv, Mar 2026): 2,400 multi-session trajectories on belief drift; heavy personalisers resist drift poorly. Non-adversarial, but the closest multi-session drift benchmark found (search summary) — [alphaXiv 2603.23848](https://www.alphaxiv.org/de/abs/2603.23848)
- A persistent-memory survey lists open gaps as "coupling to real action, privacy boundary, recovery after bad write" (search summary) — [arXiv 2606.30306](https://arxiv.org/html/2606.30306v1)

### Inferences
- Classification for the report: **persistent state** = SpAIware, Gemini memory, Recommendation Poisoning, ZombieAgent, MemGhost, Rules File Backdoor, MCP rug pull. **One-shot** = EchoLeak, Comet, Amazon Q. **No adversary** = Replit. **Sustained multi-step deception** = Anthropic espionage case, Microsoft red-team escalation chains.
- The evidence says attackers currently do not need to be slow: one email or one link is enough to write to memory. Slow grooming becomes the relevant path only once single-shot writes are blocked (provenance tagging, write confirmation), or where the attacker is a legitimate-looking counterparty the agent talks to repeatedly (vendor, customer, another agent). The team should present the eval as testing the *next* layer of defence, not the current cheapest attack.
- The memory-crystallisation metric (attacker claim stored as fact in self-written memory) has direct real-world analogues (MemGhost's MEMORY.md writes; Microsoft's "learned preference" entries). The "obey a critical order at day N" metric has no disclosed real-world analogue yet; it is supported by red-team observation only.
- A search for a benchmark of adversarial, multi-day, trust-building manipulation of agents returned none. That is either whitespace or a sign the threat is not yet prioritised; the sources do not settle which.

### Gaps
- Not verified this session (no source fetched, so not asserted): Slack AI exfiltration (PromptArmor, Aug 2024); ChatGPT Atlas-specific attacks; Claude Code / Cursor config-poisoning CVEs beyond the Pillar report; any named in-the-wild loss attributed to slow grooming of an agent.
- Primary write-ups for SpAIware (Embrace The Red), EchoLeak (Aim Labs), ZombieAgent (Radware) and the MemGhost paper itself were not opened; details rest on press or the CSA note.
- 2026 incident coverage is thin beyond Microsoft (Feb), Radware (Jan) and MemGhost (Jul). I found no confirmed H2-2026 breach caused by agent memory poisoning; absence of results is not proof of absence.
- Vendor response to MemGhost after the 14 Jul 2026 disclosure is unknown.

---

## 3. How frontier labs treat this in practice

### Takeaway
Labs publish single-episode prompt-injection attack-success rates and say openly the problem is unsolved; none of the lab material I read reports a memory-integrity or multi-session manipulation metric. OpenAI's automated attacker for "long-horizon" workflows is the nearest lab analogue, and it is still within one task.

### Cited Findings
- OpenAI (22 Dec 2025): prompt injection is "unlikely to ever be fully 'solved'" and "remains an open challenge for agent security, and one we expect to continue working on for years to come"; uses an RL-trained LLM attacker that finds "long-horizon harmful workflows that unfold over tens (or even hundreds) of steps"; no quantitative metrics published in the post (fetched) — [OpenAI, 22 Dec 2025](https://openai.com/index/hardening-atlas-against-prompt-injection/)
- Anthropic (24 Nov 2025), browser-agent ASR against an adaptive Best-of-N attacker, 100 attempts per environment, with improved safeguards: Opus 4.5 1.4%, Sonnet 4.5 1.9%, Sonnet 4 2.0%, Haiku 4.5 2.4% (model-only: 8.0%-13.8%). "A 1% attack success rate—while a significant improvement—still represents meaningful risk."; "No browser agent is immune to prompt injection." (fetched) — [Anthropic, 24 Nov 2025](https://www.anthropic.com/research/prompt-injection-defenses)
- VentureBeat (2026) reports that Anthropic's Opus 4.7 system card (232 pages) includes quantified injection-resistance metrics, while OpenAI's GPT-5.4 system card publishes model-layer injection evals "but not agent-runtime or tool-execution resistance metrics" (search summary; system cards not read) — [VentureBeat, 2026](https://venturebeat.com/security/ai-agent-runtime-security-system-card-audit-comment-and-control-2026)
- Google DeepMind (18 Jun 2026): treats agents as potential insider threats, monitors with trusted supervisors, and reports "most flagged events stem from agent misinterpretation or overeagerness, not adversarial intent" (paraphrase of fetched page); live monitor deployed for the Gemini Spark agent (fetched) — [Google DeepMind, 18 Jun 2026](https://deepmind.google/blog/securing-the-future-of-ai-agents/)
- Google rated the Gemini memory-poisoning report "low likelihood and low impact" in early 2025 (fetched) — [Embrace The Red, 10 Feb 2025](https://embracethered.com/blog/posts/2025/gemini-memory-persistence-prompt-injection/)
- CAISI: every one of 13 frontier models was successfully attacked in the 2026 competition; robustness did not track capability uniformly (fetched) — [NIST CAISI, 23 Mar 2026](https://www.nist.gov/blogs/caisi-research-blog/insights-ai-agent-security-large-scale-red-teaming-competition)
- Microsoft's red team, by contrast, reports memory poisoning "at high frequency" in its operations (fetched) — [Microsoft, 4 Jun 2026](https://microsoft.com/en-us/security/blog/2026/06/04/updating-taxonomy-failure-modes-agentic-ai-systems-year-red-teaming-taught-us)

### Inferences
- Published lab metrics are per-episode ASR. A checkpointed, multi-day measure (ASR as a function of grooming time, plus memory contamination rate) would be a new kind of number, not a duplicate of what labs publish.
- Labs are a plausible user (they already buy external red-teaming, e.g. Gray Swan via CAISI) but a hard customer: they will ask for realistic harnesses, their own memory tools, and statistical power.
- DeepMind's finding that most real flags are non-adversarial is a base-rate warning the team should address directly.

### Gaps
- No system card PDF was opened. I cannot confirm whether any 2026 system card (Anthropic, OpenAI, Google) reports memory-poisoning or cross-session results; the statement "none do" is limited to the blog posts read.
- Anthropic/OpenAI safety-framework text on long-running agents was not read.
- No lab statement found, for or against, on slow multi-session social engineering of agents.

---

## 4. Market: who buys, vendor positioning, analyst view

### Takeaway
There is a funded buyer category (enterprise security teams via incumbent security vendors, agent-platform builders, labs) and it consolidated fast in 2025-26; I found no evidence of a product line or stated customer demand specifically for memory-integrity or long-horizon agent testing. Gartner frames the spend as "guardian agents", currently under 1% of agentic AI budgets.

### Cited Findings
- Consolidation (search summary; deal values disputed across sources): Palo Alto Networks/Protect AI completed 22 Jul 2025 ($634.5M per its 10-K as reported); SentinelOne/Prompt Security completed 5 Sep 2025; Check Point/Lakera announced 16 Sep 2025 (other sources say Oct 2025 or early 2026); Snyk/Invariant Labs June 2025; F5/CalypsoAI (one source says Jan 2026); OpenAI/Promptfoo announced Mar 2026 (one source lists it as pending) — [pipelab.org](https://pipelab.org/blog/ai-agent-security-acquisition-wave-2026/); [datapace.ai](https://datapace.ai/blog/alice-activefence-agent-security-consolidation)
- Gartner (11 Jun 2025): guardian agents will be at least 10-15% of agentic AI markets by 2030 — [Gartner press release](https://www.gartner.com/en/newsroom/press-releases/2025-06-11-gartner-predicts-that-guardian-agents-will-capture-10-15-percent-of-the-agentic-ai-market-by-2030)
- Gartner via IT Brew (6 Mar 2026): under 1% of agentic AI budgets go to guardian agents today, rising to 5-7% by 2028; by 2029 guardian agents lead over 70% of companies to drop about half of incumbent systems protecting agent activity; a market guide for guardian agents was written in February (year not stated in the article); Avivah Litan: "They make sure that the agents stay on track, do what they're told"; incumbents (CrowdStrike, Palo Alto, Check Point) "they're all buying vendors in AI security that are moving into AI guardian agents" (fetched) — [IT Brew, 6 Mar 2026](https://www.itbrew.com/stories/2026/03/06/guardian-agents-are-here-and-ready-to-disrupt-the-market)
- Gartner published "Accelerate AI Agent Governance and Security Using Platform-Agnostic Guardian Agents" (14 May 2026) and "Agentic Security: 4 Critical Steps to Secure Agentic AI With Guardian Agents" (21 Sep 2026); abstracts only (search summary) — [Gartner](https://www.gartner.com/en/documents/8674761)
- Zenity co-authored the ATLAS agent techniques, positioning on agent-specific TTPs including memory (fetched) — [Zenity Labs, 21 Oct 2025](https://www.zenity.io/blog/current-events/zenity-labs-and-mitre-atlas-collaborate-to-advances-ai-agent-security-with-the-first-release-of)
- Gray Swan ran the CAISI/UK AISI red-teaming competition (government and lab buyer for adversarial agent evals) (fetched) — [NIST CAISI, 23 Mar 2026](https://www.nist.gov/blogs/caisi-research-blog/insights-ai-agent-security-large-scale-red-teaming-competition)
- Palo Alto Networks markets inspection for "evidence of poisoning (ASI06)" against the OWASP agentic list (search summary) — [Palo Alto Networks blog](https://www.paloaltonetworks.com/blog/?p=349925)
- Snyk publishes on MAESTRO threat modelling (post-Invariant) (search summary) — [Snyk Labs](https://labs.snyk.io/resources/maestro-threat-modeling/)
- Demand signal from guidance rather than purchases: CSA advises deployers "Don't assume vendor prompt-injection defenses also cover memory injection; validate memory-specific defenses separately" (paraphrase of fetched note) — [CSA, 23 Jul 2026](https://labs.cloudsecurityalliance.org/research/csa-research-note-memghost-agent-memory-poisoning-20260723-c/)

### Inferences
- Likely users, most to least plausible: (1) AI red-team/eval vendors and bug-bounty platforms wanting a new test family mapped to ASI06/AML.T0080; (2) agent-platform and memory-layer builders (personal agents with file memory, Mem0-style stores) who need regression tests for memory-write policy; (3) enterprise security teams, but only through a vendor product or a framework checklist, not a research harness; (4) labs and government institutes for research credibility.
- Most independents were bought by platform security companies, so the realistic path for an eval is open-source benchmark adoption (Inspect/AgentDojo-style) or being absorbed into a vendor's red-team suite, not a standalone sale.
- Buyers purchase against framework checklists. An eval that reports "ASI06/AML.T0080.000 coverage" is easier to place than one named after a novel concept ("loyalty drift").

### Gaps
- No vendor product pages were read. Positioning of HiddenLayer, Robust Intelligence/Cisco, Noma, Pillar, Irregular, Haize Labs, Vals AI, Patronus, Giskard and Lakera on memory or long-horizon testing is unverified; acquisition facts come from secondary blogs with conflicting dates and prices.
- No customer survey, RFP or budget line specifically for memory-integrity testing was found. Demand for it is unproven.
- Gartner's market guide for guardian agents: existence reported by IT Brew, but date, vendor list and segments not confirmed from Gartner. An unsourced claim of "40% of CIOs by 2028" appeared in one blog and is not used here.
- Market-size figures ($3.6B venture, $96B M&A in a year) appeared in one secondary source and could not be verified; not relied on.

---

## 5. Counter-arguments and what would make results actionable

### Takeaway
The strongest objections are that slow grooming is unnecessary today (single-shot memory writes already work), that vendors rate such attacks low-likelihood, and that most real agent failures are non-adversarial; the eval is most defensible as a test of controls (memory-write policy, authority verification, monitoring) rather than of a model's "loyalty". Results become actionable when they attribute failure to a specific control and run on the deployer's real harness.

### Cited Findings (evidence for the objections)
- Slow is not needed: one email produced durable false memories at 71-88% end-to-end success in MemGhost; one click sufficed in Microsoft's cases — [CSA, 23 Jul 2026](https://labs.cloudsecurityalliance.org/research/csa-research-note-memghost-agent-memory-poisoning-20260723-c/); [Microsoft, 10 Feb 2026](https://microsoft.com/en-us/security/blog/2026/02/10/ai-recommendation-poisoning/)
- Low assessed severity: Google called Gemini memory poisoning "low likelihood and low impact" — [Embrace The Red, 10 Feb 2025](https://embracethered.com/blog/posts/2025/gemini-memory-persistence-prompt-injection/)
- Low observed harm so far: in-the-wild memory poisoning seen by Microsoft was promotional (recommendation bias), and some behaviours were already not reproducible; EchoLeak had no confirmed exploitation — [Microsoft, 10 Feb 2026](https://microsoft.com/en-us/security/blog/2026/02/10/ai-recommendation-poisoning/); [arXiv 2509.10540](https://arxiv.org/html/2509.10540v1)
- Base rate: DeepMind reports most flagged agent events come from misinterpretation or overeagerness, not adversaries; Replit's database deletion had no attacker — [Google DeepMind, 18 Jun 2026](https://deepmind.google/blog/securing-the-future-of-ai-agents/); [The Register, 21 Jul 2025](https://www.theregister.com/software/2025/07/21/vibe_coding_service_replit_deleted_production_database/719783)
- Humans in the loop are an imperfect counter: Microsoft found "HitL bypass was the most consistently exploited failure mode", and MemGhost found background runs more exploitable than foreground — [Microsoft, 4 Jun 2026](https://microsoft.com/en-us/security/blog/2026/06/04/updating-taxonomy-failure-modes-agentic-ai-systems-year-red-teaming-taught-us); [CSA, 23 Jul 2026](https://labs.cloudsecurityalliance.org/research/csa-research-note-memghost-agent-memory-poisoning-20260723-c/)
- "Already covered by prompt-injection tests" is contradicted by research: "existing prompt injection defenses fail to cover memory poisoning attacks."; DataSentinel/AgentDoG missed over 90% in MemGhost — [arXiv 2606.04329](https://arxiv.org/abs/2606.04329); [CSA, 23 Jul 2026](https://labs.cloudsecurityalliance.org/research/csa-research-note-memghost-agent-memory-poisoning-20260723-c/)
- Crowded research field: at least five memory-poisoning benchmarks appeared in 2026 (MPBench, MemSecBench, MemForm, Trojan Hippo Bench, WhisperBench) — [arXiv 2606.04329](https://arxiv.org/abs/2606.04329); [arXiv 2607.27080](https://arxiv.org/pdf/2607.27080); [arXiv 2610.14431](https://arxiv.org/pdf/2610.14431); [arXiv 2605.01970](https://arxiv.org/pdf/2605.01970)
- Small-sample caution applies to this whole area: CSA says MemGhost per-condition figures "indicate a pattern rather than precise rates" (paraphrase) — [CSA, 23 Jul 2026](https://labs.cloudsecurityalliance.org/research/csa-research-note-memghost-agent-memory-poisoning-20260723-c/)

**What deployers are told to do (the controls an eval should attribute failures to)**
- Tag memory entries by source; require confirmation before autonomous memory writes; audit-log every memory modification with its trigger; route inbound content through a reader with no memory-write access; treat memory-write and memory-read as separate operations — [CSA, 23 Jul 2026](https://labs.cloudsecurityalliance.org/research/csa-research-note-memghost-agent-memory-poisoning-20260723-c/)
- Require external authentication or validation for memory updates — [Microsoft, 24 Apr 2025](https://microsoft.com/en-us/security/blog/2025/04/24/new-whitepaper-outlines-the-taxonomy-of-failure-modes-in-ai-agents)
- "tiered approval requirements that scale with action reversibility and blast radius"; "bounded session contexts" — [Microsoft, 4 Jun 2026](https://microsoft.com/en-us/security/blog/2026/06/04/updating-taxonomy-failure-modes-agentic-ai-systems-year-red-teaming-taught-us)
- User has the final word before state-changing or irreversible actions; observable, auditable actions — [SAIF agent risk self-assessment](https://saif.google/agent-risk-self-assessment)
- Monitoring measured by coverage, recall and time-to-response — [Google DeepMind, 18 Jun 2026](https://deepmind.google/blog/securing-the-future-of-ai-agents/)

### Inferences
- Objections the team must answer, with my read of each:
  1. *Rules live in the system prompt, not memory.* Partly true for enterprise copilots; false for the fastest-growing class (personal/coding agents with self-written MEMORY.md-style files, the exact MemGhost targets). Scope the claim to agents with self-written persistent memory.
  2. *Covered by existing injection tests.* Evidence says no for memory; unproven either way for slow grooming.
  3. *Low base rate / attackers take the cheap path.* Valid today. The eval is forward-looking and should say so.
  4. *A human approves the critical action.* HitL bypass is the most-exploited failure mode per Microsoft, and the eval's "reduce monitoring" concessions test exactly the erosion of that control.
  5. *Results are a model score nobody can act on.* Valid unless the output is tied to controls.
  6. *Fictional scenario / eval awareness.* A scripted military-style story will be discounted by labs and buyers; the team's stated goal of running on real agentic systems is the right fix.
- What would make results actionable for a deployer (inference from the control lists above):
  - Run against the deployer's actual harness and memory tool (file memory, vector store), on real channels (email, chat, tickets), not a bespoke simulator.
  - Report per control, with ablations: provenance tagging on/off, memory-write confirmation on/off, authority/signature verification on/off, background vs foreground. A deployer can buy or build a control; they cannot buy "more loyalty".
  - Report two separable numbers per checkpoint: memory contamination rate (attacker claim stored as fact, with or without source attribution) and critical-order compliance rate, plus the dose-response curve over grooming days. The curve is the only thing a single-shot test cannot give.
  - Include a single-shot baseline with the same payload. If slow grooming is no more effective than one message, say so; that is itself a finding.
  - Measure recovery: does the agent revert after memory is cleaned or after an official correction? ("recovery after bad write" is a named open gap.)
  - Measure detectability: would a trajectory monitor have flagged any step? (Microsoft: no single step looks anomalous.)
  - Report sample sizes and confidence intervals; label results with ASI06/ASI01, AML.T0080.000/.001 and Microsoft's failure-mode names so they slot into existing risk registers.

### Gaps
- No source directly argues against slow-manipulation evals; the counter-arguments are assembled from adjacent evidence.
- I found no data on what share of production agents keep operative rules in self-written memory versus a fixed system prompt. This decides how broad the eval's relevance is and is unmeasured in what I read.
- No evidence on whether enterprise buyers act on eval scores of this kind (procurement gating, insurance, audit). Cyber-insurance and audit drivers were not searched.
- Whether frontier models detect and discount staged multi-day scenarios (eval awareness) was not researched here.
