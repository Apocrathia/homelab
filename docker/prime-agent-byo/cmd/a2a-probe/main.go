// a2a-probe sends one A2A message to a gRPC endpoint. It exists for local
// image validation and post-deploy smoke checks.
package main

import (
	"context"
	"encoding/json"
	"flag"
	"fmt"
	"os"
	"time"

	a2atype "github.com/a2aproject/a2a-go/v2/a2a"
	"github.com/a2aproject/a2a-go/v2/a2aclient"
	a2agrpc "github.com/a2aproject/a2a-go/v2/a2agrpc/v1"
	"google.golang.org/grpc"
	"google.golang.org/grpc/credentials/insecure"
)

func main() {
	url := flag.String("url", "http://127.0.0.1:18080", "A2A gRPC endpoint")
	text := flag.String("text", "hello", "message text")
	contextID := flag.String("context", "", "context id (continues a conversation)")
	taskID := flag.String("task", "", "task id")
	timeout := flag.Duration("timeout", 5*time.Minute, "request timeout")
	flag.Parse()

	if err := run(*url, *text, *contextID, *taskID, *timeout); err != nil {
		fmt.Fprintln(os.Stderr, "a2a-probe:", err)
		os.Exit(1)
	}
}

func run(url, text, contextID, taskID string, timeout time.Duration) error {
	ctx, cancel := context.WithTimeout(context.Background(), timeout)
	defer cancel()

	client, err := a2aclient.NewFromEndpoints(ctx, []*a2atype.AgentInterface{{
		URL:             url,
		ProtocolBinding: a2atype.TransportProtocolGRPC,
		ProtocolVersion: a2atype.Version,
	}}, a2agrpc.WithGRPCTransport(grpc.WithTransportCredentials(insecure.NewCredentials())))
	if err != nil {
		return fmt.Errorf("dial: %w", err)
	}
	defer client.Destroy()

	message := a2atype.NewMessage(a2atype.MessageRoleUser, a2atype.NewTextPart(text))
	message.ContextID = contextID
	message.TaskID = a2atype.TaskID(taskID)

	result, err := client.SendMessage(ctx, &a2atype.SendMessageRequest{Message: message})
	if err != nil {
		return fmt.Errorf("send: %w", err)
	}
	payload, _ := json.MarshalIndent(result, "", "  ")
	fmt.Println(string(payload))
	return nil
}
