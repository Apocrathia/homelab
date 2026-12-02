package main

import (
	"cmp"
	"context"
	"fmt"
	"os"
	"path/filepath"

	"github.com/kagent-dev/kagent/go/adk/pkg/app"
	"github.com/kagent-dev/kagent/go/adk/pkg/config"
	"github.com/kagent-dev/kagent/go/pkg/logging"
)

func main() {
	if err := run(); err != nil {
		fmt.Fprintln(os.Stderr, "prime-agent-byo:", err)
		os.Exit(1)
	}
}

func run() error {
	ctx := context.Background()
	configDir := cmp.Or(os.Getenv("CONFIG_DIR"), "/config")
	if os.Getenv("KAGENT_BOOTSTRAP_JSON") != "" {
		if err := config.MaterializeFromBootstrap(ctx, configDir); err != nil {
			return fmt.Errorf("materialize bootstrap: %w", err)
		}
	}
	compiled, card, err := config.LoadAgentConfigs(configDir)
	if err != nil {
		return err
	}
	runtimeCfg := config.ProcessConfig(compiled)

	stateDir := cmp.Or(os.Getenv("PRIME_STATE_DIR"), "/data/prime")
	agentDir := filepath.Join(stateDir, "agent")
	sessions := filepath.Join(stateDir, "sessions")
	workspace := cmp.Or(os.Getenv("PRIME_WORKSPACE_DIR"), "/data/workspace")
	for _, dir := range []string{agentDir, sessions, workspace, filepath.Join(stateDir, "home")} {
		if err := os.MkdirAll(dir, 0o755); err != nil {
			return fmt.Errorf("create %s: %w", dir, err)
		}
	}

	plan, err := writePrimeConfig(compiled, agentDir)
	if err != nil {
		return err
	}

	logger, err := logging.New(os.Stderr, cmp.Or(runtimeCfg.GetLogLevel(), "info"))
	if err != nil {
		return err
	}
	for _, warning := range configWarnings(compiled.GetAgent()) {
		logger.Warn(warning)
	}

	env := []string{
		"HOME=" + filepath.Join(stateDir, "home"),
		"PRIME_AGENT_CODING_AGENT_DIR=" + agentDir,
	}
	executor := NewExecutor(plan, stateDir, workspace, sessions,
		cmp.Or(os.Getenv("PRIME_AGENT_BIN"), "/opt/prime/bin/prime-agent"), env)

	application, err := app.New(app.AppConfig{
		AgentCard:        *card,
		ControlPlaneURL:  runtimeCfg.GetControlPlaneUrl(),
		Port:             fmt.Sprint(cmp.Or(runtimeCfg.GetPort(), 80)),
		AppName:          cmp.Or(runtimeCfg.GetName(), "prime-agent"),
		MaxContentLength: runtimeCfg.MaxContentLength,
		Logger:           logger,
	}, executor)
	if err != nil {
		return fmt.Errorf("create A2A application: %w", err)
	}
	logger.Info("prime-agent harness listening",
		"port", cmp.Or(runtimeCfg.GetPort(), 80), "model", plan.Model, "stateDir", stateDir)
	return application.Run()
}
