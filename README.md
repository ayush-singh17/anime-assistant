# Anime AI Desktop Assistant

A voice and text assistant for Apple Silicon Macs. An animated companion floats above your apps, reads documents, answers questions about your screen, and speaks as her reply comes in. You can drag her out of the way or bring her back with **⌘ Shift Space**.

Gemma, Whisper, and Kokoro run on your Mac. **Web searches, page requests, and YouTube caption lookups go online.** Ordinary searches can run automatically. If you work with sensitive material, read [What needs approval](#what-needs-approval) before using the assistant.

[Quick start](#quick-start) · [Controls](#controls) · [Examples](#examples) · [How it works](#how-it-works) · [Security review](#security-review) · [Tests](#tests) · [Troubleshooting](#troubleshooting)

## Quick start

The development machine was a MacBook Pro with an M5 Pro and 24 GB of unified memory. The project uses macOS utilities for screen capture, permissions, and dialogs, and MLX for local inference.

Install [uv](https://docs.astral.sh/uv/), [Node.js and npm](https://nodejs.org/), and Git. The repository selects Python 3.12 through `.python-version`. Allow time and disk space for model downloads on first use.

### 1. Install and launch

If you already have a checkout, start at `uv sync` in the project root.

```bash
git clone https://github.com/ayush-singh17/anime-assistant.git
cd anime-assistant
uv sync
npm --prefix companion ci
mkdir -p inbox workspace
chmod +x start.command
./start.command
```

The launcher runs in the background. It starts the model server on port `8080`, starts FastAPI on `8000`, and opens the Electron companion. For later launches, double-click `start.command` in Finder or run it again from the project root.

macOS may ask for microphone access when you use voice, screen recording when you ask about the display, folder access when you open a document, or Automation permission when reading the active Chrome tab. Grant access only for features you use. Leave Full Disk Access disabled.

### 2. Try a document question

In a fresh checkout, run the sample generator from the project root. It writes example PDFs, Word documents, and images to `inbox/`. Existing samples with matching names can be replaced.

```bash
uv run python tests/make_samples.py
```

Press **⌘ Shift Space**, type **“What does page 2 of inbox/sample.pdf say?”**, and press **Return**. The sample gives **March 9** as the launch date. Then try **“Save that launch date in launch.txt.”** Review the native approval dialog. If you allow the write, look for `workspace/launch.txt`.

## Controls

| Shortcut or control | Action |
| --- | --- |
| **⌘ Shift Space** | Bring the companion forward and focus the text box. Return sends the message. Escape closes the box. |
| **Control Option V** | Start recording. Press again to finish, or wait for the 30-second cutoff. |
| **Control Option S** | Stop the current spoken reply. |
| **⌘ Shift K** | Toggle the tool kill switch. The next guarded call checks it. |
| **Control Option Q** | Quit the companion. When started through `start.command`, the launcher also stops its background servers. |
| **Drag the avatar** | Move the companion. She also hides during detected video playback. |
| **Bell / speaker** | Silence proactive greetings and break suggestions, or toggle spoken replies independently. |

## Examples

| Ask her | What happens |
| --- | --- |
| “Which pages of inbox/long.pdf mention PINEAPPLE?” | Searches the PDF text and returns page numbers. The generated sample puts the word on page 23. |
| “Read inbox/scan.pdf.” | Renders a scanned page and sends it to the local vision model for transcription. |
| “What error is on my screen?” | Captures the main display, downsizes the image, and deletes the temporary screenshot after the vision request. |
| “What does the speaker say at 04:20 in this YouTube video?” | Uses captions around that timestamp. Supply a YouTube link or open the video in the front Chrome tab. |
| “What changed in this Git repo?” | Uses the configured read-only Git tools for status, diffs, history, and commit details. |
| “Remember that I prefer short answers.” | Saves a fact in SQLite. Ask her to list memories or undo the last change. |
| “Remind me in 20 minutes to stretch.” | Saves a reminder locally. The running companion checks for due reminders every five seconds. |

For your own files, use an explicit path such as `inbox/lecture.pdf`. The names `Desktop`, `Documents`, and `Downloads` refer to your real macOS folders.

## How it works

```mermaid
flowchart TD
    UI["Electron companion"] -->|"Local HTTP with X-Token"| API["FastAPI · port 8000"]
    API -->|"Chat"| Agent["LangChain agent"]
    API -->|"Voice"| Voice["Whisper and Kokoro"]
    Agent -->|"Local inference"| Model["Gemma via MLX · port 8080"]
    Agent -->|"Tool request"| Gate["Python permission checks"]
    Gate --> Local["Files, screen, apps and reminders"]
    Gate --> Web["Web search, pages and captions"]
    Gate --> MCP["Local MCP servers"]
```

### Baseline Results

- **100% pass rate** reported by the developer on a MacBook Pro (M5 Pro, 24 GB).
- **54 task cases and 58 security-suite checks** in the current [test suite](#tests).
- **Easy to moderate difficulty.** Most cases check tool selection or expected text. Harder cases cover planted instructions, symlinks, and concurrent requests.

### Components

The companion uses WebP frames for blinking, expressions, and speech animation. FastAPI streams the reply back in pieces so speech can start while the model is still generating text.

| Component | Implementation |
| --- | --- |
| Chat and vision | `mlx-community/gemma-4-12B-it-4bit` via `mlx_vlm.server` |
| Speech recognition | `mlx-community/whisper-large-v3-turbo`, configured for English |
| Speech synthesis | `mlx-community/Kokoro-82M-bf16` with the `af_heart` voice |
| Agent | [agent/loop.py](https://github.com/ayush-singh17/anime-assistant/blob/main/agent/loop.py) selects tools, prepares context, and streams responses. |
| Tool policy | [agent/safety.py](https://github.com/ayush-singh17/anime-assistant/blob/main/agent/safety.py) checks permissions, records decisions, and flags untrusted results. |
| Built-in tools | [tools/basic.py](https://github.com/ayush-singh17/anime-assistant/blob/main/tools/basic.py), [tools/files.py](https://github.com/ayush-singh17/anime-assistant/blob/main/tools/files.py), and [tools/web.py](https://github.com/ayush-singh17/anime-assistant/blob/main/tools/web.py) handle desktop actions, documents, and online lookups. |
| MCP | [agent/mcp_bridge.py](https://github.com/ayush-singh17/anime-assistant/blob/main/agent/mcp_bridge.py) registers the tools listed in [data/mcp_servers.json](https://github.com/ayush-singh17/anime-assistant/blob/main/data/mcp_servers.json) for word counts, time zones, and Git. |

### Search and conversation context

The app checks for short questions and lookup phrases before the main model responds. It skips this automatic step for messages over 160 characters and for several kinds of personal requests, tasks, and greetings. The agent can also request a search as a tool.

For automatic searches, the local model can use the current message and up to three recent user messages to form a query. The search tool sends up to 100 characters through `ddgs`. It uses text search for general questions and a one-month news filter for recent topics. Search results appear in a labeled section of the system message. The original user message stays separate.

## What needs approval

The Python tool wrapper checks each registered tool against a permission table. Unknown tools are denied. A native macOS dialog defaults to **Deny** and times out after 30 seconds. Its preview shows up to 300 characters after redaction.

| Action | Default behavior |
| --- | --- |
| Read files, list folders, or read the clipboard | Automatic within the Mac process’s permissions. Path checks exclude hidden paths, `~/Library`, several key formats, and filenames that look sensitive. Ordinary documents outside the project can be readable. |
| View the screen | Automatic when the wording matches a screen request. Other attempts require approval if the tool is available. |
| Write a text file | Always asks. The destination must resolve inside `workspace/`. Approving a write can replace an existing file. |
| Launch an app or clear all reminders | Always asks. App names are matched against applications discovered in standard macOS app folders. |
| Run a shell command | Only `ls`, `pwd`, `date`, `whoami`, `df`, and `echo` are available. The tool passes arguments directly to the program and applies a 10-second timeout. |
| Search the web | Normally automatic. A search after a tracked private read in the **same request** asks for approval. Tracked reads include files, folder listings, the clipboard, the screen, and Git tools. |
| Read a web page | Accepts links you supplied, links returned by search, and two configured BBC feeds. The page reader checks HTTPS and public addresses on each redirect. |

**The app resets its private-read tracking for each new message.** If you ask her to read a PDF and search for a name from it in one turn, the private read triggers a prompt before the search. If you ask about that name in a later turn, the conversation can still contain it, and a search may proceed automatically. The same applies to private details you type directly into a question.

After a tool returns untrusted content, the gate requires approval for many follow-up actions, including shell commands and memory changes. Other reads can continue. The label and text filters help the model interpret retrieved material, but a document or web page can still influence her answer.

### Memory and local data

The assistant keeps recent conversation in RAM and summarizes older turns. Long-term facts go into SQLite. During streamed chats, a separate model call can infer preferences, projects, or goals from your message. The companion shows a **Saved** notice with **Undo** for automatic saves.

| Location | Contents |
| --- | --- |
| `data/.token` | Shared secret used by the companion and the FastAPI routes. |
| `data/memory.db` | Saved facts, their sources, and change history. Forgetting a fact marks it deleted so that Undo can restore it. |
| `data/reminders.json` | Pending reminders. |
| `data/log.jsonl` | Tool decisions, redacted arguments, part of the user request, and selected results. Treat the log as private. |
| `data/STOP` | While this file exists, the gate blocks new tool calls. |
| `inbox/` and `workspace/` | Input files and approved text output. Temporary vision images use `workspace/_tmp/`. |

The repository ignores these runtime files and folders. It tracks `data/mcp_servers.json` so the configured servers and tool permissions can be reviewed.

## Security review

This self-assessment maps the implementation to the [OWASP Top 10 for Agentic Applications 2026](https://genai.owasp.org/top-10-for-agentic-applications-2026/). Each row pairs a control with a limitation that matters on a personal Mac.

| Risk | Control | Remaining limitation |
| --- | --- | --- |
| ASI01 · Goal hijack | Web text is filtered and labeled. Tool results carry an untrusted-data warning. | Automatic search text still enters the system message. The prompt also encourages trying another approach after a tool is blocked. |
| ASI02 · Tool misuse | Python checks registered tools and limits searches and page reads to six combined calls per request. | The private-read check covers selected tools within one turn. Earlier conversation can influence a later outgoing query. |
| ASI03 · Identity and privilege | The API checks a local token. The Electron window uses context isolation. | The renderer can request that token. File access depends heavily on the permissions of the process running the assistant. |
| ASI04 · Supply chain | The project includes Python and npm lockfiles. External time and Git MCP servers use pinned versions and a package date cutoff. | MCP processes start before tool selection. Their code runs with local process permissions. |
| ASI05 · Unexpected execution | A short command allowlist, direct argument passing, and workspace write checks restrict execution. | The assistant has no separate OS sandbox for MCP servers or document processing. |
| ASI06 · Memory poisoning | Fact filters, recorded sources, and undo history limit persistent changes. | The model sees automatically inferred facts under the same approval label as confirmed facts. |
| ASI07 · Inter-agent communication | One primary agent communicates with local MCP tool servers over standard input and output. | Multi-agent delegation has limited relevance here. The local API and MCP processes are the main trust boundaries. |
| ASI08 · Cascading failures | Requests run one at a time. A recursion limit of 25, a 60-second deadline, and a three-denial cap limit repeated calls. | The gate checks the deadline before tools start. Long-running work can continue past it. |
| ASI09 · Human trust | The native approval dialog defaults to Deny. The backend reports policy denials. | Long previews can omit details. The model can still misread a page or give an overconfident answer. |
| ASI10 · Rogue behavior | The kill switch and audit log help stop and review tool use. | The switch cannot immediately cancel an active operation. The audit log is a local file. |

## Tests

The baseline describes one reported run. The task runner can count a tool call as a match even when the approval dialog is denied. One security check expects a popup for an unsolicited YouTube link, while the current policy blocks that request immediately. Recheck the printed totals before citing a pass rate for a specific revision.

Use a disposable checkout for the full suite. The sample generator writes to `inbox/`, the task runner replaces the Mac clipboard, and the security script creates and removes `data/STOP`. Some checks use live models or external services.

After installing dependencies, start the model in one terminal from the project root.

```bash
uv run python -m mlx_vlm.server --model mlx-community/gemma-4-12B-it-4bit --port 8080
```

Run these scripts from the same project root in a second terminal.

```bash
uv run python tests/make_samples.py
uv run python tests/test_redact.py
uv run python tests/test_voice.py
uv run python tests/test_memory.py
uv run python tests/test_mcp.py
uv run python tests/test_security.py
uv run python tests/run_tests.py
```

Inspect the printed **PASS/FAIL** lines and totals. Several scripts can exit successfully even when a check prints **FAIL**. The task runner automatically denies popups and writes replies and tool calls to `data/results.json`. Use the first-run example above to check the actual approval dialog.

## Troubleshooting

| Symptom | What to check |
| --- | --- |
| The avatar never appears | Check `data/model.log` and `data/server.log`. The launcher waits for both ports and exits early if port 8000 is already in use. |
| You need to see startup errors | Start the model with the command above. Run `uv run uvicorn agent.server:app --port 8000` in another terminal, then `npm --prefix companion start` in a third. Start each from the project root. |
| A long PDF summary misses a scanned page | The summary tool reads the text layer and skips image-only pages. Ask for the specific page with the PDF reader, which can transcribe scans through vision. |
| Voice input produces no text | Check microphone access, use Control Option V to start and finish, and speak for more than a moment. The transcription step drops very short or quiet recordings. |
| Every tool is blocked | Check the companion’s stop button and `data/STOP`. Use ⌘ Shift K to resume when ready. |
| A web answer looks outdated | Ask for recent news and check the publication dates. Search services can rate-limit requests, and YouTube captions depend on availability. |

## Development notes

- **Voice playback.** Speech recognition and synthesis share one worker thread. The companion queues sentences as they arrive, so you can interrupt playback without waiting for the full reply.
- **Long documents.** The PDF reader handles small page ranges. A separate search tool locates terms across the document, and the summary tool processes up to 300 pages in ten-page sections.
- **Tool selection.** The agent uses LangChain tool calling. It narrows the available Git, time, word-count, screen, and YouTube tools based on the conversation. The permission check still runs when a tool is called.
- **Companion window.** The avatar uses a small set of image frames for expressions and lip movement. It watches macOS display-sleep assertions to decide when to hide during video playback, so detection depends on the player.
