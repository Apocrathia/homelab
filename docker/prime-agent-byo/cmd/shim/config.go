package main

import (
	"encoding/json"
	"fmt"
	"os"
	"path/filepath"
	"strings"

	configv1 "github.com/kagent-dev/kagent/go/api/gen/kagent/config/v1"
)

// providerName is the prime-agent provider key generated from the kagent
// ModelConfig. The value is arbitrary; it only has to match settings.json.
const providerName = "kagent"

type primeSettings struct {
	DefaultProvider string         `json:"defaultProvider"`
	DefaultModel    string         `json:"defaultModel"`
	Telemetry       primeTelemetry `json:"telemetry"`
	MCPServers      map[string]any `json:"mcpServers,omitempty"`
}

type primeTelemetry struct {
	Enabled bool `json:"enabled"`
}

type primeModels struct {
	Providers map[string]primeProvider `json:"providers"`
}

type primeProvider struct {
	BaseURL string       `json:"baseUrl"`
	APIKey  string       `json:"apiKey"`
	API     string       `json:"api"`
	Models  []primeModel `json:"models"`
}

type primeModel struct {
	ID string `json:"id"`
}

// writePrimeConfig turns the compiled kagent AgentTemplate into the files
// prime-agent reads: settings.json (defaults + MCP servers) and models.json
// (the provider that points at the kagent ModelConfig endpoint).
func writePrimeConfig(cfg *configv1.ADKConfig, agentDir string) (runPlan, error) {
	plan := runPlan{Provider: providerName}
	agent := cfg.GetAgent()
	if agent == nil {
		return plan, fmt.Errorf("compiled config has no agent")
	}
	plan.Instruction = strings.TrimSpace(agent.GetInstruction())

	model := agent.GetModel()
	if model == nil {
		return plan, fmt.Errorf("compiled config has no model; the AgentTemplate needs a modelConfig")
	}
	id := strings.TrimSpace(model.GetModel())
	if id == "" {
		return plan, fmt.Errorf("compiled model has no model id")
	}
	plan.Model = id

	provider := primeProvider{Models: []primeModel{{ID: id}}}
	switch {
	case model.GetOpenai() != nil:
		provider.API = "openai-completions"
		provider.BaseURL = strings.TrimSpace(model.GetOpenai().GetBaseUrl())
		provider.APIKey = firstNonEmpty(os.Getenv("OPENAI_API_KEY"), "kagent-credential-injected")
	case model.GetAnthropic() != nil:
		provider.API = "anthropic-messages"
		provider.BaseURL = strings.TrimSpace(model.GetAnthropic().GetBaseUrl())
		provider.APIKey = firstNonEmpty(os.Getenv("ANTHROPIC_API_KEY"), "kagent-credential-injected")
	default:
		return plan, fmt.Errorf("unsupported ModelConfig provider for prime-agent: %v", model.GetProvider())
	}
	if provider.BaseURL == "" {
		return plan, fmt.Errorf("ModelConfig %q has no base URL", id)
	}

	settings := primeSettings{
		DefaultProvider: providerName,
		DefaultModel:    id,
		MCPServers:      mcpServers(agent),
	}
	if err := writeJSON(filepath.Join(agentDir, "settings.json"), settings); err != nil {
		return plan, err
	}
	if err := writeJSON(filepath.Join(agentDir, "models.json"), primeModels{
		Providers: map[string]primeProvider{providerName: provider},
	}); err != nil {
		return plan, err
	}
	return plan, nil
}

// mcpServers maps kagent's resolved HTTP/SSE/stdio tool bindings onto
// prime-agent's mcpServers setting. Server names are synthesized: the
// compiled config carries the destination, not the RemoteMCPServer name.
func mcpServers(agent *configv1.ADKAgentConfig) map[string]any {
	servers := map[string]any{}
	index := 0
	for _, tool := range agent.GetHttpTools() {
		servers[fmt.Sprintf("mcp-%d", index)] = httpMCPServer(tool.GetParams().GetUrl(), tool.GetParams().GetHeaders(), tool.GetTools())
		index++
	}
	for _, tool := range agent.GetSseTools() {
		servers[fmt.Sprintf("mcp-%d", index)] = httpMCPServer(tool.GetParams().GetUrl(), tool.GetParams().GetHeaders(), tool.GetTools())
		index++
	}
	for _, tool := range agent.GetStdioTools() {
		servers[fmt.Sprintf("mcp-%d", index)] = map[string]any{
			"type":    "stdio",
			"command": tool.GetCommand(),
			"args":    tool.GetArgs(),
			"env":     tool.GetEnv(),
		}
		index++
	}
	if len(servers) == 0 {
		return nil
	}
	return servers
}

func httpMCPServer(url string, headers map[string]string, tools []string) map[string]any {
	server := map[string]any{"type": "http", "url": url}
	if len(headers) > 0 {
		server["headers"] = headers
	}
	if len(tools) > 0 {
		server["enabledTools"] = tools
	}
	return server
}

func writeJSON(path string, value any) error {
	data, err := json.MarshalIndent(value, "", "  ")
	if err != nil {
		return fmt.Errorf("marshal %s: %w", filepath.Base(path), err)
	}
	if err := os.WriteFile(path, append(data, '\n'), 0o600); err != nil {
		return fmt.Errorf("write %s: %w", path, err)
	}
	return nil
}

func firstNonEmpty(values ...string) string {
	for _, value := range values {
		if value != "" {
			return value
		}
	}
	return ""
}

// configWarnings names the AgentTemplate fields this image does not map, so a
// migrated agent never loses behavior silently.
func configWarnings(agent *configv1.ADKAgentConfig) []string {
	var (
		warnings         []string
		noApproval       int
		tokenPassthrough int
	)
	for _, tool := range agent.GetHttpTools() {
		if tool.GetRequireApproval() {
			noApproval++
		}
		if tool.GetTokenPassthrough() {
			tokenPassthrough++
		}
	}
	for _, tool := range agent.GetSseTools() {
		if tool.GetRequireApproval() {
			noApproval++
		}
		if tool.GetTokenPassthrough() {
			tokenPassthrough++
		}
	}
	if count := len(agent.GetSubAgents()); count > 0 {
		warnings = append(warnings, fmt.Sprintf("%d subAgent tool(s) are not mapped; prime-agent children inherit the parent's tools", count))
	}
	if directory := agent.GetSkillsDirectory(); directory != "" {
		warnings = append(warnings, fmt.Sprintf("skills directory %q is not mapped", directory))
	}
	if noApproval > 0 {
		warnings = append(warnings, fmt.Sprintf("%d MCP tool binding(s) request approval; prime-agent has no approval surface in print mode", noApproval))
	}
	if tokenPassthrough > 0 {
		warnings = append(warnings, fmt.Sprintf("%d MCP server(s) use token_passthrough; use actorJWT or an egress header instead", tokenPassthrough))
	}
	return warnings
}
