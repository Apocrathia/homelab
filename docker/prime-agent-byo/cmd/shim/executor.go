package main

import (
	"bytes"
	"context"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"iter"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"sync"
	"syscall"
	"time"

	a2atype "github.com/a2aproject/a2a-go/v2/a2a"
	"github.com/a2aproject/a2a-go/v2/a2asrv"
)

// runPlan is everything the executor needs to spawn one prime-agent turn.
type runPlan struct {
	Provider    string
	Model       string
	Instruction string
}

// Executor maps one A2A task onto one prime-agent print-mode run. Session
// continuity lives on disk: the session id prime-agent prints is stored per
// A2A context, and the next turn resumes it with --resume.
type Executor struct {
	bin       string
	stateDir  string
	workspace string
	sessions  string
	plan      runPlan
	env       []string

	mu      sync.Mutex
	locks   map[string]*sync.Mutex
	cancels map[string]context.CancelFunc
}

func NewExecutor(plan runPlan, stateDir, workspace, sessions, bin string, env []string) *Executor {
	return &Executor{
		bin:       bin,
		stateDir:  stateDir,
		workspace: workspace,
		sessions:  sessions,
		plan:      plan,
		env:       env,
		locks:     map[string]*sync.Mutex{},
		cancels:   map[string]context.CancelFunc{},
	}
}

func (e *Executor) Execute(ctx context.Context, execCtx *a2asrv.ExecutorContext) iter.Seq2[a2atype.Event, error] {
	return func(yield func(a2atype.Event, error) bool) {
		text := messageText(execCtx.Message)
		lock := e.lockFor(execCtx.ContextID)
		lock.Lock()
		defer lock.Unlock()

		if !yield(a2atype.NewSubmittedTask(execCtx, execCtx.Message), nil) {
			return
		}
		if !yield(a2atype.NewStatusUpdateEvent(execCtx, a2atype.TaskStateWorking, nil), nil) {
			return
		}
		if strings.TrimSpace(text) == "" {
			yield(e.status(execCtx, a2atype.TaskStateFailed, "empty message"), nil)
			return
		}

		runCtx, cancel := context.WithCancel(ctx)
		e.setCancel(execCtx.ContextID, cancel)
		defer e.clearCancel(execCtx.ContextID)
		defer cancel()

		answer, err := e.runOnce(runCtx, execCtx.ContextID, text)
		if err != nil {
			state := a2atype.TaskStateFailed
			if errors.Is(err, context.Canceled) || errors.Is(err, context.DeadlineExceeded) {
				state = a2atype.TaskStateCanceled
			}
			yield(e.status(execCtx, state, err.Error()), nil)
			return
		}
		yield(e.status(execCtx, a2atype.TaskStateCompleted, answer), nil)
	}
}

func (e *Executor) Cancel(_ context.Context, execCtx *a2asrv.ExecutorContext) iter.Seq2[a2atype.Event, error] {
	return func(yield func(a2atype.Event, error) bool) {
		e.mu.Lock()
		cancel := e.cancels[execCtx.ContextID]
		e.mu.Unlock()
		if cancel != nil {
			cancel()
		}
		yield(e.status(execCtx, a2atype.TaskStateCanceled, "canceled"), nil)
	}
}

func (e *Executor) status(execCtx *a2asrv.ExecutorContext, state a2atype.TaskState, text string) a2atype.Event {
	message := a2atype.NewMessage(a2atype.MessageRoleAgent, a2atype.NewTextPart(text))
	message.ContextID = execCtx.ContextID
	message.TaskID = execCtx.TaskID
	return a2atype.NewStatusUpdateEvent(execCtx, state, message)
}

// runOnce spawns one headless prime-agent turn and returns the final
// assistant text. The process stream (JSON lines) also yields the session id,
// which is persisted the moment it arrives so a canceled turn can still be
// resumed.
func (e *Executor) runOnce(ctx context.Context, contextID, prompt string) (string, error) {
	args := []string{
		"--mode", "json", "-p",
		"--session-dir", e.sessions,
		"--cwd", e.workspace,
	}
	// prime-agent does not persist --append-system-prompt in the session, so
	// it must ride every turn, resumes included.
	session := e.readSession(contextID)
	if e.plan.Instruction != "" {
		args = append(args, "--append-system-prompt", e.plan.Instruction)
	}
	if e.plan.Provider != "" {
		args = append(args, "--provider", e.plan.Provider)
	}
	if e.plan.Model != "" {
		args = append(args, "--model", e.plan.Model)
	}
	if session != "" {
		args = append(args, "--resume", session)
	}

	cmd := exec.CommandContext(ctx, e.bin, args...)
	cmd.Stdin = strings.NewReader(prompt)
	cmd.Env = withEnv(os.Environ(), e.env...)
	cmd.SysProcAttr = &syscall.SysProcAttr{Setpgid: true}
	cmd.Cancel = func() error {
		if cmd.Process == nil {
			return nil
		}
		return syscall.Kill(-cmd.Process.Pid, syscall.SIGTERM)
	}
	cmd.WaitDelay = 10 * time.Second

	var stderr bytes.Buffer
	cmd.Stderr = &stderr
	stdout, err := cmd.StdoutPipe()
	if err != nil {
		return "", err
	}
	if err := cmd.Start(); err != nil {
		return "", fmt.Errorf("start prime-agent: %w", err)
	}

	// A blocked read must never outlive a canceled turn: kill the process
	// group when the context ends so the pipe closes.
	finished := make(chan struct{})
	defer close(finished)
	go func() {
		select {
		case <-ctx.Done():
			killGroup(cmd)
		case <-finished:
		}
	}()

	var (
		answer  string
		runErr  string
		decoder = json.NewDecoder(stdout)
	)
	for {
		var event map[string]any
		err := decoder.Decode(&event)
		if errors.Is(err, io.EOF) {
			break
		}
		if err != nil {
			killGroup(cmd)
			_ = cmd.Wait()
			return "", fmt.Errorf("read prime-agent events: %w", err)
		}
		switch event["type"] {
		case "session":
			if id, _ := event["id"].(string); id != "" {
				e.writeSession(contextID, id)
			}
		case "message_end":
			message, _ := event["message"].(map[string]any)
			if role, _ := message["role"].(string); role == "assistant" {
				if text := contentText(message["content"]); text != "" {
					answer = text
				}
			}
		case "error":
			if text, _ := event["message"].(string); text != "" {
				runErr = text
			}
		}
	}

	waitErr := cmd.Wait()
	if ctx.Err() != nil {
		return "", ctx.Err()
	}
	if waitErr != nil {
		return "", fmt.Errorf("prime-agent failed: %w: %s", waitErr, tail(stderr.String(), 2000))
	}
	if strings.TrimSpace(answer) == "" {
		if runErr != "" {
			return "", fmt.Errorf("prime-agent error: %s", runErr)
		}
		return "", fmt.Errorf("prime-agent returned no assistant message: %s", tail(stderr.String(), 1000))
	}
	return answer, nil
}

// withEnv returns base with the keys in overrides removed, then appends the
// overrides. Duplicate keys in execve's environment are resolved
// inconsistently by libc, so never emit them.
func withEnv(base []string, overrides ...string) []string {
	drop := map[string]bool{}
	for _, entry := range overrides {
		key, _, _ := strings.Cut(entry, "=")
		drop[key] = true
	}
	filtered := make([]string, 0, len(base)+len(overrides))
	for _, entry := range base {
		key, _, _ := strings.Cut(entry, "=")
		if !drop[key] {
			filtered = append(filtered, entry)
		}
	}
	return append(filtered, overrides...)
}

// killGroup stops the whole child process group; prime-agent may have spawned
// kernel and daemon workers.
func killGroup(cmd *exec.Cmd) {
	if cmd.Process == nil {
		return
	}
	_ = syscall.Kill(-cmd.Process.Pid, syscall.SIGKILL)
}

func messageText(message *a2atype.Message) string {
	if message == nil {
		return ""
	}
	var builder strings.Builder
	for _, part := range message.Parts {
		if part == nil {
			continue
		}
		if text := part.Text(); text != "" {
			if builder.Len() > 0 {
				builder.WriteString("\n")
			}
			builder.WriteString(text)
		}
	}
	return builder.String()
}

// contentText reads the prose from a prime-agent assistant message's content
// array, skipping thinking and tool-call blocks.
func contentText(value any) string {
	content, ok := value.([]any)
	if !ok {
		return ""
	}
	var builder strings.Builder
	for _, item := range content {
		block, ok := item.(map[string]any)
		if !ok {
			continue
		}
		if kind, _ := block["type"].(string); kind != "text" {
			continue
		}
		text, _ := block["text"].(string)
		if text != "" {
			builder.WriteString(text)
		}
	}
	return builder.String()
}

func tail(text string, limit int) string {
	text = strings.TrimSpace(text)
	if len(text) <= limit {
		return text
	}
	return "…" + text[len(text)-limit:]
}

func (e *Executor) lockFor(contextID string) *sync.Mutex {
	e.mu.Lock()
	defer e.mu.Unlock()
	lock, ok := e.locks[contextID]
	if !ok {
		lock = &sync.Mutex{}
		e.locks[contextID] = lock
	}
	return lock
}

func (e *Executor) setCancel(contextID string, cancel context.CancelFunc) {
	e.mu.Lock()
	e.cancels[contextID] = cancel
	e.mu.Unlock()
}

func (e *Executor) clearCancel(contextID string) {
	e.mu.Lock()
	delete(e.cancels, contextID)
	e.mu.Unlock()
}

func (e *Executor) sessionPath(contextID string) string {
	sum := sha256.Sum256([]byte(contextID))
	return filepath.Join(e.stateDir, "contexts", hex.EncodeToString(sum[:])[:24]+".session")
}

func (e *Executor) readSession(contextID string) string {
	data, err := os.ReadFile(e.sessionPath(contextID))
	if err != nil {
		return ""
	}
	return strings.TrimSpace(string(data))
}

func (e *Executor) writeSession(contextID, id string) {
	path := e.sessionPath(contextID)
	if err := os.MkdirAll(filepath.Dir(path), 0o755); err != nil {
		return
	}
	_ = os.WriteFile(path, []byte(id+"\n"), 0o600)
}
