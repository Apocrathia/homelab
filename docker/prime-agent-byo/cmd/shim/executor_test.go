package main

import (
	"context"
	"os"
	"path/filepath"
	"strings"
	"testing"

	a2atype "github.com/a2aproject/a2a-go/v2/a2a"
	"github.com/a2aproject/a2a-go/v2/a2asrv"
)

// fakeAgent scripts the print-mode contract: one session header, then one
// assistant message. With --resume it echoes the id so the test can prove
// the second turn resumed the first.
const fakeAgent = `#!/bin/sh
resume=""
prev=""
for arg in "$@"; do
  if [ "$prev" = "--resume" ]; then resume="$arg"; fi
  prev="$arg"
done
echo '{"type":"session","id":"sess-123"}'
if [ -n "$resume" ]; then
  echo '{"type":"message_end","message":{"role":"assistant","content":[{"type":"text","text":"resumed:'"$resume"'"}]}}'
else
  echo '{"type":"message_end","message":{"role":"assistant","content":[{"type":"text","text":"first"}]}}'
fi
`

func newTestExecutor(t *testing.T) (*Executor, string) {
	t.Helper()
	dir := t.TempDir()
	bin := filepath.Join(dir, "fake-prime-agent")
	if err := os.WriteFile(bin, []byte(fakeAgent), 0o755); err != nil {
		t.Fatal(err)
	}
	exec := NewExecutor(runPlan{Provider: "kagent", Model: "test-model", Instruction: "be brief"},
		dir, filepath.Join(dir, "workspace"), filepath.Join(dir, "sessions"), bin, nil)
	return exec, dir
}

func runTurn(t *testing.T, exec *Executor, contextID, text string) (a2atype.TaskState, string) {
	t.Helper()
	message := a2atype.NewMessage(a2atype.MessageRoleUser, a2atype.NewTextPart(text))
	execCtx := &a2asrv.ExecutorContext{
		ContextID: contextID,
		TaskID:    a2atype.TaskID("task-" + contextID),
		Message:   message,
	}
	var (
		state  a2atype.TaskState
		answer string
	)
	for event, err := range exec.Execute(context.Background(), execCtx) {
		if err != nil {
			t.Fatalf("execute: %v", err)
		}
		update, ok := event.(*a2atype.TaskStatusUpdateEvent)
		if !ok {
			continue
		}
		state = update.Status.State
		if update.Status.Message != nil && len(update.Status.Message.Parts) > 0 {
			answer = update.Status.Message.Parts[0].Text()
		}
	}
	return state, answer
}

func TestExecuteResumesThePersistedSession(t *testing.T) {
	exec, dir := newTestExecutor(t)

	state, answer := runTurn(t, exec, "ctx-a", "hello")
	if state != a2atype.TaskStateCompleted || answer != "first" {
		t.Fatalf("first turn: state=%v answer=%q", state, answer)
	}

	state, answer = runTurn(t, exec, "ctx-a", "again")
	if state != a2atype.TaskStateCompleted || answer != "resumed:sess-123" {
		t.Fatalf("second turn did not resume: state=%v answer=%q", state, answer)
	}

	// A different context starts fresh.
	state, answer = runTurn(t, exec, "ctx-b", "hello")
	if state != a2atype.TaskStateCompleted || answer != "first" {
		t.Fatalf("new context resumed the wrong session: state=%v answer=%q", state, answer)
	}

	session, err := os.ReadFile(exec.sessionPath("ctx-a"))
	if err != nil || strings.TrimSpace(string(session)) != "sess-123" {
		t.Fatalf("session file: %q err=%v", session, err)
	}
	_ = dir
}

func TestExecuteReportsEmptyMessage(t *testing.T) {
	exec, _ := newTestExecutor(t)
	execCtx := &a2asrv.ExecutorContext{
		ContextID: "ctx-empty",
		TaskID:    a2atype.TaskID("task-empty"),
		Message:   a2atype.NewMessage(a2atype.MessageRoleUser, a2atype.NewTextPart("  ")),
	}
	var state a2atype.TaskState
	for event, err := range exec.Execute(context.Background(), execCtx) {
		if err != nil {
			t.Fatalf("execute: %v", err)
		}
		if update, ok := event.(*a2atype.TaskStatusUpdateEvent); ok {
			state = update.Status.State
		}
	}
	if state != a2atype.TaskStateFailed {
		t.Fatalf("state=%v, want failed", state)
	}
}

// The event reader must not cap a single JSON line: a large tool result or
// message would otherwise wedge the process pipe and the executor forever.
const bigLineAgent = `#!/bin/sh
echo '{"type":"session","id":"sess-big"}'
big=$(head -c 9000000 /dev/zero | tr '\0' 'a')
printf '{"type":"message_end","message":{"role":"assistant","content":[{"type":"text","text":"%s"}]}}\n' "$big"
`

func TestExecuteReadsAnEventLargerThanEightMebibytes(t *testing.T) {
	dir := t.TempDir()
	bin := filepath.Join(dir, "fake-prime-agent")
	if err := os.WriteFile(bin, []byte(bigLineAgent), 0o755); err != nil {
		t.Fatal(err)
	}
	exec := NewExecutor(runPlan{}, dir, filepath.Join(dir, "workspace"), filepath.Join(dir, "sessions"), bin, nil)
	state, answer := runTurn(t, exec, "ctx-big", "hello")
	if state != a2atype.TaskStateCompleted {
		t.Fatalf("state=%v", state)
	}
	if len(answer) != 9000000 {
		t.Fatalf("answer length=%d, want 9000000", len(answer))
	}
}

// A prompt larger than Linux's per-argument limit must still run: the shim
// writes it to stdin, not argv.
const stdinAgent = `#!/bin/sh
input=$(cat)
echo '{"type":"session","id":"sess-stdin"}'
printf '{"type":"message_end","message":{"role":"assistant","content":[{"type":"text","text":"len:%s"}]}}\n' "${#input}"
`

func TestExecuteSendsLargePromptsOverStdin(t *testing.T) {
	dir := t.TempDir()
	bin := filepath.Join(dir, "fake-prime-agent")
	if err := os.WriteFile(bin, []byte(stdinAgent), 0o755); err != nil {
		t.Fatal(err)
	}
	exec := NewExecutor(runPlan{}, dir, filepath.Join(dir, "workspace"), filepath.Join(dir, "sessions"), bin, nil)
	state, answer := runTurn(t, exec, "ctx-stdin", strings.Repeat("a", 200_000))
	if state != a2atype.TaskStateCompleted || answer != "len:200000" {
		t.Fatalf("state=%v answer=%q", state, answer)
	}
}

// --append-system-prompt is not persisted by prime-agent, so it must be
// present on every turn, including resumed ones.
const instructionAgent = `#!/bin/sh
instr=""
prev=""
for arg in "$@"; do
  if [ "$prev" = "--append-system-prompt" ]; then instr="$arg"; fi
  prev="$arg"
done
echo '{"type":"session","id":"sess-instr"}'
printf '{"type":"message_end","message":{"role":"assistant","content":[{"type":"text","text":"instr:%s"}]}}\n' "$instr"
`

func TestExecutePassesTheInstructionOnEveryTurn(t *testing.T) {
	dir := t.TempDir()
	bin := filepath.Join(dir, "fake-prime-agent")
	if err := os.WriteFile(bin, []byte(instructionAgent), 0o755); err != nil {
		t.Fatal(err)
	}
	exec := NewExecutor(runPlan{Instruction: "be brief"}, dir, filepath.Join(dir, "workspace"), filepath.Join(dir, "sessions"), bin, nil)
	for turn := 0; turn < 2; turn++ {
		state, answer := runTurn(t, exec, "ctx-instr", "hello")
		if state != a2atype.TaskStateCompleted || answer != "instr:be brief" {
			t.Fatalf("turn %d: state=%v answer=%q", turn, state, answer)
		}
	}
}
