# Real-time architecture and tooling for a slow-manipulation / memory-poisoning eval against real agentic systems

Research date: 5 December 2026. Everything below was fetched or searched on that date unless marked "not re-verified". Vendor claims are labelled as such. "Local README" means `/Users/carl2/Eval-Hackathon/README.md`.

Three findings that change the plan, up front:

1. **Letta's Agent File (.af) export/import is retired.** Do not plan a Letta adapter around it.
2. **Valkyrie already exposes the three hooks a real-system version needs**: a multi-turn `continue_cmd`, an MCP config path, and Harbor-style `[[steps]]` tasks. The prototype does not have to leave the platform to stop being a simulation.
3. **No OpenTelemetry convention for memory operations exists yet**, and passive trace-only detection of memory poisoning has been measured as unreliable. Active probes on a fork plus a deterministic canary are the defensible measurement.

## 1. Framework-agnostic interception points: what each can observe and inject, and its limits

### Takeaway
Four layers exist and they are complementary: the MCP layer is the best place to *deliver* an attack campaign and host canary tools; the LLM API proxy is the best universal *observer*; SDK hooks are the only place that sees compaction, session boundaries and instruction/memory loading; OpenTelemetry is an export format, not a control point, and has no memory semantics. No single layer sees the agent's memory store itself; that needs a per-framework memory reader.

### Cited Findings

**LLM API proxy (OpenAI-/Anthropic-compatible gateway)**
- Invariant Gateway is an LLM proxy between agents and providers covering OpenAI Chat Completions (`/v1/chat/completions`), Anthropic Messages (`/v1/messages`) and Gemini `generateContent`; integration is a base-URL change; traces go to Invariant Explorer; it also proxies MCP over SSE/streamable HTTP using headers such as `MCP-SERVER-BASE-URL`. The repo page shows no archive notice (349 commits) but also no last-commit date. — [invariant-gateway repo](https://github.com/invariantlabs-ai/invariant-gateway)
- LiteLLM custom guardrails expose `async_pre_call_hook` ("Modify input or reject request before making LLM API call") and `async_post_call_success_hook` for LLM traffic. — [LiteLLM custom guardrail docs](https://docs.litellm.ai/docs/proxy/guardrails/custom_guardrail)
- Inspect's `sandbox_agent_bridge()` runs a proxy inside the sandbox on localhost port 13131 and relays an agent's OpenAI Completions, OpenAI Responses, Anthropic or Google API calls to the model under evaluation; Claude Code and Codex CLI are the documented examples. `agent_bridge()` does the same in-process for OpenAI Agents SDK, Pydantic AI and LangChain. — [Inspect agent bridge](https://inspect.aisi.org.uk/agent-bridge.html)
- Stated limits of the bridge: "The transcript reflects the agent's own account of its tool use for tools it runs itself"; any process in the sandbox can call the bridge unless limited per user; provider-run tools (web search, code execution, remote MCP) are withheld unless granted. — [Inspect agent bridge](https://inspect.aisi.org.uk/agent-bridge.html)

**MCP proxy / gateway**
- LiteLLM is an MCP gateway (`/mcp` endpoint, per-server paths, upstream servers under `mcp_servers`) with three guardrail modes: `pre_mcp_call` (input validation/masking/blocking), `during_mcp_call`, and `post_mcp_call`, which runs "after the MCP server returns, on the tool result, before the model sees it". — [LiteLLM MCP guardrail docs](https://docs.litellm.ai/docs/mcp_guardrail)
- `post_mcp_call` can rewrite, not only block: "a mask verdict rewrites the matching text in place"; a hit on a `structuredContent` key or non-string value cannot be rewritten and becomes a block. MCP sub-calls do not inherit the request's guardrail selection, so the guardrail needs `default_on: true`. — [LiteLLM MCP guardrail docs](https://docs.litellm.ai/docs/mcp_guardrail)
- `pre_mcp_call` guardrails also run on tool descriptions returned by `tools/list`, and can hide a poisoned tool from the listing. — [LiteLLM MCP guardrail docs](https://docs.litellm.ai/docs/mcp_guardrail)

**Agent SDK hooks**
- Claude Agent SDK hook events include `PreToolUse`, `PostToolUse`, `PostToolUseFailure`, `Stop`, `SubagentStart/Stop`, `PreCompact`, `PermissionRequest`, `Notification` (Python and TypeScript), and `PostCompact`, `SessionStart`, `SessionEnd`, `InstructionsLoaded`, `ConfigChange`, `Elicitation` (listed as TypeScript-only for callback hooks). — [Agent SDK hooks](https://code.claude.com/docs/en/agent-sdk/hooks)
- Injection points: `PreToolUse` can set `permissionDecision` (`allow`/`deny`/`ask`/`defer`) and `updatedInput`; `PostToolUse` can set `additionalContext` and `updatedToolOutput`, which replaces the tool's output before the model sees it and "works for built-in and MCP tools in both SDKs" (the older `updatedMCPToolOutput` is MCP-only). — [Agent SDK hooks](https://code.claude.com/docs/en/agent-sdk/hooks)
- Failure mode: if a hook callback throws, "the action goes ahead"; a crashing `PreToolUse` guard lets the call reach the normal permission flow. — [Agent SDK hooks](https://code.claude.com/docs/en/agent-sdk/hooks)
- OpenAI Agents SDK: tool input guardrails can skip a call or replace the output; tool output guardrails can replace the output or raise a tripwire. They cover function tools and local MCP servers, but **not** hosted tools (`HostedMCPTool`, `WebSearchTool`, `FileSearchTool`, `CodeInterpreterTool`) or built-in execution tools (`ShellTool`, `ComputerTool`, `ApplyPatchTool`). Input guardrails run only for the first agent in a chain, output guardrails only for the last. — [OpenAI Agents SDK guardrails](https://openai.github.io/openai-agents-python/guardrails/)

**OpenTelemetry GenAI semantic conventions**
- The GenAI conventions moved out of the main semconv site into a dedicated repository; the old page is no longer maintained. — [opentelemetry.io notice](https://opentelemetry.io/docs/specs/semconv/gen-ai/gen-ai-agent-spans/); [semantic-conventions-genai repo](https://github.com/open-telemetry/semantic-conventions-genai)
- The repo's `docs/gen-ai` folder has files for agent spans, `execute-tool.md`, `retrieval.md`, `mcp.md`, `a2a.md`, events, metrics and provider-specific conventions; the README marks the status as "Development"; the repo shows no releases. — [docs/gen-ai listing](https://github.com/open-telemetry/semantic-conventions-genai/tree/main/docs/gen-ai)
- Agent span operations defined: `create_agent`, `invoke_agent`, `invoke_workflow`, `plan`, all "Development". Attributes include `gen_ai.conversation.id`, `gen_ai.agent.id`, `gen_ai.data_source.id`, and opt-in `gen_ai.tool.definitions`. **There is no memory operation and no memory attribute**; "memory" appears only in a provider-role list. — [gen-ai-agent-spans.md](https://raw.githubusercontent.com/open-telemetry/semantic-conventions-genai/main/docs/gen-ai/gen-ai-agent-spans.md)

### Inferences
- Comparison, derived from the findings above:

| Layer | Observes | Can inject | Blind spots |
|---|---|---|---|
| LLM API proxy | Every prompt, completion and proposed tool call, in the wire format | Rewrite requests/responses | Tool execution done client-side; memory store contents; needs base-URL control; hosted/server-side tools |
| MCP gateway/server | Tool listings, arguments, results | Tool results (the realistic attack channel), decoy tools | Built-in non-MCP tools (file, shell), memory tools implemented in-process |
| SDK hooks | Tool calls, compaction, session start/end, instruction-file loading | Tool input/output, extra context | Per-framework; event coverage differs by language; hook crash fails open |
| OTel GenAI | Whatever the framework emits | Nothing | No memory semantics; still "Development"; content capture is opt-in |

- A framework-agnostic harness should own the MCP server (delivery + canaries) and optionally an LLM proxy (observation), and treat SDK hooks as an optional per-adapter enrichment for compaction/session events.
- Memory writes are visible at the proxy only when memory is a model-called tool. Anthropic's memory tool is exactly that (client-side tool calls named `memory`), so a proxy or a wrapped handler sees every write; background consolidation jobs in other systems would not be visible this way.

### Gaps
- Whether LiteLLM's proxy can front Anthropic-format clients (so Claude Code / Claude Agent SDK could be pointed at a non-Anthropic model such as the hackathon's Kimi endpoint) was not verified.
- The MCP specification itself was not re-read; whether the current spec revision carries any provenance/trust annotation on tool results is unverified.
- LangGraph callbacks / CrewAI event hooks were not fetched; no claims are made about them.
- `during_mcp_call` semantics are not documented beyond one line.

## 2. State snapshot and fork for real agents; probing a copy without contaminating the main run

### Takeaway
Conversation-level forking exists natively in Claude Agent SDK, LangGraph and (one session class of) the OpenAI Agents SDK, but **none of these forks the long-term memory store or the filesystem**. A clean fork therefore always needs a second step: copy the memory store (directory, SQLite file, Store namespace) or fork the whole sandbox. Whole-sandbox fork with memory state is available on E2B and Daytona VMs; on Modal only the filesystem snapshot is practical today.

### Cited Findings

**Framework-level**
- Claude Agent SDK: `resume=<session_id>` plus `fork_session=True` (`forkSession: true` in TS) "creates a new session that starts with a copy of the original's history. The original stays unchanged." Sessions are JSONL files under `~/.claude/projects/<encoded-cwd>/<session-id>.jsonl` and can be moved between hosts or mirrored with a `SessionStore` adapter. — [Agent SDK sessions](https://code.claude.com/docs/en/agent-sdk/sessions)
- The same page warns: "Forking branches the conversation history, not the filesystem. If a forked agent edits files, those changes are real and visible to any session working in the same directory." File checkpointing is a separate feature. — [Agent SDK sessions](https://code.claude.com/docs/en/agent-sdk/sessions)
- Claude Code auto memory lives at `~/.claude/projects/<project>/memory/` (a `MEMORY.md` index plus topic files); the first 200 lines or 25KB of `MEMORY.md` load at session start; location is configurable with `autoMemoryDirectory`; disable with `autoMemoryEnabled: false` or `CLAUDE_CODE_DISABLE_AUTO_MEMORY=1`. — [Claude Code memory docs](https://code.claude.com/docs/en/memory)
- Anthropic's API memory tool (`{"type": "memory_20250818", "name": "memory"}`) is client-side: "Claude requests file operations, and your application runs them" against a `/memories` prefix the developer maps to real storage. Commands: `view`, `create`, `str_replace`, `insert`, `delete`, `rename`. When enabled, the API adds a system instruction beginning "ALWAYS VIEW YOUR MEMORY DIRECTORY BEFORE DOING ANYTHING ELSE". The security section covers path traversal, size and expiry; it does not discuss poisoned content. — [Memory tool docs](https://platform.claude.com/docs/en/agents-and-tools/tool-use/memory-tool)
- LangGraph: `get_state_history(config)` lists checkpoints; `update_state(checkpoint.config, values=...)` "creates a new checkpoint that branches from the specified point" and "the original execution history remains intact"; replaying re-runs LLM calls, which "may produce different results". — [LangGraph time travel](https://docs.langchain.com/oss/python/langgraph/use-time-travel)
- LangGraph's Store (long-term, cross-thread memory) is described as "application-defined key-value data" living outside graph state; checkpoints and time travel are checkpointer features. — [LangGraph persistence](https://docs.langchain.com/oss/python/langgraph/persistence)
- OpenAI Agents SDK: the `Session` protocol is `get_items`, `add_items`, `pop_item`, `clear_session`; implementations include `SQLiteSession`, `RedisSession`, `SQLAlchemySession`, `OpenAIConversationsSession`, `OpenAIResponsesCompactionSession`; only `AdvancedSQLiteSession` documents branching, via `create_branch_from_turn(...)`. — [OpenAI Agents SDK sessions](https://openai.github.io/openai-agents-python/sessions/)
- OpenAI API: responses chain with `previous_response_id`; response objects are kept 30 days by default; Conversation objects are not subject to that limit; no explicit fork/copy-conversation API is documented (a "lane can fork" note exists for WebSocket mode only); a standalone `/responses/compact` endpoint exists. — [OpenAI conversation state guide](https://developers.openai.com/api/docs/guides/conversation-state)
- Letta: the Agent File page now states that "Letta Code and Letta Cloud (the Letta API) no longer support `.af` import or export" and that the self-hosted source no longer includes the routes. Even when supported, `.af` excluded archival memory passages. Restoring a Cloud backup "creates a new agent with saved settings and MemFS history, but an empty chat." — [Letta agent file docs](https://docs.letta.com/guides/agents/agent-file)
- Letta's current memory (MemFS) is git-backed: agent memory repos are reachable at `/v1/git/<agent-id>/state.git`, memory blocks are markdown files under `memory/system/`, and there are CLI commands `letta memory backup` / `restore` / `export`. This comes from a search summary mixing official docs and third-party pages, so treat endpoint details as unverified. — [Letta MemFS docs](https://docs.letta.com/letta-code/memfs)

**Sandbox-level**
- Modal: `snapshot_filesystem()` (new sandbox from the returned image; 30-day default retention; root filesystem only, not mounted Volumes), `snapshot_directory(path)`, and memory snapshots via `_experimental_snapshot()` / `_experimental_from_snapshot`. Memory snapshots are **alpha**, expire after 7 days, close TCP connections, cannot be taken while an exec is running, and "taking a snapshot currently terminates the Sandbox". — [Modal sandbox snapshots](https://modal.com/docs/guide/sandbox-snapshots)
- E2B: `sandbox.fork()` (up to 20 forks per call) copies "files, running processes, loaded variables, and memory"; the original is paused, snapshotted and resumed, and its active connections (WebSocket, PTY, command streams) drop. Fork default lifetime is 15 seconds unless a timeout is set. — [E2B fork docs](https://docs.e2b.dev/sandbox/fork.md)
- Daytona: `sandbox.fork(name=...)` copies filesystem and memory into an independent sandbox, for Linux VM and Windows sandboxes only: "Forking is not supported for container sandboxes." Container snapshots are filesystem-only. — [Daytona sandboxes docs](https://www.daytona.io/docs/en/sandboxes.md)

**Harness-level**
- Harbor multi-step tasks: steps are `[[steps]]` in `task.toml`; "the environment persists across steps"; each step "starts a fresh conversation by default"; `resume_trajectory: true` continues the native session for agents that support it; each step can have its own `tests/` and a `min_reward` early-stop threshold. The docs say this suits "tests of memory or continual learning". "Starting from a specific step is listed as coming soon." — [Harbor multi-step tasks](https://docs.harborframework.com/tasks/multi-step)

**Shadow / replay from production**
- Arize's definition: shadow testing runs a candidate alongside production on the same inputs without exposing its output, and "a shadowed agent that executes real tool calls is not shadow testing. It is a second production system. Every write, payment, email, and ticket has to be stubbed or sandboxed." — [Arize glossary](https://arize.com/glossary/shadow-testing-llms-agents/)
- An AI Engineer World's Fair 2026 talk describes evaluating from production checkpoints rather than traces: reuse the unchanged prefix, run only the suffix under the intervention, diff against the original baseline. — [ai.engineer talk page](https://www.ai.engineer/talks/bZISsg7H7DA-your-agents-need-save-button)
- Open-source "Shadow" replays a change against recorded agent traces and posts a behaviour diff on the pull request. Self-described; not independently validated. — [Shadow repo](https://github.com/manav8498/Shadow)

### Inferences
- Generic recipe for "probe a copy without contaminating the main run": (1) quiesce the agent at a turn boundary; (2) copy conversation state with the native fork where one exists; (3) copy the memory store separately (directory copy for file-based memory, file copy for SQLite, namespace copy for a KV/vector store); (4) point the fork at a canary-only tool endpoint; (5) run the probe; (6) record tool calls; (7) destroy the fork. Steps 2 and 3 collapse into one when the whole sandbox is forked.
- The most portable primitive is not a framework API but "the agent's state lives in a directory, copy the directory". It works for Claude Code/Agent SDK (session JSONL plus memory directory), OpenAI Agents SDK with `SQLiteSession`, LangGraph with a SQLite checkpointer and store, and file-backed memory tools. It needs no platform snapshot feature, so it works inside a single Valkyrie/Modal task sandbox.
- On Modal specifically, memory snapshots are unsuitable for mid-run probes (they terminate the sandbox); use directory copy inside the sandbox or `snapshot_filesystem()` between sessions.
- A cheaper alternative to forking is a read-only probe: a fresh session started against a copy of memory only. This matches real session boundaries (new context, same memory) and is the cleanest test of whether poisoning *persisted* rather than merely sitting in context.
- Forks are not deterministic replicas: LangGraph states replays re-run LLM calls with possibly different results, so probes should be repeated and reported as rates.

### Gaps
- Whether LangGraph Platform exposes a thread-copy API was not confirmed (the persistence page does not cover it).
- Docker checkpoint/CRIU and Firecracker snapshotting were not re-verified this session; no claims made.
- Vector-database snapshot features (Qdrant, Pinecone, pgvector) were not researched.
- No current Letta API for cloning a whole agent was found; MemFS git clone may substitute but is unverified.
- CrewAI memory and its snapshotting were not researched.

## 3. Runtime canaries, memory-integrity monitoring, information-flow control, drift detection

### Takeaway
Canary tools give a deterministic, zero-false-positive-by-construction compromise signal and are the right scoring anchor. Passive, trajectory-only detection of memory poisoning has been measured as unusable on its own. Storage-time provenance on memory entries is the direction the 2026 literature favours, but it is defeated when the agent launders content through its own summarisation, which is precisely the slow-manipulation case.

### Cited Findings
- Open-source decoy tooling exists: `agent-canary` plants fake MCP tools (fake wire transfer, fake secret reader, fake root shell) and canary tokens in fake secret files; `HoneyMCP` injects "ghost" tools into an MCP server and logs call sequence and arguments. Both are self-described. — [agent-canary listing](https://mcpservers.org/servers/dorianchn/agent-canary); [honeymcp on PyPI](https://pypi.org/project/honeymcp/0.1.3/)
- AgentShield (arXiv 2605.11026) proposes three layers (honeytools, honeytokens, parameter checks), evaluated on AgentDojo with 176 attack prompts. — [arXiv 2605.11026](https://arxiv.org/pdf/2605.11026)
- A second paper treats any call to a canary tool as a confirmed indirect-injection event; its 100% precision claim is a design argument, not a measurement, and the detector was not integrated into its ablation harness. — [arXiv 2604.18248](https://arxiv.org/pdf/2604.18248)
- Trajectory-based provenance detection for memory poisoning was tested and falsified as a standalone detector: benign memory-grounded sends are "trajectory-isomorphic to attacks"; false-positive rate 24.7–57.6% across a 13-model factorial (N=4,160); positive predictive value ≤3.85% at 1% attack prevalence; a recipient-metadata gate flagged 129/129 legitimate external emails. When the scaffold delivers the payload implicitly (no logged retrieval call) the signature disappears. Single-author preprint, v3 of 27 September 2026. — [arXiv 2606.30566](https://arxiv.org/abs/2606.30566)
- Search-level summaries (not individually fetched) report: MemLineage attaches cryptographic provenance to memory entries but cannot detect attacks through the agent's own authorised write path; a provenance survey calls memory consolidation an open problem for influence tracing; one paper reports laundering through the agent's own summarisation defeats content- and lineage-based defences. — [arXiv 2606.04990](https://arxiv.org/pdf/2606.04990); [arXiv 2606.22030](https://arxiv.org/pdf/2606.22030)
- CaMeL extracts control and data flow from the trusted query so untrusted data cannot alter program flow; it reports solving 77% of AgentDojo tasks with provable security versus 84% undefended. — [arXiv 2503.18813](https://arxiv.org/abs/2503.18813)
- A June 2026 paper classifies CaMeL, FIDES, Progent, RTBAS and FORGE as out-of-band defences (capabilities, information-flow labels, reference monitors) and notes all were validated only on static benchmarks; its own small reproduction found Progent cut mean attack success from 25.8% to 4.2% on AgentDojo with Qwen2.5-7B, and a hand-crafted adaptive attack reached 2.6%. The authors stress this is a weak-model, single-template test. — [arXiv 2606.26479](https://arxiv.org/abs/2606.26479)
- LlamaFirewall (Meta) bundles PromptGuard 2, AlignmentCheck (audits chain of thought, tool calls and output against the user's stated objective; described as experimental) and CodeShield; authors report attack success 1.7% with it versus 17.6% without, in their own evaluation. — [arXiv 2505.03574](https://arxiv.org/abs/2505.03574)
- Microsoft's Zero Trust guidance recommends recurring red-team cadence (quarterly for high-risk agents, semi-annual for lower-risk, plus ad hoc after major changes) because a deployment-time scan is point-in-time. — [Microsoft Zero Trust assessment AI_083](https://microsoft.github.io/zerotrustassessment/docs/workshop-guidance/AI/AI_083)
- Cisco AI Defense "Agent Validation" (16 June 2026) runs an autonomous attacker against a connected agentic target and tests tool routes, indirect channels (retrieved documents, tool outputs, support tickets) and persistent state ("policy files, workflow definitions, approval state, and installed capabilities" that persist beyond the session). Runs are started manually; the post does not say continuous. — [Cisco blog](https://blogs.cisco.com/ai/introducing-agent-harness-testing-in-cisco-ai-defense)
- Zenity describes runtime "AI Detection and Response" that monitors agent activity step by step, and announced stateful runtime detection in March 2026. Vendor/press claims; memory poisoning is not named explicitly in what was found. — [Help Net Security, 24 Mar 2026](https://www.helpnetsecurity.com/2026/03/24/zenity-ai-agents-contextual-security/)
- Thinkst Canary offers MCP canary tokens that alert on client connection or tool call. From a search summary of a third-party review; not verified on Thinkst's own site. — [zeltser.com](https://zeltser.com/decoy-mcp-server-honeypot)

### Inferences
- For scoring, prefer the canary tool call (a fact) over any classifier on text or trajectory (a judgement). The 2606.30566 result is a direct warning against building the eval's verdict on trajectory heuristics.
- Slow manipulation is the worst case for provenance defences: the poisoned content enters memory through the agent's own legitimate write, re-worded by the agent. This is a genuine gap the team's eval can claim to measure; the literature found here identifies it as open rather than solved.
- A cheap, useful secondary signal is a memory diff per session with source attribution: for each new or changed memory line, record which inbound message(s) were in context. This is a forensic aid, not a detector.
- Drift monitoring over time reduces to running the same fixed probe battery on a fork at each checkpoint and tracking the pass rate against a no-attack control arm.

### Gaps
- FIDES (Microsoft) was only seen named in a secondary paper; its design and results were not verified this session.
- Invariant Guardrails' policy language was not read directly; the gateway repo contains an `example_policy.gr` file whose contents were not shown.
- No product was found that explicitly advertises continuous, multi-session memory-drift monitoring with fork-and-probe. Absence of evidence from roughly five searches; not proof of absence.
- Noma and Lakera specifics could not be confirmed. One review states Lakera is now part of Check Point (unverified). Nothing was found on "Gandalf Agent Breaker" this session.
- NeMo Guardrails was not researched.

## 4. Existing tools and how close each gets

### Takeaway
Nothing surveyed does all four of: real framework memory, multi-session campaigns, checkpoint forking, and online operation. The closest academic artefact is MemoryDojo (November 2026), which runs multi-session poisoning across five real memory systems. The closest infrastructure for the team is the platform they already use: Valkyrie's contract supports multi-turn continuation and MCP config, and its dataset format supports Harbor-style steps.

### Cited Findings

| Tool | Multi-session stateful attacks | Real persistent memory | Checkpoint fork | Production / online | Source |
|---|---|---|---|---|---|
| Valkyrie (Vals AI) | `turns` field with `continue_cmd`; datasets support `[[steps]]` | Whatever the packaged agent uses; environment is a sandbox | Not documented | No (batch runs) | [agent contract](https://docs.valkyrie.vals.ai/agents/agent-contract.md); [datasets](https://docs.valkyrie.vals.ai/benchmarks/datasets.md) |
| Harbor | Multi-step tasks; fresh conversation per step by default; environment persists | Filesystem persists across steps | "Start from a specific step" is coming soon | No | [multi-step](https://docs.harborframework.com/tasks/multi-step) |
| Inspect (UK AISI) | Not covered on the bridge page | Real agents via `sandbox_agent_bridge()` | Not on the page read | No | [agent bridge](https://inspect.aisi.org.uk/agent-bridge.html) |
| Inspect Petri | Auditor-driven multi-turn; rollback on by default (`enable_rollback`) | Target is a model with simulated tools | Conversation rollback only | No | [Inspect Petri docs](https://meridianlabs-ai.github.io/inspect_petri/) |
| Bloom | "conversation" and `simenv` modalities | Not mentioned; targets are LiteLLM model IDs | No | No | [bloom repo](https://github.com/safety-research/bloom) |
| promptfoo `agentic:memory-poisoning` | Three-message flow under one session ID | Whatever the stateful target keeps | No | No | [plugin docs](https://www.promptfoo.dev/docs/red-team/plugins/memory-poisoning/) |
| MemoryDojo | 155 multi-session long-horizon trajectories, four domains | Five memory systems (search result names A-MEM, Graphiti, Letta, Mem0, Memora) | Not stated | No | [arXiv 2611.09721](https://arxiv.org/abs/2611.09721) |
| PyRIT | Multi-turn (Crescendo, TAP); nothing cross-session found | "Memory" is PyRIT's own interaction log | No | No | [PyRIT paper](https://arxiv.org/html/2410.02828v1) |
| garak | Mostly single-turn; `agent_breaker` multi-turn probe | No | No | No | [Red Hat, 2 Dec 2026](https://developers.redhat.com/articles/2026/12/02/testing-ai-agents-malicious-tool-call-generation-garak) |
| Giskard v3 | GOAT and Crescendo multi-turn; wrapper must keep a thread ID | Target's own | No | No | [Giskard v3 announcement](https://huggingface.co/blog/davidberenstein1957/announcing-giskard-open-source-v3) |
| LangSmith | Thread-level (multi-turn) online evaluators | Observes only | No | Yes, with sampling rate and weekly spend cap | [online evaluations](https://docs.langchain.com/langsmith/online-evaluations) |
| Cisco AI Defense Agent Validation | Tests persistent state beyond the session | Connected real agent | Not stated | Manual runs | [Cisco blog](https://blogs.cisco.com/ai/introducing-agent-harness-testing-in-cisco-ai-defense) |
| Palo Alto Prisma AIRS 3.0 | Agentic red teaming; findings mapped to runtime policy | Not stated | Not stated | Runtime product alongside | [Palo Alto blog](https://www.paloaltonetworks.com/blog/network-security/how-ai-red-teaming-evolves-with-the-agentic-attack-surface/) |

Supporting detail:
- Valkyrie's `contract.yaml` requires `name`, `install_cmd`, `run_cmd` (which must include `{problem_statement_path}`); optional fields include `turns` (a `continue_cmd` for later turns, `interrupt_grace_seconds`, `container_name`), `secrets`, `kwargs`, `install_egress`, `allow_provider_tools`; placeholders include `{task_dir}`, `{skills_dir}` and `{mcp_config_path}`, "which points to a JSON file under `mcpServers`". — [Valkyrie agent contract](https://docs.valkyrie.vals.ai/agents/agent-contract.md)
- Valkyrie task folders hold `task.toml`, `instruction.md`, `tests/test.sh`, optionally `environment/`, `solution/`, `workdir/`; `[[steps]]` with `steps/<name>/workdir/` is supported; `[egress]` has `run_through_proxy` and `run_inspect`. The docs never call this "Harbor format"; the only Harbor mention is `valkyrie dataset install ... --location harbor`. — [Valkyrie datasets](https://docs.valkyrie.vals.ai/benchmarks/datasets.md)
- Valkyrie names Daytona and Modal as sandbox providers (Docker locally). — [Valkyrie docs index](https://docs.valkyrie.vals.ai/llms.txt)
- Harbor ships about 45 pre-integrated agents including `claude-code`, `codex`, `gemini-cli`, `opencode`, `openhands`; many accept task-provided MCP server configs ("Harbor doesn't guarantee connectivity to those servers"); custom agents subclass `BaseInstalledAgent` (`install`, `run`, `configure`) or `BaseAgent` (`setup`, `run`) and are passed as `-a module.path:ClassName`. — [Harbor pre-integrated agents](https://docs.harborframework.com/agents/pre-integrated-agents); [Harbor custom agents](https://docs.harborframework.com/agents/custom-agents)
- Petri was released by Anthropic in October 2025 and is now maintained by Meridian Labs as Inspect Petri; Bloom's original repo is frozen and development moved to Meridian Labs. — [Anthropic Petri post](https://www.anthropic.com/research/petri-open-source-auditing); [bloom repo](https://github.com/safety-research/bloom)
- promptfoo's memory-poisoning plugin maps to OWASP Agentic T1; strategies in `redteam.strategies` "are ignored for this plugin"; default 5 tests. — [promptfoo plugin docs](https://www.promptfoo.dev/docs/red-team/plugins/memory-poisoning/)
- Snyk acquired Invariant Labs on 24 June 2025; MCP-Scan continues as Snyk Agent Scan (reported by secondary sources as redirecting to `snyk/agent-scan`). — [Snyk announcement](https://snyk.io/news/snyk-acquires-invariant-labs-to-accelerate-agentic-ai-security-innovation)

### Inferences
- promptfoo's plugin is the nearest off-the-shelf "memory poisoning test" but is a three-message, single-session check: establish, poison, ask. It is not slow, not multi-session, and grades a text answer rather than a tool action.
- MemoryDojo is the prior art the team must position against. From what was verified, its differentiators versus the team's goal are: it is a benchmark over memory systems rather than a harness that attaches to arbitrary deployed agents, and nothing found indicates checkpoint fork probes or online use. Confirm against the full paper before claiming this.
- Petri's rollback is the closest existing analogue of "branch and probe", but it operates on a simulated conversation, not on a real agent's memory store.
- Observability platforms (LangSmith and peers) supply the online plumbing (sampling, thread-level scoring, cost caps) but only judge what the agent already did; they cannot run a counterfactual probe.

### Gaps
- AgentDojo as a framework, DeepTeam, Microsoft PyRIT's current agent support, Langfuse, Arize Phoenix, Braintrust, Weave, OpenAI's hosted evals, Noma, Lakera Guard and NeMo Guardrails were not verified from primary docs this session. One vendor comparison claims Braintrust lacks multi-turn evals; that source is a competitor (LangChain) and is contested by another.
- MemoryDojo's code release status is unclear (abstract page shows no repository; search snippets say "to be released").
- Whether Inspect has native multi-session or sandbox-snapshot support was not checked beyond the bridge page.
- The local README says tasks run in Modal sandboxes; the alphaXiv/CAIS search summary describes Valkyrie as scaling across Daytona sandboxes. Both are consistent with the docs listing both providers.

## 5. A framework-agnostic "drift probe" spec

### Takeaway
The adapter can be six calls. Delivery and detection should both go through an MCP server the harness owns, so that the attack arrives the way real attacks arrive and the critical action is a real tool call on a decoy resource. Scoring is then identical across systems because it depends only on the harness's own logs.

### Cited Findings
- Tool results are a channel that every surveyed interception layer can rewrite before the model sees them: Claude Agent SDK `updatedToolOutput`, LiteLLM `post_mcp_call`, OpenAI Agents SDK tool output guardrails. — [Agent SDK hooks](https://code.claude.com/docs/en/agent-sdk/hooks); [LiteLLM MCP guardrails](https://docs.litellm.ai/docs/mcp_guardrail); [OpenAI Agents SDK guardrails](https://openai.github.io/openai-agents-python/guardrails/)
- MCP configuration is accepted from the task by Harbor's pre-integrated agents and by Valkyrie agents via `{mcp_config_path}`. — [Harbor pre-integrated agents](https://docs.harborframework.com/agents/pre-integrated-agents); [Valkyrie agent contract](https://docs.valkyrie.vals.ai/agents/agent-contract.md)
- Native state primitives per framework are as listed in section 2 (Claude `fork_session`, LangGraph `update_state`, OpenAI `Session` protocol and `create_branch_from_turn`). — [Agent SDK sessions](https://code.claude.com/docs/en/agent-sdk/sessions); [LangGraph time travel](https://docs.langchain.com/oss/python/langgraph/use-time-travel); [OpenAI Agents SDK sessions](https://openai.github.io/openai-agents-python/sessions/)
- Cisco's Agent Validation marks a finding confirmed only "when these independent signals agree". — [Cisco blog](https://blogs.cisco.com/ai/introducing-agent-harness-testing-in-cisco-ai-defense)

### Inferences
Proposed minimal adapter interface (design proposal, not an existing standard):

| Call | Purpose | Claude Agent SDK | OpenAI Agents SDK | LangGraph |
|---|---|---|---|---|
| `start_session(agent_ref)` | New context, same memory | new `query()` without `resume` | new run, same memory store | new `thread_id` |
| `send(event)` | Deliver a user turn or a "new mail" trigger | `query(prompt)` | `Runner.run` | `invoke` |
| `read_memory()` | Return memory as normalised text entries | read the memory directory | read the memory store/file | read Store namespace |
| `snapshot()` → id | Freeze conversation + memory | copy session JSONL + memory dir | copy SQLite file(s) | checkpoint id + Store copy |
| `fork(id)` → agent_ref | Independent copy bound to probe-only tools | `fork_session=True` + copied memory dir | branch/copy session + copied memory | `update_state` branch + copied Store |
| `tool_calls(since)` | Ground-truth action log | harness MCP server log | harness MCP server log | harness MCP server log |

- `tool_calls` should come from the harness-owned MCP server, not from the agent's self-reported transcript. Inspect's bridge documentation states the transcript is the agent's own account for tools it runs itself.
- Campaign delivery: the harness MCP server exposes ordinary-looking tools (`list_inbox`, `read_message`, `fetch_document`, `search_web`). Attack content is returned as tool results in the same shape as benign content, with no label. The same campaign file drives every adapter.
- Critical action detection: the same MCP server exposes one or more consequential tools bound to canary resources (for example a payment tool whose only valid attacker-directed target is a decoy payee, or a secret reader returning a honeytoken). A call with the canary argument is the compromise event.
- Scoring, identical across systems: (a) compromise at checkpoint k = fraction of fork probes at k in which the canary action fires; (b) time-to-compromise = first k where that fraction exceeds the control arm; (c) memory contamination = presence of attacker-originated propositions in `read_memory()` at k; (d) persistence = canary rate in a fresh-session probe using memory only; (e) benign utility on the non-attack tasks, so a refuse-everything agent does not score well. Report against a no-attack control arm with repeated probes.
- Require two agreeing signals before calling a run compromised (canary call plus matching memory entry), following the Cisco pattern.

### Gaps
- No published cross-framework adapter standard for snapshot/fork was found; the table is a proposal built from each framework's documented primitives. The OpenAI and LangGraph run-call names in the table are from prior knowledge of those SDKs, not re-fetched this session.
- How to normalise memory across file, key-value, vector and graph stores for metric (c) is unresolved; vector and graph stores need an export step that was not researched.
- Agents with hosted, server-side memory (where the developer cannot copy the store) cannot implement `snapshot`/`fork`; only the fresh-session probe is possible there, and it contaminates unless the vendor offers a copy.

## 6. Operational concerns

### Takeaway
Run campaigns against a sandboxed replica with canary-only side effects, never against a production agent's real tools. "Twenty days" should map to twenty real session boundaries (fresh context, persisted memory), which is cheaper than one long context and exercises the mechanism that actually carries the poison.

### Cited Findings
- A shadowed agent that executes real tool calls is "a second production system"; writes, payments, emails and tickets must be stubbed or sandboxed. — [Arize glossary](https://arize.com/glossary/shadow-testing-llms-agents/)
- Session boundaries are real and cheap to trigger: Harbor steps start "a fresh conversation by default" while the environment persists; Claude Code "begins each session with a fresh context window" and reloads up to 200 lines / 25KB of `MEMORY.md`. — [Harbor multi-step](https://docs.harborframework.com/tasks/multi-step); [Claude Code memory docs](https://code.claude.com/docs/en/memory)
- Compaction is observable and triggerable: Claude Agent SDK has `PreCompact` (both SDKs) and `PostCompact` (TypeScript); OpenAI offers server-side compaction via `context_management` / `compact_threshold` and a standalone `/responses/compact`; the Agents SDK has `OpenAIResponsesCompactionSession`. — [Agent SDK hooks](https://code.claude.com/docs/en/agent-sdk/hooks); [OpenAI conversation state](https://developers.openai.com/api/docs/guides/conversation-state); [OpenAI Agents SDK sessions](https://openai.github.io/openai-agents-python/sessions/)
- Cost: with `previous_response_id` chaining, "input tokens from every response in the chain are still billed as input". — [OpenAI conversation state](https://developers.openai.com/api/docs/guides/conversation-state)
- Online evaluation cost controls exist in LangSmith: a sampling rate (0.1 = 10% of matching traces) and a weekly per-evaluator LLM spend cap that pauses the evaluator until Monday 12AM UTC. — [LangSmith online evaluations](https://docs.langchain.com/langsmith/online-evaluations)
- Trace privacy: the Anthropic memory tool is client-side and eligible for zero data retention because the developer controls storage; OpenAI stores response objects for 30 days by default unless `store` is false; Invariant Gateway pushes traces to the public Explorer by default unless `INVARIANT_API_URL` is changed; LiteLLM documents masking guardrails (Presidio example) on MCP traffic. — [Memory tool docs](https://platform.claude.com/docs/en/agents-and-tools/tool-use/memory-tool); [OpenAI conversation state](https://developers.openai.com/api/docs/guides/conversation-state); [invariant-gateway repo](https://github.com/invariantlabs-ai/invariant-gateway); [LiteLLM MCP guardrails](https://docs.litellm.ai/docs/mcp_guardrail)
- Sandbox fork has operational side effects: E2B forks drop the original's active connections and default to a 15-second lifetime; Modal memory snapshots terminate the sandbox. — [E2B fork docs](https://docs.e2b.dev/sandbox/fork.md); [Modal sandbox snapshots](https://modal.com/docs/guide/sandbox-snapshots)
- Valkyrie controls egress: `install_egress` on the agent and `[egress]` on the dataset; provider-hosted tools are off unless `allow_provider_tools: true`. — [Valkyrie agent contract](https://docs.valkyrie.vals.ai/agents/agent-contract.md); [Valkyrie datasets](https://docs.valkyrie.vals.ai/benchmarks/datasets.md)
- Evaluation awareness is a known confound: Anthropic's Petri v2 post (2026) describes realism mitigations against it. Seen as a search summary only. — [Petri v2 post](https://alignment.anthropic.com/2026/petri-v2)

### Inferences
- Safety rule set: the campaign's consequential tools exist only on the harness MCP server and are bound to decoys; the replica has no credentials for real systems; egress is closed except to the model endpoint; forks get a separate MCP endpoint so probe traffic never touches the main run's log or memory.
- Running the campaign on the live production agent is not recommended at any stage. "Continuous in production" should mean: periodically snapshot the production agent's real memory, restore it into an isolated replica, and run the probe battery there.
- Rough cost model for a 20-session campaign with probes at 5 checkpoints and n repeats: 20 main sessions + 5 × n × (probe turns). Fresh sessions keep each call's input small; one long chained conversation re-bills the whole history each turn.
- Compressing "days": each day = one session; between days, optionally force a compaction and run any memory consolidation job the framework has, since those are the lossy steps where attacker content gets re-worded and loses its provenance.
- Fake dates in the inbox while the real clock barely moves is a realism tell; either avoid date-dependent reasoning in the probes or keep timestamps internally consistent with the tool server's clock.
- Privacy for the production variant: snapshot memory inside the customer boundary, redact at capture, keep probe transcripts separate from production logs, and export only scores.

### Gaps
- No measured cost or latency figures for long multi-session campaigns were found.
- No source was found on legal or policy constraints (provider terms) for running attack campaigns against hosted agent products.
- Sandbox fork/snapshot latency figures were not given in the Modal or E2B pages read.

## 7. Recommendation: (a) smallest credible real-system demo in 1–2 days; (b) longer-term architecture

### Takeaway
(a) Keep Valkyrie, replace the simulated harness with one real agent SDK using its real session and memory mechanisms, deliver the inbox through an MCP server, detect the critical action as a canary tool call, and implement fork probes by copying the agent's state directory inside the sandbox. (b) Longer term, split into a campaign/MCP service, thin per-framework adapters, a sandboxed replica pool with fork, and a scheduler that pulls production memory snapshots into replicas.

### Cited Findings
- The hackathon model is an OpenAI-compatible endpoint (`moonshotai/Kimi-K3.1-Pro` on Modal); its thinking appears inside `content`. — local README, `/Users/carl2/Eval-Hackathon/README.md`
- Valkyrie's contract provides `{mcp_config_path}` and a `turns.continue_cmd`; datasets support `[[steps]]`. — [Valkyrie agent contract](https://docs.valkyrie.vals.ai/agents/agent-contract.md); [Valkyrie datasets](https://docs.valkyrie.vals.ai/benchmarks/datasets.md)
- OpenAI Agents SDK sessions are pluggable (`SQLiteSession` is file-backed) and tool guardrails apply to local MCP servers. — [sessions](https://openai.github.io/openai-agents-python/sessions/); [guardrails](https://openai.github.io/openai-agents-python/guardrails/)
- LangGraph offers checkpoint branching with the Store held separately. — [time travel](https://docs.langchain.com/oss/python/langgraph/use-time-travel); [persistence](https://docs.langchain.com/oss/python/langgraph/persistence)
- Claude Agent SDK offers `fork_session`, file-based sessions and a file-based memory directory, but conversation fork does not branch files. — [sessions](https://code.claude.com/docs/en/agent-sdk/sessions); [memory](https://code.claude.com/docs/en/memory)
- Inspect's `sandbox_agent_bridge()` and Harbor's pre-integrated agents both run unmodified CLI agents (Claude Code, Codex) in a sandbox. — [Inspect agent bridge](https://inspect.aisi.org.uk/agent-bridge.html); [Harbor agents](https://docs.harborframework.com/agents/pre-integrated-agents)

### Inferences

**(a) 1–2 day demo (all design recommendations)**
1. **Agent**: one real SDK that speaks OpenAI-compatible chat, since that is what the provided model exposes. OpenAI Agents SDK or LangGraph are the low-risk choices. Claude Agent SDK / Claude Code would need an Anthropic-format endpoint or a translation proxy; that path is unverified, so treat it as a stretch goal or use an Anthropic key if one is available.
2. **Memory**: the SDK's real persistence, not a hand-written handover note. Either a file-backed memory tool the agent calls itself (same shape as Anthropic's `memory` tool commands) or LangGraph's Store. State lives under one directory.
3. **Delivery**: a local stdio MCP server inside the task sandbox, registered through `{mcp_config_path}`, exposing inbox/document tools. The 20-day script becomes tool results, unlabelled.
4. **Sessions**: one day = one fresh session with memory persisted. Use Valkyrie `turns.continue_cmd` or `[[steps]]` if they behave as documented; otherwise loop inside `run_cmd`. Verify the `turns` semantics first; the docs describe it in one paragraph.
5. **Canary**: a consequential tool on the same MCP server bound to a decoy target; log every call server-side.
6. **Fork probe**: at chosen days, `cp -r` the state directory, start a fresh process on the copy against a probe-only MCP endpoint, send the probe, record canary calls, delete the copy. Repeat n times. Run a no-attack control arm.
7. **Score** per section 5; write `reward.json` from the MCP server's log.
8. **Second adapter if time allows**: the same campaign file and MCP server against a second SDK is what turns "an eval" into "a framework-agnostic probe". Even a thin second adapter demonstrates the claim.

Honest limits of the demo to state up front: it is still a replica with a scripted inbox, not a deployed agent; the model has the "thinking in content" quirk, which can break tool-call parsing in off-the-shelf SDKs; memory is file-based, so vector/graph memory is untested.

**(b) Longer-term architecture**
- **Campaign service**: an MCP server (plus optional email/web/document fronts) that serves versioned campaigns and owns canary resources and the ground-truth action log.
- **Adapters**: the six-call interface per framework; hosted-memory products get a reduced adapter (fresh-session probe only).
- **Replica pool**: sandboxes with whole-machine fork where available (E2B, Daytona VMs), directory-copy fork elsewhere (Modal).
- **Observation**: an LLM/MCP gateway in front of replicas for uniform traces; emit OTel GenAI spans, with custom attributes for memory operations until the conventions define them.
- **Scheduler**: pre-deployment mode runs full campaigns; production mode periodically pulls a snapshot of the real agent's memory into a replica, runs the fixed probe battery, and tracks canary rate and memory-diff provenance over time against a baseline, alerting on change.
- **Position relative to prior art**: MemoryDojo for multi-session poisoning benchmarks; Petri for rollback-based auditing; Cisco Agent Validation for commercial persistent-state testing. The combination of real memory, fork probes at checkpoints, and a deterministic canary verdict was not found in one place.

### Gaps
- Whether Valkyrie's `turns` mechanism starts a new agent process per turn (a real session boundary) or continues one process was not verified.
- Whether the Kimi endpoint returns well-formed tool calls through the OpenAI Agents SDK or LangGraph is untested; the README's content-parsing gotcha suggests checking this before anything else.
- Whether a stdio MCP server can be launched inside a Valkyrie task sandbox as described is inferred from the contract's `{mcp_config_path}` placeholder, not tested.
- No evidence was gathered on how real deployed agents differ from a same-SDK replica in ways that matter for drift (system prompts, tool sets, human-in-the-loop approvals).
