"""KaveriCode: a small coding assistant for the terminal, with short-term memory (checkpoints in MongoDB)
and long-term memory (Mem0).

    python -m kavericode                         continue the thread "main" in the current project
    python -m kavericode --thread carry-over     another conversation (thread)
    python -m kavericode --checkpointer memory   keep checkpoints in this process only (gone when you quit)
    python -m kavericode --no-memory             no long-term memory (no Mem0)
"""
import argparse
import sys
import textwrap

from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langgraph.types import Command

from . import sessions
from .agent import build_graph, summarize_session
from .config import azure_settings, get_settings
from .memory import memory_type

HELP = """Commands:
  /history                 the messages in this thread
  /checkpoints             the saved exchanges in this thread (short-term memory, in MongoDB)
  /rewind N                go back to just after exchange N: your next message continues from there
  /threads                 your saved threads, newest first
  /memories [semantic|episodic]   what the assistant remembers about you (long-term memory, Mem0)
  /remember TEXT           store a fact about you, word for word
  /forget ID               delete a memory (the first characters of its id are enough)
  /end                     save a summary of this session (episodic memory) and quit
  /quit                    quit (the thread stays saved: start again with the same --thread to continue)
Anything else is a request for the assistant."""


def short(text: str, width: int = 90) -> str:
    """One line, cut to width."""
    text = " ".join(str(text).split())
    return text if len(text) <= width else text[: width - 3] + "..."


class Session:
    def __init__(self, graph, model, memory, settings, thread: str):
        self.graph, self.model, self.memory, self.settings = graph, model, memory, settings
        self.config = {"configurable": {"thread_id": thread}}
        self.thread = thread
        self.continue_from = None  # set by /rewind: the checkpoint the next message continues from

    # ------------------------------------------------------------------ the conversation
    def send(self, text: str) -> None:
        """Send one request to the agent and print what happens."""
        if self.continue_from is None and self.graph.get_state(self.config).interrupts:
            print("  First, the change that is still waiting for your answer:")
            self._run(None, self.config)
        config = self.continue_from or self.config
        self.continue_from = None
        self._run({"messages": [HumanMessage(text)]}, config)

    def _run(self, graph_input, config) -> None:
        for update in self.graph.stream(graph_input, config, stream_mode="updates"):
            for node, data in update.items():
                if node == "agent":
                    for call in data["messages"][-1].tool_calls:
                        args = ", ".join(f"{k}={short(v, 40)!r}" for k, v in call["args"].items() if k != "content")
                        print(f"  -> {call['name']}({args})")
                elif node == "tools":
                    for m in data["messages"]:
                        print(f"  <- {m.name}: {short(m.content.splitlines()[0] if m.content else '', 80)}")
                elif node == "learn" and data and data.get("learned"):
                    for fact in data["learned"]:
                        print(f"  (remembered: {short(fact, 80)})")
        state = self.graph.get_state(self.config)
        if state.interrupts:  # write_file is waiting for approval: the graph is paused and saved
            answers = {i.id: self._approve(i.value) for i in state.interrupts}
            resume = next(iter(answers.values())) if len(answers) == 1 else answers
            return self._run(Command(resume=resume), self.config)
        last = state.values["messages"][-1]
        if isinstance(last, AIMessage) and last.content:
            print("\n" + textwrap.indent(last.content.strip(), "  ") + "\n")

    def resume_pending(self) -> None:
        """If the thread stopped at an approval question (you quit there), ask it again now."""
        if self.graph.get_state(self.config).interrupts:
            print("This thread was paused at an approval question last time. Here it is again:")
            self._run(None, self.config)

    @staticmethod
    def _approve(request: dict) -> bool:
        print(f"\n  The assistant wants to {'CREATE' if request['new_file'] else 'CHANGE'} {request['path']}:")
        for line in (request["diff"] or "(no changes)").splitlines()[:80]:
            print("    " + line)
        try:
            return input("  Apply this change? [y/N] ").strip().lower() in ("y", "yes")
        except EOFError:
            return False

    # ------------------------------------------------------------------ commands
    def command(self, line: str) -> bool:
        """Run a /command. Returns False when it's time to quit."""
        name, _, arg = line.partition(" ")
        arg = arg.strip()
        if name in ("/quit", "/exit"):
            return False
        if name == "/end":
            self.end_session()
            return False
        handler = {
            "/help": lambda: print(HELP),
            "/history": self.history,
            "/checkpoints": self.checkpoints,
            "/rewind": lambda: self.rewind(arg),
            "/threads": self.threads,
            "/memories": lambda: self.memories(arg or None),
            "/remember": lambda: self.remember(arg),
            "/forget": lambda: self.forget(arg),
        }.get(name)
        if handler is None:
            print(f"Unknown command {name}. /help lists them.")
        else:
            handler()
        return True

    def history(self) -> None:
        state = self.graph.get_state(self.continue_from or self.config)
        messages = state.values.get("messages", [])
        if not messages:
            print("  (no messages yet in this thread)")
        for m in messages:
            if isinstance(m, HumanMessage):
                print(f"  you:       {short(m.content)}")
            elif isinstance(m, AIMessage):
                calls = ", ".join(c["name"] for c in m.tool_calls)
                print(f"  assistant: {short(m.content) if m.content else '(calls ' + calls + ')'}")
            elif isinstance(m, ToolMessage):
                print(f"  tool:      {m.name}: {short(m.content, 70)}")

    def threads(self) -> None:
        found = sessions.list_threads(self.graph)
        if not found:
            print("  (no saved threads yet)")
            return
        print(f"     {'thread':<20} {'exchanges':>9}  {'checkpoints':>11}  {'last saved (UTC)':<19}  first request")
        for t in found:
            mark = "*" if t.thread_id == self.thread else " "
            print(f"  {mark}  {t.thread_id:<20} {t.exchanges:>9}  {t.checkpoints:>11}  {t.updated_at[:19].replace('T', ' '):<19}  {t.first_request}")

    def checkpoints(self) -> None:
        config = self.continue_from or self.config
        done = sessions.turns(self.graph, config)
        if not done:
            print("  (no saved exchanges yet in this thread)")
            return
        print(f"  {'#':>3}  {'saved at (UTC)':<19}  {'checkpoint':<12}  request")
        for t in done:
            print(f"  {t.number:>3}  {t.created_at[:19].replace('T', ' '):<19}  {t.checkpoint_id[-12:]:<12}  {short(t.question, 50)}")
        total = sessions.checkpoint_count(self.graph, self.config)
        print(f"  Thread '{self.thread}' has {total} checkpoints in all: one after every step of the graph, "
              "these are the ones at the end of an exchange.")

    def rewind(self, arg: str) -> None:
        done = sessions.turns(self.graph, self.continue_from or self.config)
        if not arg.isdigit() or not 1 <= int(arg) <= len(done):
            print(f"  Usage: /rewind N, with N from 1 to {len(done)} (see /checkpoints)." if done else "  Nothing to rewind.")
            return
        turn = done[int(arg) - 1]
        self.continue_from = turn.config
        print(f"  Back to just after exchange {turn.number}: {short(turn.question, 60)!r}")
        print("  Your next message continues from there; the later exchanges stay in MongoDB, on a branch you left.")
        print("  Files the assistant changed after that point are NOT put back: that's Git's job (git diff, git restore).")

    def memories(self, kind: str | None) -> None:
        if self.memory is None:
            print("  Long-term memory is off (--no-memory).")
            return
        items = self.memory.all(kind)
        if not items:
            print("  (nothing remembered yet)")
        for m in sorted(items, key=lambda m: m.get("created_at") or ""):
            print(f"  {m['id'][:8]}  {memory_type(m):<9} {short(m['memory'], 80)}")

    def remember(self, text: str) -> None:
        if self.memory is None or not text:
            print("  Usage: /remember TEXT (long-term memory must be on)")
            return
        self.memory.remember(text)
        print("  Stored.")

    def forget(self, prefix: str) -> None:
        if self.memory is None or not prefix:
            print("  Usage: /forget ID (see /memories)")
            return
        matches = [m for m in self.memory.all() if m["id"].startswith(prefix)]
        if len(matches) != 1:
            print(f"  {len(matches)} memories start with {prefix!r}: give a few more characters." if matches else f"  No memory {prefix!r}.")
            return
        self.memory.forget(matches[0]["id"])
        print(f"  Forgotten: {short(matches[0]['memory'], 70)}")

    def end_session(self) -> None:
        messages = self.graph.get_state(self.config).values.get("messages", [])
        if self.memory is None or not messages:
            print("  Nothing to summarise." if self.memory is not None else "  Long-term memory is off: no summary saved.")
            return
        summary = summarize_session(self.model, messages)
        self.memory.add_episode(f"(thread {self.thread}) {summary}")
        print(f"  Saved to episodic memory:\n{textwrap.indent(textwrap.fill(summary, 100), '    ')}")


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="kavericode", description="KaveriCode: a terminal coding assistant with memory")
    p.add_argument("--thread", default="main", help="the conversation to continue or start (default: main)")
    p.add_argument("--workspace", help="the project folder (default: KAVERICODE_WORKSPACE, or the current folder)")
    p.add_argument("--checkpointer", choices=["mongo", "memory"], default="mongo",
                   help="where checkpoints go: mongo (MONGODB_URI, default) or memory (lost when you quit)")
    p.add_argument("--no-memory", action="store_true", help="turn off long-term memory (Mem0)")
    return p


def main(argv=None) -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    args = build_parser().parse_args(argv)
    settings = get_settings(args.workspace)
    if not settings.workspace.is_dir():
        raise SystemExit(f"The workspace {settings.workspace} doesn't exist.")
    base_url, key, deployment = azure_settings()

    from .llm import get_chat_model
    from .tools import make_tools

    checkpointer = sessions.make_checkpointer(args.checkpointer, settings)
    memory = None
    if not args.no_memory:
        print("Loading long-term memory (Mem0 and the embedding model take a few seconds)...")
        from .memory import LongTermMemory

        try:
            memory = LongTermMemory(settings.participant, settings.home / settings.participant, base_url, key, deployment)
        except RuntimeError as e:
            if "already accessed" not in str(e):
                raise
            raise SystemExit("Another KaveriCode is already running: long-term memory can be open in one program at a time. "
                             "Quit the other one (/quit), or start this one with --no-memory.") from None
    model = get_chat_model()
    graph = build_graph(model, make_tools(settings.workspace), settings.workspace, memory, checkpointer)
    session = Session(graph, model, memory, settings, args.thread)

    earlier = len(sessions.turns(graph, session.config))
    where = f"MongoDB, database {settings.mongodb_db}" if args.checkpointer == "mongo" else "in memory (lost when you quit)"
    remembered = f"{len(memory.all())} memories" if memory else "off"
    print(f"\nKaveriCode | project: {settings.workspace.name} | thread: {args.thread} ({earlier} earlier exchanges) | model: {deployment}")
    print(f"Checkpoints: {where} | long-term memory: {remembered} | you: {settings.participant}")
    print("Type a request, or /help. /end saves a session summary and quits.\n")
    session.resume_pending()

    while True:
        try:
            line = input("you> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if not line:
            continue
        try:
            if line.startswith("/"):
                if not session.command(line):
                    break
            else:
                session.send(line)
        except KeyboardInterrupt:
            print("\n  (stopped: the thread keeps everything up to the last saved checkpoint)")
    print(f"Bye. Continue later with: python -m kavericode --thread {args.thread}")
    return 0
